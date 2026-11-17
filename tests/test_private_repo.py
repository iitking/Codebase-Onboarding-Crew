"""Tests for private repository cloning and token masking security."""
from app.ingestion.clone import _mask_token, parse_repo_name


def test_token_masking():
    raw_error = "fatal: repository 'https://x-access-token:ghp_SECRETTOKEN12345@github.com/org/private.git' not found"
    masked = _mask_token(raw_error, "ghp_SECRETTOKEN12345")
    assert "ghp_SECRETTOKEN12345" not in masked
    assert "[MASKED_TOKEN]" in masked


def test_parse_repo_name_valid():
    assert parse_repo_name("https://github.com/myorg/secret-core.git") == "myorg/secret-core"
    assert parse_repo_name("https://github.com/user/project") == "user/project"
