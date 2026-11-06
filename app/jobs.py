"""Thread-safe JSON-file job store with TTL cleanup and atomic writes."""
import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

import structlog

from .config import settings

logger = structlog.get_logger(__name__)

_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}


def _path(job_id: str, suffix: str = ".json") -> Path:
    return settings.jobs_dir / f"{job_id}{suffix}"


def _atomic_write(path: Path, data: dict) -> None:
    """Write JSON atomically (write to temp, then rename) to avoid partial reads."""
    tmp_fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _save(job: dict) -> None:
    _atomic_write(_path(job["id"]), job)


def create_job(repo_url: str, repo: str, level: str, goal: str, github_token: str | None = None, user_id: str | None = None) -> dict:
    job_id = uuid.uuid4().hex[:10]
    job = {
        "id": job_id,
        "repo": repo,
        "repo_url": repo_url,
        "level": level,
        "goal": goal,
        "github_token": github_token,
        "user_id": user_id,
        "status": "queued",
        "progress": 0,
        "message": "Queued",
        "log": ["Queued"],
        "created": time.time(),
        "seconds": None,
        "error": None,
        "quiz_results": [],
        "weak_topics": [],
    }
    with _LOCK:
        _JOBS[job_id] = job
        _save(job)
    logger.debug("job_created", job_id=job_id, repo=repo)
    return job


def get_job(job_id: str) -> Optional[dict]:
    with _LOCK:
        if job_id in _JOBS:
            return _JOBS[job_id]
        p = _path(job_id)
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                _JOBS[job_id] = data
                return data
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("job_load_failed", job_id=job_id, error=str(exc))
    return None


def update_job(job_id: str, **kw) -> dict:
    with _LOCK:
        job = _JOBS[job_id]
        if "message" in kw:
            job["log"].append(kw["message"])
        job.update(kw)
        _save(job)
        return job


def save_json(job_id: str, suffix: str, data) -> None:
    _atomic_write(_path(job_id, suffix), data if isinstance(data, dict) else {"_": data})


def load_json(job_id: str, suffix: str) -> Optional[dict]:
    p = _path(job_id, suffix)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("json_load_failed", job_id=job_id, suffix=suffix, error=str(exc))
        return None


def cleanup_old_jobs(ttl_seconds: int = None) -> int:
    """Delete job files older than `ttl_seconds`. Returns number of jobs cleaned up."""
    ttl = ttl_seconds if ttl_seconds is not None else settings.job_ttl
    cutoff = time.time() - ttl
    removed = 0
    for p in settings.jobs_dir.glob("*.json"):
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
                removed += 1
        except OSError:
            pass
    logger.info("cleanup_jobs", removed=removed)
    return removed
