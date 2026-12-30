"""More safety contract tests: no LLM and no internet."""
from test_contracts import call, isolated, watch  # noqa: F401  (isolated is a fixture)


def test_corrupt_file_is_not_overwritten(tmp_path):
    path = tmp_path / "watchlist.json"
    path.write_text("{broken", encoding="utf-8")
    result = watch(operation="create", target_price=10)
    assert result["error"] == "FILE_CORRUPT" and result["next_action"]
    assert path.read_text(encoding="utf-8") == "{broken"


def test_invalid_percentage_rejected():
    call("research_company", company="Infosys")
    for percent in (-200, 500):
        result = watch(operation="create", target_percent=percent)
        assert result["error"] == "BAD_PERCENT" and result["next_action"]


def test_empty_watchlist_dashboard(tmp_path):
    call("show_watchlist_dashboard")
    assert "watchlist is empty" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")
