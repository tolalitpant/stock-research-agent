"""Corner cases: no LLM and no internet."""
import pytest

from test_contracts import call, isolated, watch  # noqa: F401  (isolated is a fixture)


def test_mcp_server_down(monkeypatch):
    import mcp_client
    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:9/mcp")
    assert {s["name"] for s in mcp_client.list_schemas()} == mcp_client.TOOLS
    result = mcp_client.call("manage_watchlist", {"operation": "read"})
    assert result["error"] == "MCP_SERVER_UNAVAILABLE" and result["next_action"]


@pytest.mark.parametrize("content", ["[]", '{"INFY.NS": 5}', '{"INFY.NS": {"target_price": "x"}}'])
def test_wrong_shape_watchlist(tmp_path, content):
    path = tmp_path / "watchlist.json"
    path.write_text(content, encoding="utf-8")
    assert watch(operation="create", target_price=10)["error"] == "FILE_CORRUPT"
    assert "FILE_CORRUPT" in call("show_watchlist_dashboard").content[0].text
    assert path.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("content", ["{bad", "[]", '{"INFY.NS": 5}'])
def test_damaged_cache_is_rebuilt(tmp_path, content):
    (tmp_path / "cache.json").write_text(content, encoding="utf-8")
    assert call("research_company", company="Infosys").data["success"]


def test_empty_update_is_refused():
    watch(operation="create", target_price=10)
    result = watch(operation="update")
    assert result["error"] == "NOTHING_TO_UPDATE" and result["next_action"]


def test_research_matches_real_symbol_lookup(monkeypatch):
    """Uses the real find_nse_symbol, so a mismatch between the two files is caught."""
    from mcp_server import research
    from tools import find_stock
    monkeypatch.setattr(research, "find_nse_symbol", find_stock.find_nse_symbol)
    monkeypatch.setattr(find_stock, "search",
                        lambda q: [{"symbol": "INFY.NS", "longname": "Infosys Limited"}])
    assert call("research_company", company="Infosys").data["ticker"] == "INFY.NS"


def test_dashboard_with_several_stocks_and_missing_data(tmp_path):
    call("research_company", company="Infosys")
    watch(operation="create", target_price=90)
    call("manage_watchlist", operation="create", ticker="TCS.NS")  # no research, no target
    assert "FILE_CORRUPT" not in call("show_watchlist_dashboard").content[0].text
    page = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    for text in ("At or above target", "Not researched", "TCS.NS"):
        assert text in page


@pytest.mark.parametrize("history", ['7', '[{"date": 5, "close": 1}]',
                                     '[{"date": "2026-12-29", "close": NaN}]'])
def test_bad_price_history_does_not_crash_dashboard(tmp_path, history):
    (tmp_path / "cache.json").write_text(
        '{"INFY.NS": {"price": {"close": 1}, "retrieved_at": "x", "news": [], '
        '"recent_prices": %s}}' % history, encoding="utf-8")
    watch(operation="create", target_price=10)
    assert "success\": true" in call("show_watchlist_dashboard").content[0].text
