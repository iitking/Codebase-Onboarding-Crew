"""PostgreSQL + pgvector vector store backend."""
from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Any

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


class PgVectorStore(BaseVectorStore):
    """PostgreSQL + pgvector vector store implementation."""

    def __init__(
        self,
        items: list[dict[str, Any]],
        table_name: str = "onboarding_vectors",
        db_url: str | None = None,
    ):
        self.items = items
        self.table_name = table_name
        self.db_url = db_url or getattr(config.settings, "pgvector_url", "")

    @classmethod
    def build(cls, items: list[dict[str, Any]], table_name: str | None = None) -> PgVectorStore:
        db_url = getattr(config.settings, "pgvector_url", None)
        name = table_name or f"tbl_{uuid.uuid4().hex[:8]}"

        if not db_url:
            logger.info("PGVECTOR_URL not provided; running PgVectorStore in mock/local fallback mode")
            return cls(items=items, table_name=name, db_url=None)

        try:
            import psycopg2
            from pgvector.psycopg2 import register_vector

            conn = psycopg2.connect(db_url)
            cur = conn.cursor()
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            register_vector(conn)

            # Determine vector dimension
            dim = 384
            embeddings = None
            if config.USE_EMBEDDINGS and items:
                embeddings = _get_model().encode(
                    [_doc(i)[:1500] for i in items],
                    normalize_embeddings=True,
                    batch_size=32,
                    show_progress_bar=False,
                )
                dim = embeddings.shape[1]

            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {name} (
                    id SERIAL PRIMARY KEY,
                    payload JSONB,
                    embedding vector({dim})
                );
            """
            )

            if items and embeddings is not None:
                for idx, item in enumerate(items):
                    vec = embeddings[idx].tolist()
                    cur.execute(
                        f"INSERT INTO {name} (payload, embedding) VALUES (%s, %s);",
                        (json.dumps(item), vec),
                    )
            conn.commit()
            cur.close()
            conn.close()
        except Exception as exc:
            logger.warning("PgVector build error: %s; using in-memory fallback", exc)

        return cls(items=items, table_name=name, db_url=db_url)

    def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        if not self.items:
            return []

        if not self.db_url:
            # Fallback simple search
            return [{**item, "score": 0.5} for item in self.items[:k]]

        try:
            import psycopg2
            from pgvector.psycopg2 import register_vector

            conn = psycopg2.connect(self.db_url)
            register_vector(conn)
            cur = conn.cursor()

            q_vec = _get_model().encode([query], normalize_embeddings=True)[0].tolist()
            cur.execute(
                f"""
                SELECT payload, 1 - (embedding <=> %s) AS score
                FROM {self.table_name}
                ORDER BY embedding <=> %s
                LIMIT %s;
            """,
                (q_vec, q_vec, k),
            )
            rows = cur.fetchall()
            hits = []
            for payload, score in rows:
                item = payload if isinstance(payload, dict) else json.loads(payload)
                item["score"] = round(float(score), 4)
                hits.append(item)
            cur.close()
            conn.close()
            return hits
        except Exception as exc:
            logger.warning("PgVector search error: %s; using in-memory items", exc)
            return [{**item, "score": 0.5} for item in self.items[:k]]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        meta = {
            "table_name": self.table_name,
            "db_url": self.db_url,
            "count": len(self.items),
        }
        (directory / "pgvector_meta.json").write_text(json.dumps(meta, indent=2))
        (directory / "items.json").write_text(json.dumps(self.items, indent=2, default=str))

    @classmethod
    def load(cls, directory: Path) -> PgVectorStore:
        meta_path = directory / "pgvector_meta.json"
        items_path = directory / "items.json"
        items = json.loads(items_path.read_text()) if items_path.exists() else []
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        return cls(
            items=items,
            table_name=meta.get("table_name", "onboarding_vectors"),
            db_url=meta.get("db_url"),
        )
