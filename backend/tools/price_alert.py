import sqlite3
import uuid
from contextlib import closing

import config


def connect():
    db = sqlite3.connect(config.DB_PATH)
    db.execute("""CREATE TABLE IF NOT EXISTS alerts (
        alert_id TEXT PRIMARY KEY, ticker TEXT, condition TEXT,
        target_price REAL, status TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS alert_state (
        alert_id TEXT PRIMARY KEY, interval_seconds INTEGER DEFAULT 60, next_check REAL,
        last_price REAL, last_price_time TEXT, checked_at TEXT, note TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS alert_history (
        alert_id TEXT, price REAL, price_time TEXT, triggered_at TEXT)""")
    return db


def create_price_alert(ticker: str, condition: str, target_price: float, interval_seconds: int = 60):
    ticker, condition = ticker.strip().upper(), condition.strip().upper()
    if not ticker:
        return {"error": "Ticker is empty."}
    if condition not in ("ABOVE", "BELOW"):
        return {"error": "condition must be ABOVE or BELOW."}
    try:
        target = float(target_price)
    except (TypeError, ValueError):
        return {"error": "target_price must be a number."}
    if not 0 < target < float("inf"):
        return {"error": "target_price must be greater than 0."}

    interval = int(interval_seconds)
    if not 30 <= interval <= 3600:
        return {"error": "interval_seconds must be between 30 and 3600."}

    alert = {
        "alert_id": f"ALERT_{uuid.uuid4().hex[:6]}",
        "ticker": ticker,
        "condition": condition,
        "target_price": target,
        "status": "ACTIVE",
    }
    try:
        with closing(connect()) as db, db:
            db.execute("INSERT INTO alerts VALUES (?,?,?,?,?)", tuple(alert.values()))
            db.execute("INSERT INTO alert_state (alert_id, interval_seconds) VALUES (?,?)",
                       (alert["alert_id"], interval))
    except sqlite3.Error as exc:
        return {"error": f"Could not save the alert: {exc}"}
    return {**alert, "interval_seconds": interval}
