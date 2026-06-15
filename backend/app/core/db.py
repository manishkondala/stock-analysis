"""SQLite persistence layer.

Lightweight, single-file. We use the stdlib sqlite3 module — no ORM —
because the schema is small and reads are infrequent. Connections are
opened per-request via `connect()` (sqlite is cheap to open).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.core.config import DATA_DIR

DB_PATH = DATA_DIR / "stocklab.db"

_init_lock = threading.Lock()
_initialized = False


SCHEMA = """
CREATE TABLE IF NOT EXISTS portfolio (
    symbol     TEXT PRIMARY KEY,
    shares     REAL NOT NULL,
    cost_basis REAL,
    added_at   TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS watchlist (
    symbol   TEXT PRIMARY KEY,
    added_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id         TEXT PRIMARY KEY,
    title      TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role       TEXT NOT NULL,           -- 'user' or 'assistant'
    content    TEXT NOT NULL,           -- JSON-encoded list of blocks
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session
    ON chat_messages(session_id, id);
"""


def _now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def init_db() -> None:
    global _initialized
    with _init_lock:
        if _initialized:
            return
        with sqlite3.connect(DB_PATH) as conn:
            conn.executescript(SCHEMA)
            conn.commit()
        _initialized = True


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# -------- Portfolio --------

def list_portfolio() -> list[dict[str, Any]]:
    with connect() as c:
        rows = c.execute(
            "SELECT symbol, shares, cost_basis, added_at, updated_at "
            "FROM portfolio ORDER BY added_at"
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_holding(
    symbol: str, shares: float, cost_basis: float | None
) -> dict[str, Any]:
    sym = symbol.upper()
    now = _now()
    with connect() as c:
        existing = c.execute(
            "SELECT shares, cost_basis FROM portfolio WHERE symbol = ?", (sym,)
        ).fetchone()
        if existing:
            new_shares = float(existing["shares"]) + float(shares)
            old_cb = existing["cost_basis"]
            if old_cb is not None and cost_basis is not None and new_shares > 0:
                # Weighted-average cost basis.
                new_cb = (
                    float(old_cb) * float(existing["shares"])
                    + float(cost_basis) * float(shares)
                ) / new_shares
            else:
                new_cb = cost_basis if cost_basis is not None else old_cb
            c.execute(
                "UPDATE portfolio SET shares = ?, cost_basis = ?, updated_at = ? "
                "WHERE symbol = ?",
                (new_shares, new_cb, now, sym),
            )
        else:
            c.execute(
                "INSERT INTO portfolio (symbol, shares, cost_basis, added_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (sym, float(shares), cost_basis, now, now),
            )
    return get_holding(sym) or {}


def update_holding(
    symbol: str, shares: float | None = None, cost_basis: float | None = None
) -> dict[str, Any] | None:
    sym = symbol.upper()
    with connect() as c:
        existing = c.execute(
            "SELECT * FROM portfolio WHERE symbol = ?", (sym,)
        ).fetchone()
        if not existing:
            return None
        new_shares = float(shares) if shares is not None else existing["shares"]
        new_cb = (
            float(cost_basis) if cost_basis is not None else existing["cost_basis"]
        )
        c.execute(
            "UPDATE portfolio SET shares = ?, cost_basis = ?, updated_at = ? "
            "WHERE symbol = ?",
            (new_shares, new_cb, _now(), sym),
        )
    return get_holding(sym)


def get_holding(symbol: str) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute(
            "SELECT * FROM portfolio WHERE symbol = ?", (symbol.upper(),)
        ).fetchone()
    return dict(row) if row else None


def delete_holding(symbol: str) -> bool:
    with connect() as c:
        cur = c.execute(
            "DELETE FROM portfolio WHERE symbol = ?", (symbol.upper(),)
        )
        return cur.rowcount > 0


def clear_portfolio() -> None:
    with connect() as c:
        c.execute("DELETE FROM portfolio")


# -------- Watchlist --------

def list_watchlist() -> list[str]:
    with connect() as c:
        rows = c.execute(
            "SELECT symbol FROM watchlist ORDER BY added_at"
        ).fetchall()
    return [r["symbol"] for r in rows]


def add_watch(symbol: str) -> None:
    sym = symbol.upper()
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO watchlist (symbol, added_at) VALUES (?, ?)",
            (sym, _now()),
        )


def remove_watch(symbol: str) -> None:
    with connect() as c:
        c.execute("DELETE FROM watchlist WHERE symbol = ?", (symbol.upper(),))


# -------- Chat --------

def create_session(title: str | None = None) -> str:
    sid = f"sess_{uuid.uuid4().hex[:12]}"
    now = _now()
    with connect() as c:
        c.execute(
            "INSERT INTO chat_sessions (id, title, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (sid, title, now, now),
        )
    return sid


def session_exists(sid: str) -> bool:
    with connect() as c:
        return (
            c.execute(
                "SELECT 1 FROM chat_sessions WHERE id = ?", (sid,)
            ).fetchone()
            is not None
        )


def append_message(session_id: str, role: str, content: list[dict] | str) -> None:
    payload = (
        json.dumps(content)
        if not isinstance(content, str)
        else json.dumps([{"type": "text", "text": content}])
    )
    now = _now()
    with connect() as c:
        c.execute(
            "INSERT INTO chat_messages (session_id, role, content, created_at) "
            "VALUES (?, ?, ?, ?)",
            (session_id, role, payload, now),
        )
        c.execute(
            "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
            (now, session_id),
        )


def list_messages(session_id: str, limit: int = 100) -> list[dict[str, Any]]:
    with connect() as c:
        rows = c.execute(
            "SELECT id, role, content, created_at FROM chat_messages "
            "WHERE session_id = ? ORDER BY id ASC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "role": r["role"],
                "content": json.loads(r["content"]),
                "createdAt": r["created_at"],
            }
        )
    return out


def list_sessions() -> list[dict[str, Any]]:
    with connect() as c:
        rows = c.execute(
            "SELECT id, title, created_at, updated_at FROM chat_sessions "
            "ORDER BY updated_at DESC LIMIT 50"
        ).fetchall()
    return [dict(r) for r in rows]
