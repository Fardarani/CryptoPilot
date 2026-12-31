"""Small, persistent paper-trading ledger.

This module deliberately does not generate signals. It only accepts signals
already produced by the strategy engine and records simulated fills.
"""

import json
import sqlite3
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "data" / "paper_trading.sqlite3"


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE IF NOT EXISTS paper_trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            entry_time INTEGER,
            entry_price REAL,
            stop_loss REAL,
            take_profit_1 REAL,
            take_profit_2 REAL,
            quantity REAL,
            status TEXT NOT NULL,
            signal_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.commit()
    return connection


def record_signal(signal: dict) -> dict:
    if not isinstance(signal, dict) or signal.get("action") not in {"BUY", "SELL"}:
        raise ValueError("Only strategy BUY or SELL signals can be paper-traded.")
    symbol = str(signal.get("symbol") or "").strip()
    if not symbol:
        raise ValueError("Paper-trading signal requires a symbol.")
    with _connect() as db:
        cursor = db.execute(
            """INSERT INTO paper_trades
            (symbol, action, entry_time, entry_price, stop_loss,
             take_profit_1, take_profit_2, quantity, status, signal_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)""",
            (symbol, signal["action"], signal.get("entry_time"), signal.get("entry_price"),
             signal.get("stop_loss"), signal.get("take_profit_1"),
             signal.get("take_profit_2"), signal.get("quantity"),
             json.dumps(signal, ensure_ascii=False)),
        )
        db.commit()
        return {"id": cursor.lastrowid, "status": "PENDING", "signal": signal}


def list_trades(limit: int = 100) -> list[dict]:
    with _connect() as db:
        rows = db.execute(
            "SELECT * FROM paper_trades ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
