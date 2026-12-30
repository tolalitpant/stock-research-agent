"""Run from the project folder: python -m mcp_server.server"""
import json

from fastmcp import FastMCP
from fastmcp.tools import ToolResult

from . import common  # noqa: F401  (adds backend to the path)
import config  # noqa: F401  (loads .env)
from .dashboard import save_dashboard
from .research import research_company
from .watchlist import manage_watchlist

mcp = FastMCP("Stock Watchlist")
mcp.tool(research_company)
mcp.tool(manage_watchlist)


@mcp.tool(app=True)
def show_watchlist_dashboard() -> ToolResult:
    """Build the Prefab dashboard of the watchlist. Call after saving changes."""
    app, info = save_dashboard()
    return ToolResult(content=json.dumps(info), structured_content=app or info)


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8001)
