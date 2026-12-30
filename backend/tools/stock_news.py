from datetime import datetime, timedelta, timezone

import requests

import config
from . import store

URL = "https://gnews.io/api/v4/search"


def get_stock_news(company: str, days: int = 30):
    if not config.GNEWS_API_KEY or config.GNEWS_API_KEY.startswith("paste_"):
        return {"error": "GNEWS_API_KEY is missing. Add it to the .env file."}
    company = company.replace('"', "").strip()
    if not company:
        return {"error": "Company name is empty."}
    if not 1 <= int(days) <= 30:
        return {"error": "days must be between 1 and 30."}

    since = datetime.now(timezone.utc) - timedelta(days=int(days))
    params = {
        "q": f'"{company}"',
        "lang": "en",
        "max": 10,
        "sortby": "relevance",
        "from": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "apikey": config.GNEWS_API_KEY,
    }
    try:
        response = requests.get(URL, params=params, timeout=15)
    except requests.RequestException as exc:
        # The exception text can contain the URL with the API key, so only name it.
        return {"error": f"Could not reach GNews ({type(exc).__name__}). Check your connection."}
    if response.status_code != 200:
        return {"error": f"GNews returned HTTP {response.status_code}. Check the API key and daily limit."}

    try:
        articles = [{
            "title": a["title"],
            "published_at": a["publishedAt"],
            "source": a["source"]["name"],
            "url": a["url"],
            "summary": (a.get("description") or "")[:200],
        } for a in response.json().get("articles", [])]
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"error": "GNews sent an unreadable reply. Try again later."}

    if not articles:
        return {"error": f"No news found for '{company}'. Try a shorter company name."}

    return {
        "news_id": store.save("news", articles),
        "company": company,
        "note": "Up to 10 articles only; this may not be all the news.",
        "articles": articles,
    }
