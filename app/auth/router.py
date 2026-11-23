"""Authentication and user progress API routes."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from .models import (
    DayProgressRequest,
    ProfileUpdateRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from .security import create_access_token, decode_access_token, hash_password, verify_password
from app import users

router = APIRouter(prefix="/api", tags=["auth_and_user"])


def _to_user_response(user_dict: dict) -> UserResponse:
    return UserResponse(
        id=user_dict["id"],
        username=user_dict["username"],
        email=user_dict["email"],
        created_at=user_dict["created_at"],
        github_token_configured=bool(user_dict.get("github_token")),
        preferred_level=user_dict.get("preferred_level", "intermediate"),
    )


def get_current_user_optional(authorization: Annotated[str | None, Header()] = None) -> dict | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        return None
    user = users.get_user_by_id(payload["sub"])
    return user


def get_current_user(user: Annotated[dict | None, Depends(get_current_user_optional)]) -> dict:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


# ---------------------------------------------------------------------------
# Auth Endpoints
# ---------------------------------------------------------------------------


@router.post("/auth/register", response_model=TokenResponse)
def register(req: UserRegister):
    pwd_hash = hash_password(req.password)
    try:
        user = users.create_user(
            username=req.username,
            email=req.email,
            password_hash=pwd_hash,
            preferred_level=req.preferred_level,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    token = create_access_token({"sub": user["id"], "username": user["username"]})
    return TokenResponse(access_token=token, user=_to_user_response(user))


@router.post("/auth/login", response_model=TokenResponse)
def login(req: UserLogin):
    user = users.get_user_by_username_or_email(req.username_or_email)
    if not user or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Invalid username/email or password.")

    token = create_access_token({"sub": user["id"], "username": user["username"]})
    return TokenResponse(access_token=token, user=_to_user_response(user))


@router.get("/auth/me", response_model=UserResponse)
def get_me(user: Annotated[dict, Depends(get_current_user)]):
    return _to_user_response(user)


@router.put("/auth/profile", response_model=UserResponse)
def update_profile(req: ProfileUpdateRequest, user: Annotated[dict, Depends(get_current_user)]):
    updates = {}
    if req.preferred_level is not None:
        updates["preferred_level"] = req.preferred_level
    if req.github_token is not None:
        updates["github_token"] = req.github_token.strip() or None
    updated = users.update_user_profile(user["id"], **updates)
    return _to_user_response(updated or user)


# ---------------------------------------------------------------------------
# User Progress & Saved Guides Endpoints
# ---------------------------------------------------------------------------


@router.get("/user/jobs")
def get_my_jobs(user: Annotated[dict, Depends(get_current_user)]):
    """List all onboarding jobs initiated or saved by the current user."""
    return users.list_user_jobs(user["id"])


@router.get("/user/saved")
def get_my_saved_guides(user: Annotated[dict, Depends(get_current_user)]):
    """List all bookmarked guides for the current user."""
    return users.list_user_saved_guides(user["id"])


@router.get("/user/progress/{job_id}")
def get_job_progress(job_id: str, user: Annotated[dict, Depends(get_current_user)]):
    """Get per-user progress details for a specific onboarding job."""
    return users.get_user_progress(user["id"], job_id)


@router.post("/user/progress/{job_id}/day")
def update_day_progress(
    job_id: str,
    req: DayProgressRequest,
    user: Annotated[dict, Depends(get_current_user)],
):
    """Mark a specific day as completed or incomplete."""
    return users.set_day_completion(user["id"], job_id, req.day, req.completed)


@router.post("/user/saved/{job_id}")
def toggle_save(job_id: str, user: Annotated[dict, Depends(get_current_user)]):
    """Toggle save/bookmark status of a guide for the current user."""
    return users.toggle_saved_guide(user["id"], job_id)
