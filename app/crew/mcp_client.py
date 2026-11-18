"""CrewAI tool connector for MCP (Model Context Protocol) tools."""
from __future__ import annotations

import json
from typing import Any

from crewai.tools import tool

from mcp_server.server import execute_tool


def make_crew_tool(tool_name: str, description: str):
    """Dynamically create a CrewAI tool wrapper for an MCP tool."""

    @tool(tool_name)
    def _invoker(**kwargs) -> str:
        f"""{description}"""
        try:
            res = execute_tool(tool_name, kwargs)
            return json.dumps(res, indent=2, default=str)
        except Exception as exc:
            return f"Error executing {tool_name}: {exc}"

    return _invoker
