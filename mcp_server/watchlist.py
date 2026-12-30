import math
import re
import threading

from .common import fail, load_cache, load_watchlist, now, write_json
from .permissions import read_only

TICKER = re.compile(r"[A-Z0-9&-]{1,20}\.NS")
lock = threading.Lock()


def manage_watchlist(operation: str, ticker: str = "", target_price: float | None = None,
                     target_percent: float | None = None, note: str | None = None):
    """Create, read, update or delete watchlist entries.
    operation: create, read, update or delete. ticker: e.g. INFY.NS (blank reads all).
    target_percent sets the target relative to the last researched price, e.g. 5."""
    operation, ticker = operation.strip().lower(), ticker.strip().upper()
    if operation not in ("create", "read", "update", "delete"):
        return fail("BAD_OPERATION", "Unknown operation.", "Use create, read, update or delete.")
    if operation != "read" and read_only():
        return fail("PERMISSION_DENIED", "This server is read-only.",
                    "Do not retry. Tell the user that changes are not allowed.")
    if (ticker or operation != "read") and not TICKER.fullmatch(ticker):
        return fail("BAD_TICKER", "Ticker must be an NSE symbol like INFY.NS.",
                    "Call research_company to get the ticker.")
    with lock:
        try:
            items = load_watchlist()
        except ValueError:
            return fail("FILE_CORRUPT", "watchlist.json is not valid watchlist data.",
                        "Ask the user to fix or rename the file themselves. You cannot repair or reset it, so do not offer to.")
        if operation == "read" and not ticker:
            return {"success": True, "watchlist": items}
        if operation == "create" and ticker in items:
            return fail("ALREADY_EXISTS", f"{ticker} is already saved.", "Use operation=update.")
        if operation != "create" and ticker not in items:
            return fail("NOT_FOUND", f"{ticker} is not in the watchlist.", "Use operation=create.")
        if operation == "read":
            return {"success": True, "entry": items[ticker]}
        if operation == "delete":
            del items[ticker]
            write_json("watchlist.json", items)
            return {"success": True, "deleted": ticker}

        if operation == "update" and target_price is None and target_percent is None and note is None:
            return fail("NOTHING_TO_UPDATE", "No new target or note was given.",
                        "Ask the user what to change. Do not say it was updated.")
        if target_percent is not None:
            if not (math.isfinite(target_percent) and -50 <= target_percent <= 100):
                return fail("BAD_PERCENT", "target_percent must be between -50 and 100.",
                            "Ask the user for a percentage in that range.")
            saved = load_cache().get(ticker)
            if not saved:
                return fail("NO_PRICE", "No researched price for this stock.",
                            "Call research_company first.")
            target_price = round(saved["price"]["close"] * (1 + target_percent / 100), 2)
        if target_price is not None and not (math.isfinite(target_price) and target_price > 0):
            return fail("BAD_TARGET", "Target must be above 0.", "Ask the user for a valid target.")
        entry = items.get(ticker, {"ticker": ticker, "added_at": now(), "note": ""})
        if target_price is not None:
            entry["target_price"] = target_price
        if note is not None:
            entry["note"] = note[:500]
        entry["updated_at"] = now()
        items[ticker] = entry
        write_json("watchlist.json", items)
        return {"success": True, "entry": entry}
