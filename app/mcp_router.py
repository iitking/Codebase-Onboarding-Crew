"""FastAPI Router exposing MCP (Model Context Protocol) over HTTP JSON-RPC."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from mcp_server.server import MCP_TOOLS, handle_mcp_request

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/tools")
def list_tools():
    """List available MCP tools."""
    return {"tools": MCP_TOOLS}


@router.post("")
async def mcp_endpoint(request: Request):
    """Handle standard JSON-RPC 2.0 MCP requests."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON"}},
        )

    res = handle_mcp_request(body)
    if res is None:
        return JSONResponse(status_code=204, content={})
    return JSONResponse(content=res)
