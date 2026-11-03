"""Base abstract interface for all vector store backends (Hybrid, Qdrant, PgVector)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BaseVectorStore(ABC):
    """Abstract interface for storing and retrieving code chunks and history items."""

    @abstractmethod
    def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        """Search the store for query and return top-k matches with scores."""
        raise NotImplementedError

    @abstractmethod
    def save(self, directory: Path) -> None:
        """Persist index or metadata to directory."""
        raise NotImplementedError

    @classmethod
    @abstractmethod
    def load(cls, directory: Path) -> BaseVectorStore:
        """Load index from directory."""
        raise NotImplementedError
