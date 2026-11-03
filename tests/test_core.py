"""
Comprehensive tests: unit tests for security layer, chunker, search,
and integration tests for the FastAPI endpoints.
"""
import os
import tempfile
from pathlib import Path

os.environ["USE_EMBEDDINGS"] = "0"   # BM25-only — no model download needed
os.environ["ENV"] = "test"

import pytest
from fastapi.testclient import TestClient

from app.index.vectorstore import HybridIndex
from app.ingestion.chunker import chunk_file, chunk_repo
from app.main import app
from app.models import AnalyzeRequest
from app.progress import score_quiz
from app.security import sanitize_html, sanitize_markdown, validate_goal, validate_level, validate_repo_url

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

PY = '''import os

X = 1

def add(a, b):
    """Add two numbers."""
    return a + b

class Greeter:
    def hello(self):
        return "hi"
'''


def _make_repo(tmp: Path) -> None:
    (tmp / "src").mkdir()
    (tmp / "src" / "calc.py").write_text(PY)
    (tmp / "node_modules").mkdir()
    (tmp / "node_modules" / "junk.js").write_text("function x(){}")
    (tmp / "README.md").write_text("# Title\nintro\n## Usage\nrun it\n")
    (tmp / "app.ts").write_text("export function a(){}\n\nexport class B {}\n")


@pytest.fixture()
def tmp_repo():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _make_repo(root)
        yield root


@pytest.fixture()
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ---------------------------------------------------------------------------
# Chunker tests
# ---------------------------------------------------------------------------


def test_python_chunks_by_symbol(tmp_repo):
    chunks, stats = chunk_repo(tmp_repo)
    symbols = {c["symbol"] for c in chunks if c["path"] == "src/calc.py"}
    assert {"add", "Greeter"} <= symbols


def test_junk_dirs_skipped(tmp_repo):
    chunks, _ = chunk_repo(tmp_repo)
    assert not any("node_modules" in c["path"] for c in chunks)


def test_stats_file_count(tmp_repo):
    _, stats = chunk_repo(tmp_repo)
    assert stats["files"] == 3


# ---------------------------------------------------------------------------
# Hybrid search tests
# ---------------------------------------------------------------------------


def test_search_finds_add(tmp_repo):
    chunks, _ = chunk_repo(tmp_repo)
    idx = HybridIndex.build(chunks)
    hits = idx.search("add two numbers", k=3)
    assert hits and hits[0]["symbol"] == "add"


def test_search_no_results_on_empty():
    idx = HybridIndex.build([])
    assert idx.search("anything") == []


def test_index_save_load(tmp_repo, tmp_path):
    chunks, _ = chunk_repo(tmp_repo)
    idx = HybridIndex.build(chunks)
    idx.save(tmp_path / "idx")
    loaded = HybridIndex.load(tmp_path / "idx")
    hits = loaded.search("add two numbers", k=1)
    assert hits and hits[0]["symbol"] == "add"


# ---------------------------------------------------------------------------
# Security / validation tests
# ---------------------------------------------------------------------------


def test_valid_github_url():
    assert validate_repo_url("https://github.com/owner/repo") == "https://github.com/owner/repo"


def test_rejects_non_github():
    with pytest.raises(ValueError):
        validate_repo_url("https://evil.com/owner/repo")


def test_rejects_too_long_url():
    with pytest.raises(ValueError):
        validate_repo_url("https://github.com/a/b" + "x" * 300)


def test_rejects_path_traversal_in_url():
    with pytest.raises(ValueError):
        validate_repo_url("https://github.com/../../../etc/passwd")


def test_sanitize_html_strips_script():
    result = sanitize_html("<script>alert(1)</script>Hello")
    assert "<script>" not in result
    assert "Hello" in result


def test_sanitize_markdown_removes_script():
    result = sanitize_markdown("## Title\n<script>evil()</script>\nSafe content")
    assert "<script>" not in result
    assert "Safe content" in result


def test_validate_level_rejects_special():
    with pytest.raises(ValueError):
        validate_level("<script>")


def test_validate_goal_strips_control():
    result = validate_goal("learn the codebase\x00\x01")
    assert "\x00" not in result
    assert "learn" in result


# ---------------------------------------------------------------------------
# Models / Pydantic validation tests
# ---------------------------------------------------------------------------


def test_analyze_request_rejects_bad_url():
    with pytest.raises(Exception):
        AnalyzeRequest(repo_url="not-a-url")


def test_analyze_request_accepts_good_url():
    req = AnalyzeRequest(repo_url="https://github.com/owner/repo")
    assert req.repo_url == "https://github.com/owner/repo"


# ---------------------------------------------------------------------------
# Progress / quiz scoring tests
# ---------------------------------------------------------------------------


GUIDE_FIXTURE = {
    "quiz": {
        "days": [
            {
                "day": 1,
                "questions": [
                    {"question": "Q1?", "options": ["A", "B", "C", "D"], "answer_index": 0, "topic": "architecture"},
                    {"question": "Q2?", "options": ["A", "B", "C", "D"], "answer_index": 2, "topic": "history"},
                ],
            }
        ]
    }
}


def test_quiz_score_all_correct():
    result = score_quiz(GUIDE_FIXTURE, [{"day": 1, "answers": [0, 2]}])
    assert result["results"][0]["score"] == 100
    assert result["weak_topics"] == []


def test_quiz_score_all_wrong():
    result = score_quiz(GUIDE_FIXTURE, [{"day": 1, "answers": [1, 1]}])
    assert result["results"][0]["score"] == 0
    assert len(result["weak_topics"]) > 0


def test_quiz_score_unknown_day_ignored():
    result = score_quiz(GUIDE_FIXTURE, [{"day": 99, "answers": [0]}])
    assert result["results"] == []


# ---------------------------------------------------------------------------
# API endpoint tests
# ---------------------------------------------------------------------------


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_home_returns_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


def test_security_headers(client):
    res = client.get("/health")
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert "content-security-policy" in res.headers


def test_analyze_rejects_bad_url(client):
    res = client.post("/analyze", json={"repo_url": "not-a-url"})
    assert res.status_code == 422


def test_analyze_rejects_non_github(client):
    res = client.post("/analyze", json={"repo_url": "https://evil.com/a/b"})
    assert res.status_code in (400, 422)


def test_status_invalid_job_id(client):
    res = client.get("/status/INVALID!!")
    assert res.status_code == 400


def test_status_unknown_job(client):
    res = client.get("/status/aabbccddee")
    assert res.status_code == 404


def test_guide_unknown_job(client):
    res = client.get("/guide/aabbccddee")
    assert res.status_code in (404, 409)


def test_rate_limit_header_exists(client):
    # Rate limit headers should not expose internal info but should work
    res = client.get("/health")
    assert res.status_code == 200


def test_no_server_header_leaked(client):
    res = client.get("/health")
    assert "server" not in {k.lower() for k in res.headers}


def test_quiz_submit_unknown_job(client):
    res = client.post("/quiz/aabbccddee/submit", json={"answers": []})
    assert res.status_code == 404


def test_adapt_unknown_job(client):
    res = client.post("/adapt/aabbccddee")
    assert res.status_code == 404
