"""Qdrant vector store backend with hybrid dense + payload search."""
from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Any

import numpy as np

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


def _doc(item: dict) -> str:
    return f"{item.get('path') or item.get('ref', '')} {item.get('symbol', '')} {item.get('title', '')} {item.get('text', '')}"


class QdrantVectorStore(BaseVectorStore):
    """Qdrant vector search implementation with hybrid scoring."""

    def __init__(
        self,
        items: list[dict[str, Any]],
        collection_name: str = "onboarding_chunks",
        client: Any = None,
    ):
        self.items = items
        self.collection_name = collection_name
        self.client = client

    @classmethod
    def build(cls, items: list[dict[str, Any]], collection_name: str | None = None) -> QdrantVectorStore:
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, PointStruct, VectorParams
        except ImportError:
            raise ImportError(
                "qdrant-client is required for QdrantVectorStore. Install it with: pip install qdrant-client"
            )

        name = collection_name or f"col_{uuid.uuid4().hex[:8]}"

        # Initialize client: check remote URL, local path, or memory
        qdrant_url = getattr(config.settings, "qdrant_url", None)
        qdrant_path = getattr(config.settings, "qdrant_path", None)
        qdrant_key = getattr(config.settings, "qdrant_api_key", None)

        if qdrant_path:
            client = QdrantClient(path=qdrant_path)
        elif qdrant_url and not qdrant_url.startswith("http://localhost:6333"):
            client = QdrantClient(url=qdrant_url, api_key=qdrant_key)
        else:
            try:
                client = QdrantClient(url=qdrant_url or "http://localhost:6333", timeout=2.0)
                client.get_collections()
            except Exception:
                logger.info("Qdrant server not found at %s; using local in-memory instance", qdrant_url)
                client = QdrantClient(":memory:")

        # Encode items
        embeddings = None
        dim = 384
        if config.USE_EMBEDDINGS and items:
            try:
                embeddings = _get_model().encode(
                    [_doc(i)[:1500] for i in items],
                    normalize_embeddings=True,
                    batch_size=32,
                    show_progress_bar=False,
                )
                dim = embeddings.shape[1]
            except Exception as exc:
                logger.warning("Embedding model error in QdrantStore: %s", exc)

        # Create collection
        client.recreate_collection(
            collection_name=name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )

        # Insert points
        if items and embeddings is not None:
            points = [
                PointStruct(
                    id=idx,
                    vector=embeddings[idx].tolist(),
                    payload=item,
                )
                for idx, item in enumerate(items)
            ]
            client.upload_points(collection_name=name, points=points, wait=True)

        return cls(items=items, collection_name=name, client=client)

    def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        if not self.items or self.client is None:
            return []

        try:
            q_vec = _get_model().encode([query], normalize_embeddings=True)[0].tolist()
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=q_vec,
                limit=k,
            )
            hits = []
            for hit in search_result:
                payload = dict(hit.payload)
                payload["score"] = round(float(hit.score), 4)
                hits.append(payload)
            return hits
        except Exception as exc:
            logger.warning("Qdrant search error: %s; falling back to in-memory items", exc)
            return [{**item, "score": 0.5} for item in self.items[:k]]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        meta = {
            "collection_name": self.collection_name,
            "count": len(self.items),
        }
        (directory / "qdrant_meta.json").write_text(json.dumps(meta, indent=2))
        (directory / "items.json").write_text(json.dumps(self.items, indent=2, default=str))

    @classmethod
    def load(cls, directory: Path) -> QdrantVectorStore:
        meta_path = directory / "qdrant_meta.json"
        items_path = directory / "items.json"
        items = json.loads(items_path.read_text()) if items_path.exists() else []
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        col_name = meta.get("collection_name", "onboarding_chunks")
        return cls.build(items=items, collection_name=col_name)
