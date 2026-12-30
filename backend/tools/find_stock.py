import re

import yfinance as yf

from . import stock_price


def search(query):
    return yf.Search(query, max_results=15).quotes


def clean_name(name):
    return re.sub(r"[\s,]+(limited|ltd\.?)$", "", name.strip(), flags=re.I)


def find_nse_symbol(company: str):
    company = company.strip()
    if not company:
        return {"error": "Company name is empty."}
    try:
        matches = [{"ticker": q["symbol"],
                    "company": clean_name(q.get("longname") or q.get("shortname") or q["symbol"])}
                   for q in search(company) if str(q.get("symbol", "")).endswith(".NS")]
    except Exception as exc:
        print(f"Symbol search error: {exc}", flush=True)
        matches = []
    if not matches:  # the user may have typed the NSE symbol itself
        symbol = company.upper().removesuffix(".NS") + ".NS"
        if is_listed(symbol):
            matches = [{"ticker": symbol, "company": company}]
    if not matches:
        return {"error": f"No NSE stock found for '{company}'. Try the NSE symbol, e.g. INFY."}
    return {"matches": matches[:5]}


def is_listed(ticker):
    try:
        return not stock_price.fetch_history(ticker, None, None).empty
    except Exception:
        return False
