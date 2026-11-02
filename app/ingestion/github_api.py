"""Phase 1b: collect commits (local git), PRs and issues (GitHub API) with retry."""
import time
from itertools import islice
from pathlib import Path
from typing import Optional

import structlog
from git import Repo

logger = structlog.get_logger(__name__)

_MAX_TEXT = 1500
_MAX_FILES = 8
_RETRIES = 3
_RETRY_DELAY = 2.0  # seconds


def local_commits(repo_path: Path, limit: int) -> list[dict]:
    repo = Repo(repo_path)
    items = []
    for c in islice(repo.iter_commits(), limit):
        try:
            files = list(c.stats.files.keys())[:_MAX_FILES]
        except Exception:
            files = []
        msg = c.message.strip()
        items.append(
            {
                "kind": "commit",
                "ref": c.hexsha[:10],
                "date": c.committed_datetime.date().isoformat(),
                "title": msg.split("\n")[0][:200],
                "author": (c.author.name or "")[:100],
                "text": msg[:_MAX_TEXT] + (("\nFiles: " + ", ".join(files)) if files else ""),
            }
        )
    return items


def _gh_items_with_retry(repo_name: str, token: Optional[str], limit: int) -> list[dict]:
    """Fetch PRs and issues from GitHub API with exponential back-off."""
    for attempt in range(_RETRIES):
        try:
            return _gh_items(repo_name, token, limit)
        except Exception as exc:
            if attempt == _RETRIES - 1:
                raise
            wait = _RETRY_DELAY * (2 ** attempt)
            logger.warning("github_api_retry", attempt=attempt + 1, error=str(exc), wait=wait)
            time.sleep(wait)
    return []  # unreachable


def _gh_items(repo_name: str, token: Optional[str], limit: int) -> list[dict]:
    from github import Github, RateLimitExceededException

    gh = Github(token) if token else Github()
    try:
        repo = gh.get_repo(repo_name)
    except Exception as exc:
        raise RuntimeError(f"Cannot access repo {repo_name!r}: {exc}") from exc

    items: list[dict] = []

    try:
        for p in islice(repo.get_pulls(state="closed", sort="updated", direction="desc"), limit):
            items.append(
                {
                    "kind": "pr",
                    "ref": f"#{p.number}",
                    "date": p.created_at.date().isoformat(),
                    "title": (p.title or "")[:200],
                    "author": (p.user.login if p.user else "")[:100],
                    "text": f"{p.title}\n{(p.body or '')[:_MAX_TEXT]}\nMerged: {p.merged_at is not None}",
                }
            )
    except RateLimitExceededException:
        logger.warning("github_rate_limit_prs")

    try:
        for i in islice(repo.get_issues(state="all", sort="updated", direction="desc"), limit):
            if i.pull_request:
                continue
            items.append(
                {
                    "kind": "issue",
                    "ref": f"#{i.number}",
                    "date": i.created_at.date().isoformat(),
                    "title": (i.title or "")[:200],
                    "author": (i.user.login if i.user else "")[:100],
                    "text": f"{i.title}\n{(i.body or '')[:_MAX_TEXT]}",
                }
            )
    except RateLimitExceededException:
        logger.warning("github_rate_limit_issues")

    return items


def fetch_history(
    repo_name: str, repo_path: Path, token: Optional[str], limit: int = 300
) -> tuple[list[dict], list[str]]:
    """Return (items, warnings). Commits always work; PRs/issues need network."""
    warnings: list[str] = []
    items = local_commits(repo_path, limit)
    try:
        items += _gh_items_with_retry(repo_name, token, limit)
        logger.info("history_fetched", commits=len(items))
    except Exception as exc:
        msg = (
            f"Could not fetch PRs/issues ({type(exc).__name__}: {exc}). "
            "Set GITHUB_TOKEN for higher rate limit. Using commits only."
        )
        warnings.append(msg)
        logger.warning("github_api_failed", error=str(exc))
    return items, warnings
