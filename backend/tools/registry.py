"""Tool names, schemas and the single entry point the agent loop will use."""
from .find_stock import find_nse_symbol
from .news_impact import analyze_news_price_impact
from .price_alert import create_price_alert
from .stock_news import get_stock_news
from .stock_price import get_stock_price

TEXT = {"type": "string"}


def schema(name, description, properties, required):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required}}


SCHEMAS = [
    schema("find_nse_symbol",
           "Find the NSE ticker and company name from a name or symbol.",
           {"company": {**TEXT, "description": "e.g. Infosys or TCS"}},
           ["company"]),
    schema("get_stock_price",
           "Daily closing prices and % change from the previous close. Returns a price_id.",
           {"ticker": {**TEXT, "description": "Yahoo ticker, e.g. RELIANCE.NS or NVDA"},
            "start_date": {**TEXT, "description": "YYYY-MM-DD"},
            "end_date": {**TEXT, "description": "YYYY-MM-DD"}},
           ["ticker", "start_date", "end_date"]),
    schema("get_stock_news",
           "Up to 10 recent news articles about a company. Returns a news_id.",
           {"company": {**TEXT, "description": "Company name, e.g. Infosys"},
            "days": {"type": "integer", "description": "1 to 30, default 30"}},
           ["company"]),
    schema("analyze_news_price_impact",
           "Match each news article to the price move on its trading day.",
           {"price_id": {**TEXT, "description": "From get_stock_price"},
            "news_id": {**TEXT, "description": "From get_stock_news"}},
           ["price_id", "news_id"]),
    schema("create_price_alert",
           "Save an alert for when a stock crosses a price.",
           {"ticker": TEXT,
            "condition": {**TEXT, "enum": ["ABOVE", "BELOW"]},
            "target_price": {"type": "number"},
            "interval_seconds": {"type": "integer", "description": "Check every 30 to 3600 seconds, default 60"}},
           ["ticker", "condition", "target_price"]),
]

TOOLS = {f.__name__: f for f in
         (find_nse_symbol, get_stock_price, get_stock_news, analyze_news_price_impact, create_price_alert)}


def run_tool(name, args):
    """Runs a tool and returns every result in one standard shape."""
    if name not in TOOLS:
        result = {"error": f"Unknown tool '{name}'. Available: {', '.join(TOOLS)}"}
    else:
        try:
            result = TOOLS[name](**args)
        except (TypeError, ValueError) as exc:
            result = {"error": f"Bad arguments for {name}: {exc}"}
    if "error" in result:
        return {"success": False,
                "error": {"code": f"{name.upper()}_FAILED", "message": result["error"]}}
    return {"success": True, **result}
