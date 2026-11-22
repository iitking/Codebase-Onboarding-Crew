"""User and saved progress store with atomic JSON persistence."""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from app.config import settings

_LOCK = threading.Lock()
_USERS_FILE = settings.data_dir / "users.json"
_PROGRESS_FILE = settings.data_dir / "user_progress.json"


def _atomic_save(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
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


def _load_data(path: Path, default_val: Any) -> Any:
    if not path.exists():
        return default_val
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default_val


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------


def create_user(username: str, email: str, password_hash: str, preferred_level: str = "intermediate") -> dict[str, Any]:
    with _LOCK:
        users = _load_data(_USERS_FILE, {})
        # Check uniqueness
        for u in users.values():
            if u["username"].lower() == username.lower():
                raise ValueError("Username already taken.")
            if u["email"].lower() == email.lower():
                raise ValueError("Email already registered.")

        user_id = uuid.uuid4().hex[:12]
        user_record = {
            "id": user_id,
            "username": username,
            "email": email.lower(),
            "password_hash": password_hash,
            "preferred_level": preferred_level,
            "github_token": None,
            "created_at": time.time(),
        }
        users[user_id] = user_record
        _atomic_save(_USERS_FILE, users)
        return user_record


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    with _LOCK:
        users = _load_data(_USERS_FILE, {})
        return users.get(user_id)


def get_user_by_username_or_email(identifier: str) -> dict[str, Any] | None:
    with _LOCK:
        users = _load_data(_USERS_FILE, {})
        ident = identifier.strip().lower()
        for u in users.values():
            if u["username"].lower() == ident or u["email"].lower() == ident:
                return u
        return None


def update_user_profile(user_id: str, **kwargs) -> dict[str, Any] | None:
    with _LOCK:
        users = _load_data(_USERS_FILE, {})
        if user_id not in users:
            return None
        users[user_id].update(kwargs)
        _atomic_save(_USERS_FILE, users)
        return users[user_id]


# ---------------------------------------------------------------------------
# User Progress & Saved Guides
# ---------------------------------------------------------------------------


def get_user_progress(user_id: str, job_id: str) -> dict[str, Any]:
    with _LOCK:
        all_progress = _load_data(_PROGRESS_FILE, {})
        return all_progress.get(user_id, {}).get(
            job_id,
            {
                "completed_days": [],
                "saved": False,
                "last_active": time.time(),
            },
        )


def set_day_completion(user_id: str, job_id: str, day: int, completed: bool) -> dict[str, Any]:
    with _LOCK:
        all_progress = _load_data(_PROGRESS_FILE, {})
        user_map = all_progress.setdefault(user_id, {})
        job_prog = user_map.setdefault(
            job_id,
            {"completed_days": [], "saved": False, "last_active": time.time()},
        )
        days = set(job_prog.get("completed_days", []))
        if completed:
            days.add(day)
        else:
            days.discard(day)
        job_prog["completed_days"] = sorted(days)
        job_prog["last_active"] = time.time()
        _atomic_save(_PROGRESS_FILE, all_progress)
        return job_prog


def toggle_saved_guide(user_id: str, job_id: str, saved: bool | None = None) -> dict[str, Any]:
    with _LOCK:
        all_progress = _load_data(_PROGRESS_FILE, {})
        user_map = all_progress.setdefault(user_id, {})
        job_prog = user_map.setdefault(
            job_id,
            {"completed_days": [], "saved": False, "last_active": time.time()},
        )
        if saved is None:
            job_prog["saved"] = not job_prog.get("saved", False)
        else:
            job_prog["saved"] = saved
        job_prog["last_active"] = time.time()
        _atomic_save(_PROGRESS_FILE, all_progress)
        return job_prog


def list_user_saved_guides(user_id: str) -> list[dict[str, Any]]:
    with _LOCK:
        all_progress = _load_data(_PROGRESS_FILE, {})
        user_map = all_progress.get(user_id, {})
        saved_job_ids = [jid for jid, prog in user_map.items() if prog.get("saved", False)]

    from app import jobs

    results = []
    for jid in saved_job_ids:
        j = jobs.get_job(jid)
        if j:
            prog = get_user_progress(user_id, jid)
            results.append({**j, "user_progress": prog})
    return results


def list_user_jobs(user_id: str) -> list[dict[str, Any]]:
    from app import jobs

    all_jobs = []
    with _LOCK:
        all_progress = _load_data(_PROGRESS_FILE, {})
        user_map = all_progress.get(user_id, {})

    for p in settings.jobs_dir.glob("*.json"):
        if p.name.endswith(".guide.json") or p.name.endswith(".history.json"):
            continue
        try:
            j = json.loads(p.read_text())
            if j.get("user_id") == user_id or j.get("id") in user_map:
                prog = get_user_progress(user_id, j["id"])
                all_jobs.append({**j, "user_progress": prog})
        except Exception:
            pass

    return sorted(all_jobs, key=lambda x: x.get("created", 0), reverse=True)
