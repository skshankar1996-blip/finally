"""Seed default data for FinAlly database."""

import sqlite3
import uuid

DEFAULT_TICKERS = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "JPM", "V", "NFLX"]


def seed_default_data(conn: sqlite3.Connection) -> None:
    """Insert default data if tables are empty. Idempotent via INSERT OR IGNORE."""
    # Seed default user profile
    conn.execute(
        "INSERT OR IGNORE INTO user_profile (id, cash_balance) VALUES (?, ?)",
        ("default", 10000.0),
    )

    # Seed default watchlist tickers
    for ticker in DEFAULT_TICKERS:
        conn.execute(
            "INSERT OR IGNORE INTO watchlist (id, user_id, ticker) VALUES (?, ?, ?)",
            (str(uuid.uuid4()), "default", ticker),
        )

    conn.commit()
