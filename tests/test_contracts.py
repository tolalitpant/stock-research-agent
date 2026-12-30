"""Contract tests: no LLM and no internet."""
import asyncio

import pytest
from fastmcp import Client

from mcp_server import common, research
from mcp_server.server import mcp


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "DATA", tmp_path)
    monkeypatch.setattr("mcp_server.dashboard.DATA", tmp_path)
    monkeypatch.setenv("MCP_READ_ONLY", "false")
    monkeypatch.setenv("SIMULATE_FAILURE", "")
    monkeypatch.setattr(research, "find_nse_symbol",
                        lambda c, e="": {"matches": [{"ticker": "INFY.NS", "company": "Infosys"}]})
    monkeypatch.setattr(research, "get_stock_price",
                        lambda *a: {"prices": [{"date": "2026-12-24", "close": 100.0}]})
    monkeypatch.setattr(research, "get_stock_news", lambda *a: {"articles": []})


def call(tool, **args):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(tool, args)
    return asyncio.run(run())


def watch(**args):
    return call("manage_watchlist", ticker="INFY.NS", **args).data


def test_three_tools_exist():
    async def names():
        async with Client(mcp) as client:
            return {t.name for t in await client.list_tools()}
    assert asyncio.run(names()) == {"research_company", "manage_watchlist",
                                    "show_watchlist_dashboard"}


def test_crud_lifecycle():
    call("research_company", company="Infosys")
    assert watch(operation="create", target_percent=5)["entry"]["target_price"] == 105
    assert watch(operation="create")["error"] == "ALREADY_EXISTS"
    assert watch(operation="update", note="check results")["success"]
    assert watch(operation="read")["entry"]["note"] == "check results"
    assert watch(operation="delete")["success"]
    assert watch(operation="read")["error"] == "NOT_FOUND"


def test_read_only_cannot_write(monkeypatch):
    monkeypatch.setenv("MCP_READ_ONLY", "true")
    assert watch(operation="create")["error"] == "PERMISSION_DENIED"
    assert call("manage_watchlist", operation="read").data["watchlist"] == {}


def test_path_traversal_rejected():
    result = call("manage_watchlist", operation="create", ticker="../../.env").data
    assert result["error"] == "BAD_TICKER"


def test_news_failure_says_what_next(monkeypatch):
    monkeypatch.setenv("SIMULATE_FAILURE", "news")
    result = call("research_company", company="Infosys").data
    assert result["success"] and "say news is unavailable" in result["next_action"]


def test_price_failure_without_cache(monkeypatch):
    monkeypatch.setenv("SIMULATE_FAILURE", "price")
    result = call("research_company", company="Infosys").data
    assert result["error"] == "PRICE_UNAVAILABLE" and result["next_action"]


def test_dashboard_is_prefab(tmp_path):
    call("research_company", company="Infosys")
    watch(operation="create", target_price=110)
    result = call("show_watchlist_dashboard")
    assert "$prefab" in result.structured_content
    assert "Infosys" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")


def test_ambiguous_company_asks_user(monkeypatch):
    monkeypatch.setattr(research, "find_nse_symbol", lambda c, e="": {"matches": [
        {"ticker": "TCS.NS", "company": "Tata Consultancy Services"},
        {"ticker": "TATASTEEL.NS", "company": "Tata Steel"}]})
    assert call("research_company", company="Tata").data["error"] == "AMBIGUOUS_COMPANY"
    assert call("research_company", company="TCS").data["ticker"] == "TCS.NS"


def test_saved_news_keeps_its_date(monkeypatch):
    article = {"title": "Old", "published_at": "2026-12-20T00:00:00Z", "url": "https://x.in"}
    monkeypatch.setattr(research, "get_stock_news", lambda *a: {"articles": [article]})
    first = call("research_company", company="Infosys").data
    monkeypatch.setattr(research, "now", lambda: "2030-01-01T00:00:00+00:00")
    monkeypatch.setenv("SIMULATE_FAILURE", "news")
    second = call("research_company", company="Infosys").data
    assert second["news_status"] == "saved"
    assert second["news_retrieved_at"] == first["news_retrieved_at"]
