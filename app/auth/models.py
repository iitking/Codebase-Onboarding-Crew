"""Pydantic schemas for authentication and user management."""
from __future__ import annotations

import re
from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    email: str = Field(..., min_length=5, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)
    preferred_level: str = Field(default="intermediate")

    @field_validator("username")
    @classmethod
    def _validate_username(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[a-zA-Z0-9_\-\.]{3,40}$", v):
            raise ValueError("Username can only contain letters, numbers, dashes, and underscores.")
        return v

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v:
            raise ValueError("Invalid email address format.")
        return v


class UserLogin(BaseModel):
    username_or_email: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    created_at: float
    github_token_configured: bool = False
    preferred_level: str = "intermediate"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    preferred_level: str | None = None
    github_token: str | None = None


class DayProgressRequest(BaseModel):
    day: int = Field(..., ge=1, le=7)
    completed: bool = True
