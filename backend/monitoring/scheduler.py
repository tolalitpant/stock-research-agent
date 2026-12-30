import os
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone

import yfinance as yf

from tools.news_impact import market_hours
from tools.price_alert import connect

TICK = 10                          # how often to look for due alerts (seconds)
MAX_AGE = timedelta(minutes=20)    # older prices never trigger an alert
RETRIES = 3


def market_open(ticker):
    """Weekday and trading hours. Holidays are caught by the freshness check."""
    zone, close_time = market_hours(ticker)
    now = datetime.now(zone)
    open_time = (9, 15) if ticker.endswith((".NS", ".BO")) else (9, 30)
    return now.weekday() < 5 and open_time <= (now.hour, now.minute) and now.time() <= close_time


def latest_price(ticker):
    error = None
    for attempt in range(RETRIES):
        try:
            bars = yf.Ticker(ticker).history(period="5d", interval="1m")["Close"].dropna()
            if len(bars):
                return float(bars.iloc[-1]), bars.index[-1].to_pydatetime()
            error = "No market data"
        except Exception as exc:
            error = type(exc).__name__
        time.sleep(attempt + 1)
    raise RuntimeError(error)


def check_alerts():
    demo = os.getenv("IGNORE_MARKET_HOURS", "").lower() == "true"
    with closing(connect()) as db:
        active = db.execute("""SELECT a.alert_id, a.ticker, a.condition, a.target_price,
            s.interval_seconds, s.next_check, s.last_price
            FROM alerts a LEFT JOIN alert_state s USING (alert_id)
            WHERE a.status='ACTIVE'""").fetchall()
        for alert_id, ticker, condition, target, interval, next_check, previous in active:
            if time.time() < (next_check or 0):
                continue
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            price = price_time = None
            hit = False
            if not demo and not market_open(ticker):
                note = "Market closed"
            else:
                try:
                    price, stamp = latest_price(ticker)
                    price, price_time = round(price, 2), stamp.isoformat(timespec="seconds")
                    if not demo and datetime.now(timezone.utc) - stamp > MAX_AGE:
                        note = "Stale price (holiday or data delay)"
                    else:
                        above = condition == "ABOVE"
                        beyond = price >= target if above else price <= target
                        # Fire only on a move from the other side of the target.
                        hit = beyond and previous is not None and (
                            previous < target if above else previous > target)
                        note = (f"Already {condition.lower()} target; waiting for a new crossing"
                                if beyond and not hit else "Waiting for crossing")
                except RuntimeError as exc:
                    note = f"Price check failed, will retry: {exc}"
            with db:
                db.execute("INSERT OR IGNORE INTO alert_state (alert_id) VALUES (?)", (alert_id,))
                db.execute("""UPDATE alert_state SET next_check=?, checked_at=?, note=?,
                    last_price=COALESCE(?, last_price), last_price_time=COALESCE(?, last_price_time)
                    WHERE alert_id=?""",
                    (time.time() + (interval or 60), now, note, price, price_time, alert_id))
                if hit:
                    db.execute("UPDATE alerts SET status='TRIGGERED' WHERE alert_id=?", (alert_id,))
                    db.execute("INSERT INTO alert_history VALUES (?,?,?,?)",
                               (alert_id, price, price_time, now))


def test_trigger(alert_id):
    """Demo only: fires an active alert without a market price."""
    with closing(connect()) as db, db:
        row = db.execute("SELECT target_price FROM alerts WHERE alert_id=? AND status='ACTIVE'",
                         (alert_id,)).fetchone()
        if not row:
            return False
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        db.execute("UPDATE alerts SET status='TRIGGERED' WHERE alert_id=?", (alert_id,))
        db.execute("INSERT INTO alert_history VALUES (?,?,?,?)", (alert_id, row[0], "TEST", now))
    return True


def list_alerts():
    with closing(connect()) as db:
        rows = db.execute("""SELECT a.alert_id, a.ticker, a.condition, a.target_price, a.status,
            h.price, h.price_time, h.triggered_at, s.interval_seconds, s.last_price,
            s.last_price_time, s.checked_at, s.note
            FROM alerts a LEFT JOIN alert_state s USING (alert_id)
            LEFT JOIN alert_history h USING (alert_id)""").fetchall()
    keys = ("alert_id", "ticker", "condition", "target_price", "status", "price", "price_time",
            "triggered_at", "interval_seconds", "last_price", "last_price_time", "checked_at", "note")
    return [dict(zip(keys, row)) for row in rows]


def start(stop: threading.Event):
    def loop():
        while not stop.is_set():
            try:
                check_alerts()
            except Exception as exc:
                print(f"Monitoring error: {exc}", flush=True)
            stop.wait(TICK)

    threading.Thread(target=loop, daemon=True).start()
