"""Pydantic schemas: crew structured output, API requests, job/guide models."""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Crew structured output
# ---------------------------------------------------------------------------


class DayPlan(BaseModel):
    day: int = Field(..., ge=1, le=7)
    title: str = Field(..., min_length=1, max_length=200)
    focus: str = Field(..., min_length=1, max_length=500)
    files: list[str] = Field(default_factory=list, max_length=10)
    why_it_matters: str = Field(default="", max_length=1000)
    exercise: str = Field(default="", max_length=1000)
    topics: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("files", mode="before")
    @classmethod
    def _cap_files(cls, v):
        return v[:10] if isinstance(v, list) else v


class LearningPlan(BaseModel):
    days: list[DayPlan] = Field(..., min_length=1, max_length=7)


class QuizQuestion(BaseModel):
    question: str = Field(..., min_length=5, max_length=600)
    options: list[str] = Field(..., min_length=4, max_length=4)
    answer_index: int = Field(..., ge=0, le=3)
    explanation: str = Field(default="", max_length=600)
    topic: str = Field(default="general", max_length=100)

    @field_validator("answer_index")
    @classmethod
    def _valid_answer(cls, v, info):
        # Validated after options are set
        return v


class DayQuiz(BaseModel):
    day: int = Field(..., ge=1, le=7)
    questions: list[QuizQuestion] = Field(..., min_length=1, max_length=10)


class Quiz(BaseModel):
    days: list[DayQuiz] = Field(..., min_length=1, max_length=7)


class Guide(BaseModel):
    repo: str
    level: str
    goal: str
    architecture_md: str
    history_md: str
    plan: LearningPlan
    quiz: Quiz
    stats: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# API request models  (security: strict validators)
# ---------------------------------------------------------------------------

_GH_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/[\w.\-]{1,100}/[\w.\-]{1,100}(?:\.git)?/?$",
    re.IGNORECASE,
)


class AnalyzeRequest(BaseModel):
    repo_url: str = Field(..., min_length=10, max_length=300)
    level: str = Field(default="beginner", min_length=1, max_length=50)
    goal: str = Field(
        default="understand the codebase and make my first contribution",
        min_length=1,
        max_length=500,
    )
    github_token: str | None = Field(default=None, max_length=200, description="Optional GitHub Personal Access Token for private repos")

    @field_validator("repo_url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip()
        if not _GH_RE.match(v):
            raise ValueError(
                "Only public GitHub URLs are supported "
                "(e.g. https://github.com/owner/repo)."
            )
        return v

    @field_validator("level")
    @classmethod
    def _level(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[a-zA-Z0-9_ \-]{1,50}$", v):
            raise ValueError("level contains invalid characters.")
        return v

    @field_validator("goal")
    @classmethod
    def _goal(cls, v: str) -> str:
        # Strip C0/C1 control characters
        import unicodedata
        return "".join(c for c in v.strip() if unicodedata.category(c)[0] != "C")


class DayAnswers(BaseModel):
    day: int = Field(..., ge=1, le=7)
    answers: list[int] = Field(..., max_length=20)  # chosen option index, -1 = unanswered


class SubmitRequest(BaseModel):
    answers: list[DayAnswers] = Field(..., max_length=7)
