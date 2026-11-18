"""Model Context Protocol (MCP) server for Filesystem and GitHub tools.

Implements JSON-RPC 2.0 stdio protocol for compatibility with Claude Desktop,
Cursor, Antigravity, and VS Code, and provides an HTTP/ASGI handler for FastAPI.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from app.config import settings

# ---------------------------------------------------------------------------
# Tool Definitions (MCP Schema)
# ---------------------------------------------------------------------------

MCP_TOOLS = [
    {
        "name": "filesystem_list_directory",
        "description": "List files and directories inside a cloned repository.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to the repository root directory or repo name (e.g. owner__repo)",
                },
                "subpath": {
                    "type": "string",
                    "description": "Relative path inside the repo to list (empty for root)",
                    "default": "",
                },
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "filesystem_read_file",
        "description": "Read content of a file with line numbers or optional line ranges.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to the repository root directory or repo name",
                },
                "file_path": {
                    "type": "string",
                    "description": "Relative path to the file inside the repo",
                },
                "start_line": {
                    "type": "integer",
                    "description": "Optional 1-based start line",
                    "default": 1,
                },
                "end_line": {
                    "type": "integer",
                    "description": "Optional 1-based end line",
                    "default": -1,
                },
            },
            "required": ["repo_path", "file_path"],
        },
    },
    {
        "name": "filesystem_get_overview",
        "description": "Return folder tree, structure summary, and key config files (README, pyproject, package.json).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {
                    "type": "string",
                    "description": "Path to repository root directory or repo name",
                },
            },
            "required": ["repo_path"],
        },
    },
    {
        "name": "github_fetch_commits",
        "description": "Fetch recent git commits with SHAs, authors, dates, and commit messages.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_name": {
                    "type": "string",
                    "description": "GitHub repository name (e.g. 'owner/repo')",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum commits to return (default 50)",
                    "default": 50,
                },
            },
            "required": ["repo_name"],
        },
    },
    {
        "name": "github_fetch_pull_requests",
        "description": "Fetch closed/merged pull requests with titles, descriptions, and PR numbers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_name": {
                    "type": "string",
                    "description": "GitHub repository name (e.g. 'owner/repo')",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum PRs to fetch (default 30)",
                    "default": 30,
                },
                "state": {
                    "type": "string",
                    "description": "PR state: 'closed', 'open', or 'all'",
                    "default": "closed",
                },
            },
            "required": ["repo_name"],
        },
    },
    {
        "name": "github_fetch_issues",
        "description": "Fetch repository issues to understand problem reports and historical context.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_name": {
                    "type": "string",
                    "description": "GitHub repository name (e.g. 'owner/repo')",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum issues to fetch (default 30)",
                    "default": 30,
                },
            },
            "required": ["repo_name"],
        },
    },
    {
        "name": "codebase_search_hybrid",
        "description": "Search indexed code chunks or history items by query using BM25 and vector search.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "string",
                    "description": "The job ID that has an indexed repository",
                },
                "index_type": {
                    "type": "string",
                    "description": "'code' or 'history'",
                    "default": "code",
                },
                "query": {
                    "type": "string",
                    "description": "Search query",
                },
                "k": {
                    "type": "integer",
                    "description": "Number of top results",
                    "default": 5,
                },
            },
            "required": ["job_id", "query"],
        },
    },
]

# ---------------------------------------------------------------------------
# Tool Implementations
# ---------------------------------------------------------------------------


def _resolve_repo_path(repo_path: str) -> Path:
    p = Path(repo_path)
    if p.is_dir():
        return p
    # Try finding in settings.repos_dir
    candidate = settings.repos_dir / repo_path.replace("/", "__")
    if candidate.is_dir():
        return candidate
    raise ValueError(f"Repository path not found: {repo_path}")


def _safe_rel(root: Path, rel: str) -> Path:
    target = (root / rel.lstrip("/")).resolve()
    if target != root and root not in target.parents:
        raise ValueError("Access denied: path is outside repository.")
    return target


def execute_tool(name: str, arguments: dict[str, Any]) -> Any:
    if name == "filesystem_list_directory":
        root = _resolve_repo_path(arguments["repo_path"])
        sub = arguments.get("subpath", "")
        target = _safe_rel(root, sub)
        if not target.is_dir():
            return {"error": f"'{sub}' is not a directory"}
        items = []
        for e in sorted(target.iterdir()):
            if e.name.startswith(".") and e.name != ".github":
                continue
            items.append({"name": e.name, "type": "directory" if e.is_dir() else "file"})
        return {"path": sub, "entries": items}

    elif name == "filesystem_read_file":
        root = _resolve_repo_path(arguments["repo_path"])
        file_path = arguments["file_path"]
        target = _safe_rel(root, file_path)
        if not target.is_file():
            return {"error": f"'{file_path}' is not a file"}
        text = target.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        start = max(1, arguments.get("start_line", 1))
        end = arguments.get("end_line", -1)
        if end == -1 or end > len(lines):
            end = len(lines)
        selected = lines[start - 1 : end]
        numbered = [f"{start + i}: {line}" for i, line in enumerate(selected)]
        return {
            "file": file_path,
            "total_lines": len(lines),
            "start_line": start,
            "end_line": end,
            "content": "\n".join(numbered),
        }

    elif name == "filesystem_get_overview":
        root = _resolve_repo_path(arguments["repo_path"])
        from app.crew.tools import _tree
        overview = {
            "tree": _tree(root, depth=2)[:100],
            "key_files": {},
        }
        for fn in ("README.md", "pyproject.toml", "package.json", "go.mod", "Cargo.toml"):
            fp = root / fn
            if fp.exists():
                overview["key_files"][fn] = fp.read_text(errors="ignore")[:1500]
        return overview

    elif name == "github_fetch_commits":
        from app.ingestion.github_api import local_commits
        root = _resolve_repo_path(arguments["repo_name"])
        limit = arguments.get("limit", 50)
        return {"commits": local_commits(root, limit)}

    elif name == "github_fetch_pull_requests":
        from app.ingestion.github_api import _gh_items
        repo_name = arguments["repo_name"]
        limit = arguments.get("limit", 30)
        items = _gh_items(repo_name, settings.github_token, limit)
        prs = [i for i in items if i.get("kind") == "pr"]
        return {"pull_requests": prs}

    elif name == "github_fetch_issues":
        from app.ingestion.github_api import _gh_items
        repo_name = arguments["repo_name"]
        limit = arguments.get("limit", 30)
        items = _gh_items(repo_name, settings.github_token, limit)
        issues = [i for i in items if i.get("kind") == "issue"]
        return {"issues": issues}

    elif name == "codebase_search_hybrid":
        job_id = arguments["job_id"]
        index_type = arguments.get("index_type", "code")
        query = arguments["query"]
        k = arguments.get("k", 5)
        from app.index.vectorstore import HybridIndex
        idx_dir = settings.index_dir / job_id / index_type
        if not idx_dir.exists():
            return {"error": f"Index for job {job_id} ({index_type}) does not exist"}
        idx = HybridIndex.load(idx_dir)
        hits = idx.search(query, k=k)
        return {"hits": hits}

    raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# JSON-RPC 2.0 Protocol Handler
# ---------------------------------------------------------------------------


def handle_mcp_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False},
                },
                "serverInfo": {
                    "name": "codebase-onboarding-mcp-server",
                    "version": "1.0.0",
                },
            },
        }

    elif method == "notifications/initialized":
        return None

    elif method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": MCP_TOOLS},
        }

    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        try:
            output = execute_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(output, indent=2, default=str)}
                    ],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error executing {tool_name}: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio_server():
    """Run JSON-RPC 2.0 loop reading from stdin and writing to stdout."""
    sys.stderr.write("Codebase Onboarding MCP server started on stdio...\n")
    sys.stderr.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            res = handle_mcp_request(req)
            if res is not None:
                sys.stdout.write(json.dumps(res) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            err_res = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err_res) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
