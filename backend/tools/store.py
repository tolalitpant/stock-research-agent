"""Saves tool results in SQLite, so their IDs still work after a restart."""
import json
import sqlite3
import uuid
from contextlib import closing

import config


def _connect():
    db = sqlite3.connect(config.DB_PATH)
    db.execute("""CREATE TABLE IF NOT EXISTS research_results (
        result_id TEXT PRIMARY KEY, data TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return db


def save(prefix, data):
    result_id = f"{prefix}_{uuid.uuid4().hex[:8]}"
    with closing(_connect()) as db, db:
        db.execute("INSERT INTO research_results (result_id, data) VALUES (?,?)",
                   (result_id, json.dumps(data)))
    return result_id


def load(result_id):
    with closing(_connect()) as db:
        row = db.execute("SELECT data FROM research_results WHERE result_id=?",
                         (result_id,)).fetchone()
    return json.loads(row[0]) if row else None
