import os
from datetime import datetime, timezone

from prefab_ui.app import PrefabApp
from prefab_ui.components import (Accordion, AccordionItem, Alert, AlertDescription, AlertTitle,
                                  Badge, Card, CardContent, Column, DataTable, DataTableColumn,
                                  Grid, Heading, Link, Metric, Muted, Progress, Row, Tab, Tabs,
                                  Text)
from prefab_ui.components.charts import ChartSeries, LineChart

from .common import DATA, fail, load_cache, load_watchlist

COLOURS = """
body { background: #f3f6fd !important; }
.banner { background: linear-gradient(100deg, #4338ca, #0891b2); border-radius: 16px; padding: 22px 26px; }
.banner * { color: #ffffff !important; }
.tile { border: none !important; border-top: 5px solid var(--edge) !important; background: var(--fill) !important; }
.blue { --edge: #2563eb; --fill: #e8f0ff; }
.green { --edge: #16a34a; --fill: #e6f7ec; }
.purple { --edge: #7c3aed; --fill: #f1eaff; }
.orange { --edge: #ea580c; --fill: #fff0e5; }
.section { color: #3730a3 !important; }
table { background: #ffffff; }
thead tr { background: #e0e7ff; }
"""


def summarise(ticker, entry, data):
    """All figures are calculated here in Python, never by the model."""
    points = [p for p in data.get("recent_prices") or []
              if isinstance(p, dict) and isinstance(p.get("close"), (int, float)) and p.get("date")]
    price = data.get("price", {}).get("close")
    target = entry.get("target_price")
    change = data.get("price", {}).get("change_percent")
    try:
        researched = datetime.fromisoformat(data["retrieved_at"])
        age = (datetime.now(timezone.utc) - researched).days
    except (KeyError, TypeError, ValueError):
        age = None
    gap = round((target - price) / price * 100, 1) if price and target else None
    if not price:
        status = "Not researched"
    elif not target:
        status = "No target"
    else:
        status = "At or above target" if price >= target else "Below target"
    return {"ticker": ticker, "company": data.get("company", ticker), "price": price,
            "change": change if isinstance(change, (int, float)) else None, "target": target,
            "gap": gap, "status": status, "age": age, "points": points,
            "date": data.get("price", {}).get("date", "-"), "news_status": data.get("news_status")}


def show_news(data):
    when = data.get("news_retrieved_at") or "unknown time"
    status = data.get("news_status")
    if status == "saved":
        with Alert(variant="warning"):
            AlertTitle("Saved news")
            AlertDescription(f"SAVED news from {when}. The latest request failed, "
                             "so it may be outdated.")
    elif status == "unavailable":
        Text("News is unavailable.")
    else:
        Text(f"News retrieved {when}")
    for article in data.get("news", []):
        if article["url"].startswith(("https://", "http://")):
            Link(f"{article['published_at'][:10]}  {article['title']}",
                 href=article["url"], target="_blank")


def show_stock(row, entry, data):
    with Column(gap=4):
        with Row(gap=2):
            Badge(row["status"], variant="success" if row["status"] == "At or above target"
                  else "info")
            if row["age"] is not None and row["age"] >= 1:
                Badge(f"Researched {row['age']} day(s) ago", variant="warning")
            if row["news_status"] == "saved":
                Badge("Saved news", variant="warning")
        with Grid(min_column_width="170px", gap=4):
            with Card(css_class="tile blue"):
                with CardContent():
                    change = row["change"]
                    Metric(label="Last close (INR)", value=str(row["price"] or "not available"),
                           delta=None if change is None else f"{change:+.2f}%",
                           description=f"Price date {row['date']}")
            with Card(css_class="tile purple"):
                with CardContent():
                    Metric(label="Target (INR)", value=str(row["target"] or "not set"),
                           description="-" if row["gap"] is None else f"{row['gap']:+.1f}% from last close")
        if row["price"] and row["target"]:
            percent = round(row["price"] / row["target"] * 100, 1)
            Text(f"Last close is {percent}% of the target")
            Progress(value=min(percent, 100), max=100,
                     variant="success" if percent >= 100 else "info")
        if row["points"] and row["points"][0]["close"]:
            first = row["points"][0]["close"]

            def since(value):
                return round((value - first) / first * 100, 2)

            chart = [{"date": p["date"][5:], "close": since(p["close"]),
                      **({"target": since(row["target"])} if row["target"] else {})}
                     for p in row["points"]]
            series = [ChartSeries(data_key="close", label="Close", color="#2563eb")]
            if row["target"]:
                series.append(ChartSeries(data_key="target", label="Target", color="#ea580c"))
            Heading("Movement against target", level=3, css_class="section")
            Muted(f"Percent change since {row['points'][0]['date']} (close {first})")
            LineChart(data=chart, x_axis="date", series=series, height=260,
                      show_dots=True, show_tooltip=True, show_legend=True)
        else:
            Muted("No price history. Research this stock again.")
        Heading("Research note", level=3, css_class="section")
        Text(str(entry.get("note") or "-"))
        with Accordion(multiple=True, default_open_items=0):
            with AccordionItem("News and sources"):
                with Column(gap=2):
                    show_news(data)
            with AccordionItem("Details"):
                with Column(gap=2):
                    Text(f"Researched: {data.get('retrieved_at', '-')}")
                    Text(f"Added: {entry.get('added_at', '-')}")
                    Text(f"Updated: {entry.get('updated_at', '-')}")


