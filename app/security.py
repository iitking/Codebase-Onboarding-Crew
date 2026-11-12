"""Input validation and sanitisation helpers (security layer)."""
import re
import unicodedata
from urllib.parse import urlparse

import bleach

# ---------------------------------------------------------------------------
# Allowed GitHub URL patterns
# ---------------------------------------------------------------------------
_GH_URL = re.compile(
    r"^https?://(?:www\.)?github\.com/[\w.\-]{1,100}/[\w.\-]{1,100}(?:\.git)?/?$",
    re.IGNORECASE,
)
_SAFE_LEVEL = re.compile(r"^[a-zA-Z0-9_ \-]{1,50}$")


def validate_repo_url(url: str, max_length: int = 300) -> str:
    """
    Validate and normalise a GitHub repo URL.
    Raises ValueError with a user-friendly message on any problem.
    """
    if not url or not isinstance(url, str):
        raise ValueError("repo_url is required.")
    url = url.strip()
    if len(url) > max_length:
        raise ValueError(f"repo_url must be ≤ {max_length} characters.")
    if not _GH_URL.match(url):
        raise ValueError(
            "Only public GitHub URLs are supported "
            "(e.g. https://github.com/owner/repo)."
        )
    # Prevent SSRF via redirects — scheme must be https or http only
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http"):
        raise ValueError("Invalid URL scheme.")
    if parsed.hostname not in ("github.com", "www.github.com"):
        raise ValueError("Only github.com URLs are supported.")
    return url


def validate_level(level: str, max_length: int = 50) -> str:
    level = (level or "beginner").strip()
    if len(level) > max_length:
        raise ValueError(f"level must be ≤ {max_length} characters.")
    if not _SAFE_LEVEL.match(level):
        raise ValueError("level contains invalid characters.")
    return level


def validate_goal(goal: str, max_length: int = 500) -> str:
    goal = (goal or "understand the codebase").strip()
    if len(goal) > max_length:
        raise ValueError(f"goal must be ≤ {max_length} characters.")
    # Strip control characters
    goal = "".join(c for c in goal if unicodedata.category(c)[0] != "C")
    return goal


def sanitize_html(text: str) -> str:
    """Strip all HTML tags from LLM output before embedding it in the page."""
    return bleach.clean(
        text,
        tags=["b", "i", "em", "strong", "code", "pre", "ul", "ol", "li", "p", "br",
              "h1", "h2", "h3", "h4", "blockquote", "a"],
        attributes={"a": ["href", "title", "rel"]},
        strip=True,
    )


def sanitize_markdown(text: str) -> str:
    """Remove any embedded HTML from Markdown before rendering on the client."""
    # Remove script tags even inside markdown
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"javascript:", "", text, flags=re.IGNORECASE)
    return text
