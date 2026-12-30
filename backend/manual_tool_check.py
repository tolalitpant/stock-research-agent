"""Live check of each tool. Run from the backend folder: python test_tools.py"""
import json
from datetime import date, timedelta

from tools.registry import run_tool


def show(name, args):
    result = run_tool(name, args)
    print(f"\n=== {name} {args}\n{json.dumps(result, indent=2)[:900]}")
    return result


today = date.today()
price = show("get_stock_price", {"ticker": "RELIANCE.NS",
             "start_date": str(today - timedelta(days=30)), "end_date": str(today)})
news = show("get_stock_news", {"company": "Reliance Industries", "days": 30})
show("analyze_news_price_impact",
     {"price_id": price.get("price_id", ""), "news_id": news.get("news_id", "")})
show("create_price_alert", {"ticker": "TCS.NS", "condition": "ABOVE", "target_price": 3500})
show("get_stock_price", {"ticker": "WRONG123", "start_date": "2026-12-01", "end_date": "2026-12-10"})
