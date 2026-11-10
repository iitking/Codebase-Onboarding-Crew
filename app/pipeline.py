"""Phase 1-5 wired together: clone → history → chunk → index → crew → guide.
Also handles adaptive re-plan (Phase 7) and job timeout guard.
"""
import threading
import time

import structlog

from . import config, jobs
from .crew import tools
from .crew.crew import adapt_plan, run_crew
from .guide.builder import build_guide
from .index.vectorstore import HybridIndex
from .ingestion.chunker import chunk_repo
from .ingestion.clone import clone_repo
from .ingestion.github_api import fetch_history
from .models import Guide

logger = structlog.get_logger(__name__)

# Tool context is global per process — serialize crew runs
# (use one uvicorn worker per job, or a proper queue, for true parallelism)
RUN_LOCK = threading.Lock()

# Maximum seconds a full pipeline is allowed to run
PIPELINE_TIMEOUT = 1200  # 20 minutes


def _index_dir(job_id: str):
    return config.INDEX_DIR / job_id


def run_pipeline(job_id: str) -> None:
    job = jobs.get_job(job_id)
    if job is None:
        logger.error("pipeline_no_job", job_id=job_id)
        return

    with RUN_LOCK:
        t0 = time.time()
        try:
            _do_pipeline(job_id, job, t0)
        except Exception as exc:
            elapsed = round(time.time() - t0, 1)
            logger.error("pipeline_error", job_id=job_id, error=str(exc), exc_info=exc)
            jobs.update_job(
                job_id,
                status="error",
                error=str(exc),
                message=f"❌ Error: {exc}",
                seconds=elapsed,
            )


def _do_pipeline(job_id: str, job: dict, t0: float) -> None:
    token = job.get("github_token") or config.GITHUB_TOKEN
    # --- Phase 1: Clone ---
    jobs.update_job(job_id, status="cloning", progress=5, message="🔄 Cloning repository…")
    path = clone_repo(job["repo"], token=token)

    if _timeout(t0):
        raise TimeoutError("Pipeline exceeded the maximum allowed time.")

    # --- Phase 1b: History ---
    jobs.update_job(
        job_id, status="fetching_history", progress=15, message="📜 Reading commits, PRs and issues…"
    )
    history, warnings = fetch_history(
        job["repo"], path, token, config.HISTORY_LIMIT
    )
    for w in warnings:
        jobs.update_job(job_id, message=f"⚠ {w}")
    jobs.save_json(job_id, ".history.json", history)

    if _timeout(t0):
        raise TimeoutError("Pipeline exceeded the maximum allowed time.")

    # --- Phase 1c + 2: Chunk & Index ---
    jobs.update_job(
        job_id, status="indexing", progress=30, message="🗂 Chunking and indexing code + history…"
    )
    chunks, stats = chunk_repo(path)
    chunks = chunks[: config.MAX_CHUNKS]
    code_index = HybridIndex.build(chunks)
    hist_index = HybridIndex.build(history)
    code_index.save(_index_dir(job_id) / "code")
    hist_index.save(_index_dir(job_id) / "history")
    stats["history_items"] = len(history)
    tools.set_context(path, code_index, hist_index, stats)
    logger.info("index_built", job_id=job_id, chunks=len(chunks), history=len(history))

    if _timeout(t0):
        raise TimeoutError("Pipeline exceeded the maximum allowed time.")

    # --- Phase 3-4: Crew ---
    jobs.update_job(job_id, status="crew_running", progress=45, message="🤖 Agents are working…")
    state = {"p": 45}

    def on_event(msg: str):
        state["p"] = min(90, state["p"] + 10)
        jobs.update_job(job_id, progress=state["p"], message=msg)

    outputs = run_crew(job["repo"], job["level"], job["goal"], on_event=on_event)

    # --- Phase 5: Build Guide ---
    jobs.update_job(job_id, status="building_guide", progress=93, message="📖 Building the guide…")
    guide = build_guide(job, outputs, stats)
    jobs.save_json(job_id, ".guide.json", guide.model_dump())

    elapsed = round(time.time() - t0, 1)
    jobs.update_job(
        job_id,
        status="done",
        progress=100,
        message=f"🎉 Guide ready! (took {elapsed}s)",
        seconds=elapsed,
    )
    logger.info("pipeline_done", job_id=job_id, seconds=elapsed)


def run_adapt(job_id: str) -> None:
    job = jobs.get_job(job_id)
    guide = jobs.load_json(job_id, ".guide.json")
    if job is None or guide is None:
        logger.error("adapt_missing_job", job_id=job_id)
        return

    with RUN_LOCK:
        t0 = time.time()
        try:
            _do_adapt(job_id, job, guide)
        except Exception as exc:
            logger.error("adapt_error", job_id=job_id, error=str(exc), exc_info=exc)
            jobs.update_job(
                job_id, status="error", error=str(exc), message=f"❌ Error: {exc}"
            )


def _do_adapt(job_id: str, job: dict, guide: dict) -> None:
    jobs.update_job(
        job_id, status="adapting", progress=20, message="🔁 Re-planning the remaining days…"
    )
    token = job.get("github_token") or config.GITHUB_TOKEN
    path = clone_repo(job["repo"], token=token)
    tools.set_context(
        path,
        HybridIndex.load(_index_dir(job_id) / "code"),
        HybridIndex.load(_index_dir(job_id) / "history"),
        guide.get("stats", {}),
    )
    done_days = max((r["day"] for r in job["quiz_results"]), default=0)
    new_plan, new_quiz = adapt_plan(
        job["repo"],
        job["level"],
        job["goal"],
        guide["plan"],
        guide["quiz"],
        job["weak_topics"],
        done_days,
    )

    if new_plan:
        guide["plan"] = new_plan.model_dump()
    if new_quiz:
        kept = [d for d in guide["quiz"]["days"] if d["day"] <= done_days]
        guide["quiz"]["days"] = kept + [
            d for d in new_quiz.model_dump()["days"] if d["day"] > done_days
        ]

    Guide.model_validate(guide)  # sanity-check the merged guide
    jobs.save_json(job_id, ".guide.json", guide)
    jobs.update_job(
        job_id,
        status="done",
        progress=100,
        message="✅ Plan adapted to your weak topics.",
    )
    logger.info("adapt_done", job_id=job_id)


def _timeout(t0: float, limit: int = PIPELINE_TIMEOUT) -> bool:
    return (time.time() - t0) > limit
