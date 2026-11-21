"""Tests for Model Context Protocol (MCP) server tools and JSON-RPC handler."""
from mcp_server.server import MCP_TOOLS, handle_mcp_request


def test_mcp_initialize():
    req = {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "initialize",
        "params": {},
    }
    res = handle_mcp_request(req)
    assert res["jsonrpc"] == "2.0"
    assert res["id"] == "1"
    assert res["result"]["serverInfo"]["name"] == "codebase-onboarding-mcp-server"


def test_mcp_tools_list():
    req = {
        "jsonrpc": "2.0",
        "id": "2",
        "method": "tools/list",
        "params": {},
    }
    res = handle_mcp_request(req)
    tools = res["result"]["tools"]
    tool_names = [t["name"] for t in tools]
    assert "filesystem_list_directory" in tool_names
    assert "filesystem_read_file" in tool_names
    assert "filesystem_get_overview" in tool_names
    assert "github_fetch_commits" in tool_names
    assert "codebase_search_hybrid" in tool_names


def test_mcp_unknown_method():
    req = {
        "jsonrpc": "2.0",
        "id": "99",
        "method": "unknown_tool_or_method",
        "params": {},
    }
    res = handle_mcp_request(req)
    assert res["error"]["code"] == -32601
