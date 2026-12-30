import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))  # reuse the existing stock tools

DATA = ROOT / "research_data"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fail(code, message, next_action):
    return {"success": False, "error": code, "message": message, "next_action": next_action}


def read_json(name):
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_json(name, data):
    DATA.mkdir(exist_ok=True)
    temp = DATA / (name + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, DATA / name)  # never leaves a half-written file


def _number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def load_watchlist():
    """Raises ValueError if the file is not JSON or has the wrong shape."""
    data = read_json("watchlist.json")
    if not isinstance(data, dict) or not all(
            isinstance(entry, dict)
            and (entry.get("target_price") is None or _number(entry["target_price"]))
            for entry in data.values()):
        raise ValueError("watchlist.json has an unexpected structure")
    return data


def _usable(entry):
    try:
        return (_number(entry["price"]["close"]) and isinstance(entry["retrieved_at"], str)
                and isinstance(entry.get("recent_prices", []), list)
                and all(isinstance(p["date"], str) and _number(p["close"])
                        for p in entry.get("recent_prices", []))
                and all(isinstance(a["url"], str) and isinstance(a["title"], str)
                        and isinstance(a["published_at"], str) for a in entry["news"]))
    except (KeyError, TypeError):
        return False


def load_cache():
    """The cache can be rebuilt, so a damaged one is set aside and bad entries are ignored."""
    try:
        data = read_json("cache.json")
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except ValueError:
        os.replace(DATA / "cache.json", DATA / "cache.corrupt.json")
        return {}
    return {ticker: entry for ticker, entry in data.items() if _usable(entry)}
