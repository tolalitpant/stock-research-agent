from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import store


def market_hours(ticker):
    """Time zone and closing time. Only Indian and US listings are supported."""
    if ticker.endswith((".NS", ".BO")):
        return ZoneInfo("Asia/Kolkata"), time(15, 30)
    return ZoneInfo("America/New_York"), time(16, 0)


def analyze_news_price_impact(price_id: str, news_id: str):
    price_data, articles = store.load(price_id), store.load(news_id)
    if not price_data or articles is None:
        return {"error": "Unknown price_id or news_id. Call get_stock_price and get_stock_news first."}

    zone, close_time = market_hours(price_data["ticker"])
    prices = price_data["prices"]
    analysis, unmatched = [], []

    for article in articles:
        published = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00")).astimezone(zone)
        day = published.date()
        if published.time() >= close_time:
            day += timedelta(days=1)

        # First trading day on or after that date (skips weekends and holidays).
        match = None
        if day.isoformat() >= prices[0]["date"]:
            match = next((p for p in prices if p["date"] >= day.isoformat()), None)
        if not match:
            unmatched.append(article["title"])
            continue

        change = match["change_percent"]
        analysis.append({
            "news_date": published.date().isoformat(),
            "trading_date": match["date"],
            "title": article["title"],
            "url": article["url"],
            "change_percent": change,
            "movement": "UP" if change > 0 else "DOWN" if change < 0 else "FLAT",
        })

    return {
        "analysis": analysis,
        "unmatched_titles": unmatched,
        "note": "Date-based association only. It does not prove the news caused the move.",
    }
