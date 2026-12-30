import os
import threading
from datetime import date, timedelta

from .common import fail, load_cache, now, write_json
from tools.find_stock import find_nse_symbol
from tools.stock_news import get_stock_news
from tools.stock_price import get_stock_price


cache_lock = threading.Lock()


def pick(query, matches):
    """One match, or an exact symbol or name. Otherwise None, so the user is asked."""
    if len(matches) == 1:
        return matches[0]
    query = query.strip().lower().removesuffix(".ns")
    exact = [m for m in matches
             if query in (m["ticker"].lower().removesuffix(".ns"), m["company"].lower())]
    return exact[0] if len(exact) == 1 else None


def research_company(company: str):
    """Latest NSE price and recent news for one company. Saves a snapshot for the watchlist."""
    simulate = os.getenv("SIMULATE_FAILURE", "").lower()  # "price" or "news", for the demo
    found = find_nse_symbol(company)
    if "error" in found:
        return fail("COMPANY_NOT_FOUND", found["error"], "Ask the user for the NSE symbol.")
    match = pick(company, found["matches"])
    if not match:
        options = ", ".join(f"{m['company']} ({m['ticker']})" for m in found["matches"])
        return fail("AMBIGUOUS_COMPANY", f"Several companies match: {options}.",
                    "Do not choose. Ask the user which one, then call again with its ticker.")
    ticker = match["ticker"]
    cached = load_cache().get(ticker)

    today = date.today()
    price = ({"error": "Simulated price timeout."} if simulate == "price" else
             get_stock_price(ticker, str(today - timedelta(days=10)), str(today)))
    if "error" in price:
        if not cached:
            return fail("PRICE_UNAVAILABLE", price["error"],
                        "Retry once. If it fails again, tell the user. No saved data exists.")
        return {"success": True, "stale": True, **cached, "news_status": "saved",
                "warning": price["error"],
                "next_action": f"Use this saved data and say it is from {cached['retrieved_at']}."}

    news = ({"error": "Simulated news timeout."} if simulate == "news" else
            get_stock_news(match["company"], 14))
    snapshot = {
        "ticker": ticker, "company": match["company"], "retrieved_at": now(),
        "price": price["prices"][-1], "recent_prices": price["prices"],
        "news_status": "fresh", "news_retrieved_at": now(),
        "news": [{k: a[k] for k in ("title", "published_at", "url")}
                 for a in news.get("articles", [])[:5]],
    }
    result = {"success": True, **snapshot}
    if "error" in news:
        old = (cached or {}).get("news", [])
        saved_at = (cached or {}).get("news_retrieved_at") or (cached or {}).get("retrieved_at")
        extra = {"news": old, "news_status": "saved" if old else "unavailable",
                 "news_retrieved_at": saved_at if old else None}
        snapshot.update(extra)
        result.update(extra)
        result["warning"] = news["error"]
        result["next_action"] = (f"Do not retry. Use the saved news from {saved_at} and say it may be outdated."
                                 if old else "Continue with prices and say news is unavailable.")
    with cache_lock:  # read and write together, so two requests cannot overwrite each other
        cache = load_cache()
        cache[ticker] = snapshot
        write_json("cache.json", cache)
    return result