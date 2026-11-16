"""Unit tests for Tree-sitter AST and fallback chunking."""
import os
import tempfile
from pathlib import Path

os.environ["USE_EMBEDDINGS"] = "0"

from app.ingestion.chunker import chunk_file, chunk_repo
from app.ingestion.treesitter_chunker import chunk_with_tree_sitter

TS_CODE = """
export interface User {
    id: string;
    name: string;
}

export function getUser(id: string): User {
    return { id, name: "Alice" };
}

export class UserService {
    private users: User[] = [];

    public addUser(u: User): void {
        this.users.push(u);
    }
}
"""


def test_chunk_with_tree_sitter_or_fallback():
    lines = TS_CODE.strip().splitlines()
    # If tree-sitter is installed and grammar available, returns chunks; otherwise returns None (safe fallback)
    chunks = chunk_with_tree_sitter(TS_CODE, lines, "src/user.ts", "typescript")
    if chunks is not None:
        symbols = [c["symbol"] for c in chunks]
        assert len(chunks) >= 1
    else:
        # Fallback to standard chunker
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "user.ts"
            f.write_text(TS_CODE)
            res = chunk_file(root, f)
            assert len(res) >= 1
