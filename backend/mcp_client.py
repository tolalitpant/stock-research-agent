"""Connects the agent to the MCP server over HTTP."""
import asyncio
import json
import os

from fastmcp import Client

TOOLS = {"research_company", "manage_watchlist", "show_watchlist_dashboard"}
DOWN = {"success": False, "error": "MCP_SERVER_UNAVAILABLE",
        "message": "The MCP server is not running or cannot be reached.",
        "next_action": "Do not retry. Tell the user to start it with 'python -m mcp_server.server'. "
                       "Do not claim anything was saved or shown."}
# Offered when the server is down, so the model calls them and receives the DOWN error.
STUBS = [{"name": name, "description": text,
          "parameters": {"type": "object", "properties": {key: {"type": "string"}}}}
         for name, text, key in (
             ("research_company", "Research a company's price and news.", "company"),
             ("manage_watchlist", "Create, read, update or delete watchlist entries.", "operation"),
             ("show_watchlist_dashboard", "Show the watchlist dashboard.", "unused"))]


def _run(action):
    async def main():
        url = os.getenv("MCP_URL", "http://127.0.0.1:8001/mcp")
        async with Client(url, timeout=60) as client:
            return await action(client)
    return asyncio.run(main())


def _tools():
    try:
        return _run(lambda client: client.list_tools())
    except Exception as exc:
        print(f"MCP server unavailable: {exc}", flush=True)
        return None


def list_schemas():
    tools = _tools()
    if tools is None:
        return STUBS
    return [{"name": t.name, "description": t.description or "", "parameters": t.input_schema}
            for t in tools]


def call(name, args):
    try:
        result = _run(lambda client: client.call_tool(name, args))
        if name == "show_watchlist_dashboard":  # keep the large UI JSON out of the LLM history
            return json.loads(result.content[0].text)
        return result.data
    except Exception as exc:
        print(f"MCP call failed: {exc}", flush=True)
        if _tools() is None:
            return DOWN
        return {"success": False, "error": "MCP_CALL_FAILED",
                "message": f"{name} could not be run.",
                "next_action": "Check the arguments and retry once. If it fails again, tell the user."}
