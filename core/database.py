import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path("data/stock_agent.db")


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS alerts (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol       TEXT NOT NULL,
                name         TEXT NOT NULL,
                price        REAL NOT NULL,
                prev_price   REAL,
                pct_change   REAL,
                analysis     TEXT,
                triggered_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS prices (
                symbol          TEXT PRIMARY KEY,
                price           REAL,
                prev_price      REAL,
                open_price      REAL,
                alert_count     INTEGER DEFAULT 0,
                last_checked_at DATETIME
            );
        """)


def save_alert(
    symbol: str,
    name: str,
    price: float,
    prev_price: float | None,
    pct_change: float | None,
    analysis: str | None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO alerts (symbol, name, price, prev_price, pct_change, analysis)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (symbol, name, price, prev_price, pct_change, analysis),
        )


def upsert_price(
    symbol: str,
    price: float,
    prev_price: float | None,
    open_price: float | None,
    alert_count: int,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO prices (symbol, price, prev_price, open_price, alert_count, last_checked_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(symbol) DO UPDATE SET
                   price=excluded.price,
                   prev_price=excluded.prev_price,
                   open_price=COALESCE(prices.open_price, excluded.open_price),
                   alert_count=excluded.alert_count,
                   last_checked_at=excluded.last_checked_at""",
            (symbol, price, prev_price, open_price, alert_count, now),
        )


def get_recent_alerts(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY triggered_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_prices() -> dict[str, dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM prices").fetchall()
    return {r["symbol"]: dict(r) for r in rows}


def reset_daily_stats() -> None:
    with get_connection() as conn:
        conn.execute("UPDATE prices SET open_price = NULL, alert_count = 0")


def init_tracked_stocks(seed: list[str]) -> None:
    with get_connection() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS tracked_stocks (symbol TEXT PRIMARY KEY)"
        )
        count = conn.execute("SELECT COUNT(*) FROM tracked_stocks").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT OR IGNORE INTO tracked_stocks (symbol) VALUES (?)",
                [(s,) for s in seed],
            )


def get_tracked_stocks() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT symbol FROM tracked_stocks ORDER BY symbol"
        ).fetchall()
    return [r["symbol"] for r in rows]


def add_tracked_stock(symbol: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO tracked_stocks (symbol) VALUES (?)", (symbol,)
        )


def remove_tracked_stock(symbol: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM tracked_stocks WHERE symbol = ?", (symbol,)
        )
        return cur.rowcount > 0
