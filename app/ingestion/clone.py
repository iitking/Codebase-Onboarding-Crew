"""Phase 1a: clone the repository (cached per repo) with timeout and security guards."""
import re
import subprocess
import time
from pathlib import Path

import structlog

from ..config import settings

logger = structlog.get_logger(__name__)

_GH = re.compile(r"github\.com[/:](?P<owner>[\w.\-]{1,100})/(?P<name>[\w.\-]{1,100})")

# Maximum seconds to wait for a git clone/pull
CLONE_TIMEOUT = 120


def parse_repo_name(url: str) -> str:
    """Extract 'owner/name' from a GitHub URL. Raises ValueError on invalid input."""
    m = _GH.search(url.strip())
    if not m:
        raise ValueError("Enter a valid GitHub URL, e.g. https://github.com/owner/repo")
    owner, name = m.group("owner"), m.group("name")
    if name.endswith(".git"):
        name = name[:-4]
    # Prevent path traversal in the name
    if ".." in owner or ".." in name:
        raise ValueError("Invalid repository name.")
    return f"{owner}/{name}"


def clone_repo(repo_name: str, depth: int = 1000, token: str | None = None) -> Path:
    """
    Clone or pull the repo (supports both public and private repositories).

    Security:
      - Only GitHub HTTPS URLs — no ssh://, file://, etc.
      - Shell injection is avoided by using the `git` list-form subprocess call.
      - Destination is always inside REPOS_DIR (sandboxed).
      - Tokens are never logged or exposed in error messages.
    """
    # Defensive: re-validate repo_name looks safe
    if not re.match(r"^[\w.\-]{1,100}/[\w.\-]{1,100}$", repo_name):
        raise ValueError(f"Unsafe repo name: {repo_name!r}")

    effective_token = token or settings.github_token
    dest = settings.repos_dir / repo_name.replace("/", "__")

    # Ensure dest is still inside repos_dir (defence against unusual names)
    try:
        dest.resolve().relative_to(settings.repos_dir.resolve())
    except ValueError:
        raise ValueError("Repository path escape detected.")

    if effective_token:
        clone_url = f"https://x-access-token:{effective_token}@github.com/{repo_name}.git"
    else:
        clone_url = f"https://github.com/{repo_name}.git"

    if (dest / ".git").exists():
        logger.info("repo_pull", repo=repo_name, dest=str(dest), is_private=bool(effective_token))
        try:
            if effective_token:
                # Update origin URL with token for authenticated pull
                _run_git(["git", "-C", str(dest), "remote", "set-url", "origin", clone_url],
                         timeout=10, token_to_mask=effective_token)
            _run_git(["git", "-C", str(dest), "pull", "--depth", str(depth), "--ff-only"],
                     timeout=CLONE_TIMEOUT, token_to_mask=effective_token)
        except Exception as exc:
            logger.warning("repo_pull_failed", repo=repo_name, error=_mask_token(str(exc), effective_token))
        return dest

    logger.info("repo_clone", repo=repo_name, dest=str(dest), is_private=bool(effective_token))
    dest.parent.mkdir(parents=True, exist_ok=True)
    _run_git(
        ["git", "clone", "--depth", str(depth), "--", clone_url, str(dest)],
        timeout=CLONE_TIMEOUT,
        token_to_mask=effective_token,
    )
    return dest


def _mask_token(text: str, token: str | None) -> str:
    if not token or not text:
        return text
    return text.replace(token, "[MASKED_TOKEN]")


def _run_git(cmd: list[str], timeout: int, token_to_mask: str | None = None) -> str:
    """Run a git command safely (no shell=True). Raises on failure with masked token."""
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env={  # Minimal safe env for git
            "HOME": str(Path.home()),
            "PATH": "/usr/bin:/bin:/usr/local/bin",
            "GIT_TERMINAL_PROMPT": "0",  # Never prompt for credentials
        },
    )
    if result.returncode != 0:
        err_msg = _mask_token(result.stderr.strip()[:500], token_to_mask)
        raise RuntimeError(f"git error: {err_msg}")
    return result.stdout