def build_dashboard():
    """Returns (app, count). The HTML copy is what the browser tab shows."""
    items, cache = load_watchlist(), load_cache()
    rows = [summarise(ticker, entry, cache.get(ticker, {})) for ticker, entry in items.items()]
    gaps = [r for r in rows if r["gap"] is not None and r["gap"] > 0]
    nearest = min(gaps, key=lambda r: r["gap"]) if gaps else None
    with PrefabApp(css=[COLOURS], mode="light") as app:
        with Column(gap=6, css_class="p-4"):
            with Column(gap=1, css_class="banner"):
                Heading("Stock Watchlist")
                Text(f"Snapshot built {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. "
                     "Read-only view. Not investment advice.")
            if not items:
                Text("The watchlist is empty.")
            else:
                with Grid(min_column_width="160px", gap=4):
                    for colour, label, value, note in (
                            ("blue", "Stocks", len(rows), "in the watchlist"),
                            ("green", "At or above target", sum(r["status"] == "At or above target" for r in rows),
                             "based on last close"),
                            ("purple", "Nearest target", nearest["ticker"] if nearest else "-",
                             f"{nearest['gap']:+.1f}% away" if nearest else "none pending"),
                            ("orange", "With saved news", sum(r["news_status"] == "saved" for r in rows),
                             "may be outdated")):
                        with Card(css_class=f"tile {colour}"):
                            with CardContent():
                                Metric(label=label, value=str(value), description=note)
                Heading("Compare", level=2, css_class="section")
                DataTable(
                    columns=[DataTableColumn(key=key, header=title, sortable=True)
                             for key, title in (("company", "Company"), ("ticker", "Ticker"),
                                                ("price", "Last close"), ("change", "Day %"),
                                                ("target", "Target"), ("gap", "To target %"),
                                                ("status", "Status"))],
                    rows=[{k: r[k] for k in ("company", "ticker", "price", "change",
                                             "target", "gap", "status")} for r in rows],
                    search=True, paginated=len(rows) > 10, page_size=10)
                Heading("Stock details", level=2, css_class="section")
                with Tabs(value=rows[0]["ticker"]):
                    for row in rows:
                        with Tab(row["ticker"].removesuffix(".NS"), value=row["ticker"]):
                            show_stock(row, items[row["ticker"]], cache.get(row["ticker"], {}))
    return app, len(items)


def save_dashboard():
    try:
        load_watchlist()
    except ValueError:
        return None, fail("FILE_CORRUPT", "watchlist.json is not valid watchlist data.",
                          "Ask the user to fix or rename the file themselves. You cannot repair or reset it, so do not offer to.")
    app, count = build_dashboard()
    DATA.mkdir(exist_ok=True)
    path = DATA / "dashboard.html"
    os.environ["PREFAB_BUNDLED_RENDERER"] = "1"  # page works without the CDN
    path.write_text(app.html(), encoding="utf-8")
    return app, {"success": True, "companies": count, "file": str(path),
                 "url": "http://127.0.0.1:8000/dashboard"}
