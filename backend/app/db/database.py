"""Database connection management for FinAlly."""

import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from app.db.schema import create_all_tables
from app.db.seed import seed_default_data

# DB_PATH can be overridden by environment variable (useful for testing)
DB_PATH = os.environ.get("DB_PATH", "db/finally.db")


def init_db() -> None:
    """Initialize the database: create tables, seed data, enable WAL mode.

    Creates the parent directory if needed. Safe to call multiple times.
    """
    db_path = Path(DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    try:
        # Enable WAL mode for better concurrent read performance
        conn.execute("PRAGMA journal_mode=WAL")
        create_all_tables(conn)
        seed_default_data(conn)
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency that yields a database connection.

    Yields a connection with row_factory set to sqlite3.Row so rows can be
    accessed like dicts. Commits on success, rolls back and re-raises on error.

    check_same_thread=False is safe here because each request gets its own
    connection and we never share a connection across threads.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
