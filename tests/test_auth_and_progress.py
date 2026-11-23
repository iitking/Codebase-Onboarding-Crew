"""Tests for user authentication, password hashing, and progress tracking."""
import tempfile
from pathlib import Path

from app.auth.security import create_access_token, decode_access_token, hash_password, verify_password
from app import users


def test_password_hashing():
    raw = "SecretP@ssw0rd123"
    hashed = hash_password(raw)
    assert hashed.startswith("pbkdf2:sha256:")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_token_flow():
    payload = {"sub": "user_12345", "username": "alice"}
    token = create_access_token(payload, expires_delta_seconds=60)
    assert isinstance(token, str)

    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "user_12345"
    assert decoded["username"] == "alice"


def test_user_creation_and_progress(tmp_path, monkeypatch):
    monkeypatch.setattr(users, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(users, "_PROGRESS_FILE", tmp_path / "progress.json")

    user = users.create_user("bob", "bob@example.com", hash_password("pass123"), "senior")
    assert user["username"] == "bob"

    # Mark day 1 completed
    prog = users.set_day_completion(user["id"], "job_test", 1, True)
    assert 1 in prog["completed_days"]

    # Save guide
    saved = users.toggle_saved_guide(user["id"], "job_test", True)
    assert saved["saved"] is True
