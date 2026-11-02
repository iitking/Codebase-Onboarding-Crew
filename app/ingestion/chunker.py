"""Phase 1c: structure-aware chunking. Stdlib only.

Python files are split with the `ast` module (functions / classes), other languages by
top-level declaration regex, docs by markdown headings. Oversized pieces get sliding windows.
(Upgrade path: swap in tree-sitter for exact parsing of every language.)
"""
import ast
import os
import re
from collections import Counter
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "dist", "build", "venv", ".venv", "__pycache__", ".next",
             "target", "vendor", ".idea", ".vscode", "coverage", ".pytest_cache", ".mypy_cache"}
SKIP_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock",
              "Pipfile.lock", "go.sum"}
LANGS = {".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript",
         ".tsx": "typescript", ".go": "go", ".java": "java", ".rs": "rust", ".rb": "ruby",
         ".php": "php", ".c": "c", ".h": "c", ".cpp": "cpp", ".cs": "csharp", ".kt": "kotlin",
         ".swift": "swift", ".md": "markdown", ".rst": "markdown", ".toml": "config",
         ".yaml": "config", ".yml": "config"}
KEEP_JSON = {"package.json", "tsconfig.json"}

MAX_FILE_BYTES = 200_000
MAX_CHARS = 1800
WINDOW, OVERLAP = 60, 10

_DECL = re.compile(
    r"^(export\s+)?(default\s+)?(async\s+)?(function|class|interface|enum|struct|trait|impl|fn|func|def|module|type)\b"
    r"|^pub\s+(fn|struct|enum|trait|impl)\b|^(public|private|protected|internal)\s"
)
_HEADING = re.compile(r"^#{1,3}\s")


def iter_repo_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name in SKIP_FILES:
                continue
            p = Path(dirpath) / name
            ext = p.suffix.lower()
            if ext == ".json" and name not in KEEP_JSON:
                continue
            if ext in LANGS or name in KEEP_JSON:
                try:
                    if p.stat().st_size <= MAX_FILE_BYTES:
                        yield p
                except OSError:
                    continue


def _mk(rel, lang, start, end, symbol, text):
    return {"id": f"{rel}:{start}-{end}", "path": rel, "language": lang, "start": start,
            "end": end, "symbol": symbol, "title": symbol, "text": text[:4000]}


def _emit(lines, rel, lang, s, e, symbol):
    """Emit lines[s-1:e] (1-indexed, inclusive) as one chunk, or sliding windows if it is large."""
    text = "\n".join(lines[s - 1:e])
    if not text.strip():
        return []
    if len(text) <= MAX_CHARS:
        return [_mk(rel, lang, s, e, symbol, text)]
    out, i, part = [], s - 1, 1
    while i < e:
        seg = lines[i:min(i + WINDOW, e)]
        out.append(_mk(rel, lang, i + 1, i + len(seg), f"{symbol} (part {part})", "\n".join(seg)))
        if i + WINDOW >= e:
            break
        i += WINDOW - OVERLAP
        part += 1
    return out


def _start_line(node):
    return min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])


def _chunk_python(src, lines, rel):
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return _chunk_by_regex(lines, rel, "python", _DECL)
    defs = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    ranges = []
    for node in tree.body:
        s, e = _start_line(node), node.end_lineno
        sym = node.name if isinstance(node, defs) else None
        if sym is None and ranges and ranges[-1][2] is None:
            ranges[-1] = (ranges[-1][0], e, None)  # merge adjacent module-level statements
        else:
            ranges.append((s, e, sym))
    out = []
    for s, e, sym in ranges:
        out += _emit(lines, rel, "python", s, e, sym or "module-level code")
    return out


def _chunk_by_regex(lines, rel, lang, pattern):
    idx = [i for i, l in enumerate(lines) if pattern.match(l)]
    if not idx:
        return _emit(lines, rel, lang, 1, len(lines), "file")
    cuts = idx if idx[0] == 0 else [0] + idx
    segs = list(zip(cuts, cuts[1:] + [len(lines)]))
    out, cur = [], None
    for s, e in segs:
        if cur is None:
            cur = (s, e)
        elif len("\n".join(lines[cur[0]:e])) <= MAX_CHARS:
            cur = (cur[0], e)
        else:
            out += _emit(lines, rel, lang, cur[0] + 1, cur[1], lines[cur[0]].strip()[:80] or "block")
            cur = (s, e)
    if cur:
        out += _emit(lines, rel, lang, cur[0] + 1, cur[1], lines[cur[0]].strip()[:80] or "block")
    return out


def chunk_file(root: Path, path: Path) -> list[dict]:
    try:
        src = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    if "\x00" in src or not src.strip():
        return []
    rel = path.relative_to(root).as_posix()
    lang = LANGS.get(path.suffix.lower(), "config")
    lines = src.splitlines()

    # Try tree-sitter exact AST parsing first
    try:
        from .treesitter_chunker import chunk_with_tree_sitter
        ts_chunks = chunk_with_tree_sitter(src, lines, rel, lang, emit_fn=_emit)
        if ts_chunks is not None:
            return ts_chunks
    except Exception:
        pass

    if lang == "python":
        return _chunk_python(src, lines, rel)
    if lang == "markdown":
        return _chunk_by_regex(lines, rel, lang, _HEADING)
    if lang == "config":
        return _emit(lines, rel, lang, 1, len(lines), "file")
    return _chunk_by_regex(lines, rel, lang, _DECL)


def chunk_repo(root: Path):
    """Returns (chunks, stats)."""
    root = Path(root)
    chunks, langs, files = [], Counter(), 0
    for p in iter_repo_files(root):
        c = chunk_file(root, p)
        if c:
            files += 1
            langs[c[0]["language"]] += 1
            chunks += c
    return chunks, {"files": files, "chunks": len(chunks), "languages": dict(langs.most_common())}
