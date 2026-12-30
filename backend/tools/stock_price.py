from datetime import date, timedelta

import yfinance as yf

from . import store


def fetch_history(ticker, start, end):
    """Daily bars from start to end (end is exclusive)."""
    return yf.Ticker(ticker).history(start=start, end=end, auto_adjust=False)


def get_stock_price(ticker: str, start_date: str, end_date: str):
    try:
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    except ValueError:
        return {"error": "Dates must be YYYY-MM-DD."}
    if start > end:
        return {"error": "start_date must be on or before end_date."}

    ticker = ticker.strip().upper()
    try:
        # Start earlier so the first day in range has a previous close.
        frame = fetch_history(ticker, start - timedelta(days=10), end + timedelta(days=1))
    except Exception as exc:
        print(f"Price service error: {exc}", flush=True)
        return {"error": "Unable to retrieve stock prices. Try again shortly."}

    prices, previous = [], None
    for day, row in frame.iterrows():
        close = float(row["Close"])
        if close != close:  # NaN: no price for this day
            continue
        if day.date() >= start and previous:
            prices.append({
                "date": day.date().isoformat(),
                "close": round(close, 2),
                "change_percent": round((close - previous) / previous * 100, 2),
            })
        previous = close

    if not prices:
        return {"error": f"No prices for '{ticker}'. Check the ticker (NSE ends in .NS) and date range."}

    return {
        "price_id": store.save("price", {"ticker": ticker, "prices": prices}),
        "ticker": ticker,
        "prices": prices,
    }
