"""Phase 3: tools the agents can call — with strict path sandboxing."""
from pathlib import Path
from typing import Optional

import structlog
from crewai.tools import tool
from git import InvalidGitRepositoryError, Repo

from ..ingestion.chunker import SKIP_DIRS

logger = structlog.get_logger(__name__)

_CTX: dict = {}

_MAX_READ_BYTES = 8_000
_MAX_TREE_LINES = 200


def set_context(
    repo_path: Path,
    code_index,
    history_index,
    stats: Optional[dict] = None,
) -> None:
    _CTX.update(
        repo_path=Path(repo_path).resolve(),
        code=code_index,
        history=history_index,
        stats=stats or {},
    )


def _safe(rel: str) -> Path:
    """Resolve a relative path inside the repo root. Raises ValueError on escape."""
    if not rel:
        return _CTX["repo_path"]
    root: Path = _CTX["repo_path"]
    # Strip leading slashes / ..  components before resolving
    rel = rel.lstrip("/").strip()
    resolved = (root / rel).resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"Path {rel!r} is outside the repository.")
    return resolved


def _tree(root: Path, depth: int = 2, prefix: str = "") -> list[str]:
    lines: list[str] = []
    try:
        entries = sorted(root.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except OSError:
        return lines
    for e in entries:
        if e.name in SKIP_DIRS or (e.name.startswith(".") and e.name != ".github"):
            continue
        lines.append(f"{prefix}{e.name}{'/' if e.is_dir() else ''}")
        if e.is_dir() and depth > 1:
            lines += _tree(e, depth - 1, prefix + "  ")
    return lines


# ---------------------------------------------------------------------------
# Agent tools
# ---------------------------------------------------------------------------


@tool("Get Repo Overview")
def get_repo_overview(scope: str = "all") -> str:
    """Return the folder tree (2 levels), language breakdown, and start of key files
    (README, pyproject, package.json, requirements, go.mod). Call this first.
    Always pass scope='all'."""
    root = _CTX["repo_path"]
    parts = [
        "## Folder tree",
        "\n".join(_tree(root)[:_MAX_TREE_LINES]),
        "\n## Stats",
        str(_CTX.get("stats", {})),
    ]
    for name in ("README.md", "pyproject.toml", "package.json", "requirements.txt", "go.mod", "Cargo.toml"):
        f = root / name
        if f.exists():
            parts.append(f"\n## {name}\n{f.read_text(errors='ignore')[:1500]}")
    return "\n".join(parts)


@tool("List Directory")
def list_directory(path: str = "") -> str:
    """List files and folders inside a directory of the repository
    (relative path, '' for root)."""
    try:
        p = _safe(path)
        if not p.is_dir():
            return f"Error: {path!r} is not a directory."
        names = sorted(
            f"{e.name}{'/' if e.is_dir() else ''}"
            for e in p.iterdir()
            if e.name not in SKIP_DIRS
        )
        return "\n".join(names[:_MAX_TREE_LINES]) or "(empty)"
    except Exception as exc:
        return f"Error: {exc}"


@tool("Read File")
def read_file(path: str) -> str:
    """Read a source file from the repository (relative path).
    Returns up to 8 000 characters."""
    try:
        p = _safe(path)
        if not p.is_file():
            return f"Error: {path!r} is not a file. Use List Directory to find the right path."
        return p.read_text(errors="ignore")[:_MAX_READ_BYTES]
    except Exception as exc:
        return f"Error: {exc}"


@tool("Search Code")
def search_code(query: str) -> str:
    """Search the indexed code (hybrid keyword + semantic).
    Returns top chunks with file path and line range."""
    if not query or not isinstance(query, str):
        return "Error: query is required."
    hits = _CTX["code"].search(query[:500], k=5)
    if not hits:
        return "No results."
    return "\n\n".join(
        f"[{h['path']}:{h['start']}-{h['end']}] {h['symbol']}\n{h['text'][:1200]}"
        for h in hits
    )


@tool("Search History")
def search_history(query: str) -> str:
    """Search commits, pull requests and issues to find WHY something was built or changed.
    Each result has a reference (commit SHA or #number) that you MUST cite."""
    if not query or not isinstance(query, str):
        return "Error: query is required."
    hits = _CTX["history"].search(query[:500], k=6)
    if not hits:
        return "No results."
    return "\n\n".join(
        f"[{h['kind']} {h['ref']} | {h['date']}] {h['title']}\n{h['text'][:700]}"
        for h in hits
    )


@tool("File History")
def file_history(path: str) -> str:
    """List the most recent commits that touched a given file (SHA, date, message)."""
    try:
        repo = Repo(_CTX["repo_path"])
    except InvalidGitRepositoryError:
        return "Error: not a git repository."
    try:
        # Validate path first
        _safe(path)
        rows = [
            f"{c.hexsha[:10]} | {c.committed_datetime.date()} | {c.message.strip().splitlines()[0][:150]}"
            for c in repo.iter_commits(paths=path, max_count=10)
        ]
        return "\n".join(rows) or "No commits found for that path."
    except Exception as exc:
        return f"Error: {exc}"
