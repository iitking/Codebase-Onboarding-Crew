"""Phase 2: Vector store backends — Hybrid (BM25 + Dense + RRF), Qdrant, and PgVector.

Unified interface for code chunks and git history indexing.
"""
from __future__ import annotations

import json
import logging
import pickle
import re
from pathlib import Path
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from .. import config
from .base import BaseVectorStore

logger = logging.getLogger(__name__)

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(config.EMBED_MODEL)
    return _model


def tokenize(text: str) -> list[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # camelCase -> camel Case
    return [w.lower() for w in re.findall(r"[A-Za-z]+|\d+", text)]


def _doc(item: dict) -> str:
    return f"{item.get('path') or item.get('ref', '')} {item.get('symbol', '')} {item.get('title', '')} {item.get('text', '')}"


class HybridIndex(BaseVectorStore):
    """Local hybrid search combining BM25 keyword matching + dense embeddings via RRF."""

    def __init__(self, items: list[dict[str, Any]], embeddings: np.ndarray | None = None):
        self.items = items
        self.embeddings = embeddings
        self.bm25 = BM25Okapi([tokenize(_doc(i)) or ["_"] for i in items]) if items else None

    @classmethod
    def build(cls, items: list[dict[str, Any]]) -> BaseVectorStore:
        # Check if user selected Qdrant or PgVector
        backend = getattr(config.settings, "vector_store", "hybrid").lower()
        if backend == "qdrant":
            try:
                from .qdrant_store import QdrantVectorStore

                return QdrantVectorStore.build(items)
            except Exception as exc:
                logger.warning("Could not build Qdrant store (%s); falling back to local HybridIndex", exc)
        elif backend == "pgvector":
            try:
                from .pgvector_store import PgVectorStore

                return PgVectorStore.build(items)
            except Exception as exc:
                logger.warning("Could not build PgVector store (%s); falling back to local HybridIndex", exc)

        emb = None
        if config.USE_EMBEDDINGS and items:
            try:
                emb = _get_model().encode(
                    [_doc(i)[:1500] for i in items],
                    normalize_embeddings=True,
                    batch_size=32,
                    show_progress_bar=False,
                )
            except Exception as e:
                logger.debug("Embeddings disabled (%s); using BM25 only", type(e).__name__)
        return cls(items, emb)

    def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        if not self.items:
            return []
        fused: dict[int, float] = {}
        if self.bm25:
            scores = self.bm25.get_scores(tokenize(query) or ["_"])
            for rank, i in enumerate(np.argsort(-scores)[:50]):
                if scores[i] <= 0:
                    break
                fused[int(i)] = fused.get(int(i), 0.0) + 1 / (60 + rank)
        if self.embeddings is not None:
            try:
                q = _get_model().encode([query], normalize_embeddings=True)[0]
                for rank, i in enumerate(np.argsort(-(self.embeddings @ q))[:50]):
                    fused[int(i)] = fused.get(int(i), 0.0) + 1 / (60 + rank)
            except Exception:
                pass
        top = sorted(fused.items(), key=lambda x: -x[1])[:k]
        return [{**self.items[i], "score": round(s, 4)} for i, s in top]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        # Use safe JSON serialization for items
        (directory / "items.json").write_text(json.dumps(self.items, indent=2, default=str))
        # Keep pickle for backwards compatibility
        (directory / "items.pkl").write_bytes(pickle.dumps(self.items))
        if self.embeddings is not None:
            np.save(directory / "embeddings.npy", self.embeddings)

    @classmethod
    def load(cls, directory: Path) -> BaseVectorStore:
        # Check backend files first
        if (directory / "qdrant_meta.json").exists():
            from .qdrant_store import QdrantVectorStore

            return QdrantVectorStore.load(directory)
        if (directory / "pgvector_meta.json").exists():
            from .pgvector_store import PgVectorStore

            return PgVectorStore.load(directory)

        items_json = directory / "items.json"
        if items_json.exists():
            items = json.loads(items_json.read_text())
        else:
            items = pickle.loads((directory / "items.pkl").read_bytes())

        emb_path = directory / "embeddings.npy"
        return cls(items, np.load(emb_path) if emb_path.exists() else None)
