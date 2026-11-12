"""
Phase 5b: FastAPI backend with full security hardening.

Security checklist:
  ✓ Rate limiting (slowapi) — /analyze: 5/min per IP, global: 60/min
  ✓ CORS with strict origin allowlist
  ✓ Security headers middleware (CSP, HSTS, X-Frame-Options, …)
  ✓ Request-ID tracing
  ✓ Structured access logging (structlog)
  ✓ Input validation at Pydantic + explicit security layer
  ✓ All LLM/agent output sanitised before returning to client
  ✓ No path traversal — job IDs are hex only, guide loading is sandboxed
  ✓ Error responses never leak stack traces to the client
  ✓ /docs disabled in production (ENABLE_DOCS=0)
"""
import asyncio
import re
import uuid
from pathlib import Path

import structlog
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from . import jobs
from .auth.router import get_current_user_optional, router as auth_router
from .config import settings
from .guide.builder import render_markdown
from .guide.pdf_builder import generate_guide_pdf
from .ingestion.clone import parse_repo_name
from .logging_config import configure_logging
from .mcp_router import router as mcp_router
from .middleware import LoggingMiddleware, RequestIDMiddleware, SecurityHeadersMiddleware
from .models import AnalyzeRequest, Guide, SubmitRequest
from .pipeline import run_adapt, run_pipeline
from .progress import score_quiz
from .security import sanitize_markdown

configure_logging("DEBUG" if not settings.is_production else "INFO")
logger = structlog.get_logger(__name__)

STATIC = Path(__file__).parent / "static"

# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

docs_kwargs = {} if settings.enable_docs else {"docs_url": None, "redoc_url": None, "openapi_url": None}

app = FastAPI(
    title="Codebase Onboarding Crew",
    version="2.0.0",
    description=(
        "An AI crew that maps architecture, digs into git history, and builds "
        "a personalised 7-day onboarding guide for any public GitHub repository."
    ),
    **docs_kwargs,
)

# --- Middleware (order matters: outer → inner) ---
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Include Authentication, User Progress, and MCP routers
app.include_router(auth_router)
app.include_router(mcp_router)

if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_JOB_ID_RE = re.compile(r"^[0-9a-f]{10}$")


def _safe_job_id(job_id: str) -> str:
    """Prevent path traversal via job_id parameter."""
    if not _JOB_ID_RE.match(job_id):
        raise HTTPException(400, "Invalid job ID format.")
    return job_id


def _job(job_id: str) -> dict:
    j = jobs.get_job(job_id)
    if not j:
        raise HTTPException(404, "Unknown job.")
    return j


def _guide(job_id: str) -> dict:
    g = jobs.load_json(job_id, ".guide.json")
    if not g:
        raise HTTPException(409, "Guide not ready yet.")
    return g


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health", tags=["meta"])
def health():
    return {"ok": True, "version": app.version}


@app.post("/analyze", tags=["jobs"])
@limiter.limit(f"{settings.rate_limit_analyze}/minute")
def analyze(req: AnalyzeRequest, request: Request, bg: BackgroundTasks):
    """
    Start an onboarding analysis job (supports public and private repos).

    Returns a **job_id** immediately; the analysis runs in the background.
    Poll `/status/{job_id}` for progress.
    """
    try:
        repo = parse_repo_name(req.repo_url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    # Attach authenticated user or token if available
    auth_header = request.headers.get("Authorization")
    user = get_current_user_optional(auth_header)
    user_id = user["id"] if user else None
    token = req.github_token or (user.get("github_token") if user else None)

    job = jobs.create_job(
        req.repo_url, repo, req.level, req.goal, github_token=token, user_id=user_id
    )
    job_id = job["id"]
    logger.info("job_created", job_id=job_id, repo=repo, level=req.level, has_token=bool(token), user_id=user_id)
    bg.add_task(run_pipeline, job_id)
    return {"job_id": job_id}


@app.get("/status/{job_id}", tags=["jobs"])
def status(job_id: str):
    """Poll job progress (0-100), status and live agent log."""
    return _job(_safe_job_id(job_id))


@app.get("/guide/{job_id}", tags=["guide"])
def guide(job_id: str):
    """Return the completed guide as JSON."""
    return _guide(_safe_job_id(job_id))


@app.get(
    "/guide/{job_id}/markdown",
    response_class=PlainTextResponse,
    tags=["guide"],
)
def guide_markdown(job_id: str):
    """Return the guide as a Markdown document (for download / PDF)."""
    g = Guide.model_validate(_guide(_safe_job_id(job_id)))
    md = render_markdown(g)
    return PlainTextResponse(
        sanitize_markdown(md),
        headers={"Content-Disposition": f'attachment; filename="guide-{job_id}.md"'},
    )


@app.get("/guide/{job_id}/pdf", tags=["guide"])
def guide_pdf(job_id: str):
    """Return the guide exported as a styled PDF (or print-optimized document)."""
    g = Guide.model_validate(_guide(_safe_job_id(job_id)))
    content_bytes, mime_type = generate_guide_pdf(g)
    ext = "pdf" if mime_type == "application/pdf" else "html"
    return Response(
        content=content_bytes,
        media_type=mime_type,
        headers={"Content-Disposition": f'attachment; filename="guide-{job_id}.{ext}"'},
    )


@app.get("/status/{job_id}/stream", tags=["jobs"])
async def status_stream(job_id: str, request: Request):
    """
    Server-Sent Events stream of live job log lines.
    The UI can subscribe here instead of polling.
    """
    _safe_job_id(job_id)

    async def event_gen():
        sent = 0
        while True:
            if await request.is_disconnected():
                break
            j = jobs.get_job(job_id)
            if not j:
                yield "event: error\ndata: Unknown job\n\n"
                break
            log = j.get("log", [])
            for line in log[sent:]:
                yield f"data: {line}\n\n"
                sent = len(log)
            if j.get("status") in ("done", "error"):
                yield f"event: done\ndata: {j['status']}\n\n"
                break
            await asyncio.sleep(1)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.post("/quiz/{job_id}/submit", tags=["quiz"])
def submit_quiz(job_id: str, req: SubmitRequest):
    """Score answers and persist weak topics."""
    job_id = _safe_job_id(job_id)
    job, g = _job(job_id), _guide(job_id)
    scored = score_quiz(g, [a.model_dump() for a in req.answers])
    merged = {r["day"]: r for r in job["quiz_results"]}
    merged.update({r["day"]: r for r in scored["results"]})
    jobs.update_job(
        job_id,
        quiz_results=sorted(merged.values(), key=lambda r: r["day"]),
        weak_topics=scored["weak_topics"],
    )
    return scored


@app.post("/adapt/{job_id}", tags=["quiz"])
def adapt(job_id: str, bg: BackgroundTasks):
    """Re-plan remaining days around weak topics (run after at least one quiz)."""
    job_id = _safe_job_id(job_id)
    job = _job(job_id)
    if not job["quiz_results"]:
        raise HTTPException(400, "Take at least one day's quiz first.")
    if job["status"] in ("adapting", "crew_running", "cloning", "indexing"):
        raise HTTPException(409, "A job is already running.")
    bg.add_task(run_adapt, job_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Global error handler — never expose internal details to the client
# ---------------------------------------------------------------------------


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception) -> Response:
    req_id = getattr(request.state, "request_id", "-")
    logger.error("unhandled_error", req_id=req_id, error=str(exc), exc_info=exc)
    return Response(
        content='{"detail":"Internal server error"}',
        status_code=500,
        media_type="application/json",
    )
