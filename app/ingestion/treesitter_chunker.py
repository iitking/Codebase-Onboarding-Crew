"""Phase 1c+: Tree-sitter AST chunker for exact parsing in every language.

Extracts functions, classes, interfaces, structs, traits, methods, and types
using concrete syntax trees. Falls back gracefully if tree-sitter or a specific
language grammar is not installed in the environment.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

# Tree-sitter node queries/types per language
# Maps language name to node types representing symbols we want to chunk
NODE_TYPES_MAP: dict[str, set[str]] = {
    "python": {
        "function_definition",
        "class_definition",
        "async_function_definition",
        "decorated_definition",
    },
    "javascript": {
        "function_declaration",
        "class_declaration",
        "method_definition",
        "export_statement",
        "lexical_declaration",
    },
    "typescript": {
        "function_declaration",
        "class_declaration",
        "method_definition",
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
        "export_statement",
    },
    "go": {
        "function_declaration",
        "method_declaration",
        "type_declaration",
    },
    "rust": {
        "function_item",
        "struct_item",
        "enum_item",
        "trait_item",
        "impl_item",
    },
    "java": {
        "class_declaration",
        "interface_declaration",
        "method_declaration",
        "constructor_declaration",
    },
    "c": {
        "function_definition",
        "struct_specifier",
        "enum_specifier",
    },
    "cpp": {
        "function_definition",
        "class_specifier",
        "struct_specifier",
        "namespace_definition",
    },
    "ruby": {
        "method",
        "class",
        "module",
    },
    "php": {
        "function_definition",
        "class_declaration",
        "interface_declaration",
        "trait_declaration",
    },
}

_PARSER_CACHE: dict[str, Any] = {}
_LANG_AVAILABLE: dict[str, bool] = {}


def _get_tree_sitter_parser(lang: str) -> Any | None:
    """Attempt to load a tree-sitter parser and language grammar."""
    if lang in _PARSER_CACHE:
        return _PARSER_CACHE[lang]

    if _LANG_AVAILABLE.get(lang) is False:
        return None

    try:
        from tree_sitter import Language, Parser

        # Support both tree_sitter >= 0.22 and older versions
        language_module_name = f"tree_sitter_{lang}"
        try:
            import importlib

            mod = importlib.import_module(language_module_name)
            # Modern tree_sitter has language() function in language package
            if hasattr(mod, "language"):
                ts_lang = Language(mod.language())
            elif hasattr(Language, f"{lang}"):
                ts_lang = getattr(Language, lang)()
            else:
                _LANG_AVAILABLE[lang] = False
                return None

            parser = Parser()
            if hasattr(parser, "set_language"):
                parser.set_language(ts_lang)
            else:
                parser.language = ts_lang

            _PARSER_CACHE[lang] = parser
            _LANG_AVAILABLE[lang] = True
            return parser
        except ImportError:
            _LANG_AVAILABLE[lang] = False
            return None
    except Exception as exc:
        logger.debug("Tree-sitter not available for %s: %s", lang, exc)
        _LANG_AVAILABLE[lang] = False
        return None


def _get_node_name(node: Any, code_bytes: bytes) -> str:
    """Extract symbol name from AST node."""
    # Check for name field
    name_node = node.child_by_field_name("name")
    if name_node:
        return code_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8", errors="ignore")

    # Check for identifier child
    for child in node.children:
        if child.type in ("identifier", "type_identifier", "name"):
            return code_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="ignore")

    # Fallback to node type
    return node.type


def chunk_with_tree_sitter(
    src: str,
    lines: list[str],
    rel_path: str,
    lang: str,
    max_chars: int = 1800,
    emit_fn: Callable[[list[str], str, str, int, int, str], list[dict]] | None = None,
) -> list[dict] | None:
    """Parse source file using tree-sitter AST and return structured chunks.

    Returns None if tree-sitter is unavailable for this language or parsing fails,
    prompting the caller to fall back to the built-in regex/ast chunker.
    """
    parser = _get_tree_sitter_parser(lang)
    if parser is None:
        return None

    target_types = NODE_TYPES_MAP.get(lang)
    if not target_types:
        return None

    code_bytes = src.encode("utf-8")
    try:
        tree = parser.parse(code_bytes)
    except Exception as exc:
        logger.debug("Tree-sitter parse error for %s: %s", rel_path, exc)
        return None

    root_node = tree.root_node
    if not root_node.children:
        return None

    chunks: list[dict] = []
    ranges: list[tuple[int, int, str]] = []

    def visit(node: Any):
        if node.type in target_types:
            start_line = node.start_point[0] + 1  # 1-indexed
            end_line = node.end_point[0] + 1
            symbol_name = _get_node_name(node, code_bytes)
            ranges.append((start_line, end_line, f"{symbol_name} ({node.type})"))
            return  # do not recurse into nested symbols to keep chunks coherent
        for child in node.children:
            visit(child)

    visit(root_node)

    if not ranges:
        return None

    # Merge or emit chunks
    if emit_fn is None:
        from .chunker import _emit
        emit_fn = _emit

    for start_l, end_l, sym in ranges:
        chunks += emit_fn(lines, rel_path, lang, start_l, end_l, sym)

    return chunks if chunks else None
