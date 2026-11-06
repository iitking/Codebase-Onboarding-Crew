"""Tests for Vector Store implementations: Hybrid, Qdrant, PgVector."""
import os
import tempfile
from pathlib import Path

os.environ["USE_EMBEDDINGS"] = "0"

from app.index.base import BaseVectorStore
from app.index.vectorstore import HybridIndex
from app.index.qdrant_store import QdrantVectorStore
from app.index.pgvector_store import PgVectorStore

SAMPLE_ITEMS = [
    {
        "id": "file1.py:1-10",
        "path": "file1.py",
        "symbol": "calculate_tax",
        "title": "calculate_tax",
        "text": "def calculate_tax(amount): return amount * 0.15",
    },
    {
        "id": "file2.py:1-10",
        "path": "file2.py",
        "symbol": "format_invoice",
        "title": "format_invoice",
        "text": "def format_invoice(id): return f'Invoice #{id}'",
    },
]


def test_hybrid_index_implements_base():
    idx = HybridIndex.build(SAMPLE_ITEMS)
    assert isinstance(idx, BaseVectorStore)
    hits = idx.search("calculate tax", k=1)
    assert len(hits) == 1
    assert hits[0]["symbol"] == "calculate_tax"


def test_hybrid_index_save_load():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        idx = HybridIndex.build(SAMPLE_ITEMS)
        idx.save(p)
        assert (p / "items.json").exists()

        loaded = HybridIndex.load(p)
        assert len(loaded.items) == 2
        hits = loaded.search("format invoice", k=1)
        assert hits[0]["symbol"] == "format_invoice"


def test_pgvector_store_fallback():
    pg = PgVectorStore.build(SAMPLE_ITEMS, table_name="test_table")
    hits = pg.search("invoice", k=2)
    assert len(hits) <= 2
    assert hits[0]["symbol"] in ("calculate_tax", "format_invoice")
