"""Tests for the database layer."""

import sqlite3

import pytest

import app.db.database as db_module
from app.db.database import get_db, init_db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Redirect DB_PATH to a temp directory for each test."""
    db_file = str(tmp_path / "test_finally.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_file)
    return db_file


def _get_tables(conn: sqlite3.Connection) -> set[str]:
    """Return the set of table names in the database."""
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    return {row[0] for row in rows}


class TestInitDb:
    def test_creates_all_six_tables(self):
        init_db()
        conn = sqlite3.connect(db_module.DB_PATH)
        try:
            tables = _get_tables(conn)
        finally:
            conn.close()

        expected = {
            "user_profile",
            "watchlist",
            "positions",
            "trades",
            "portfolio_snapshots",
            "chat_messages",
        }
        assert expected == tables

    def test_seeds_default_user(self):
        init_db()
        conn = sqlite3.connect(db_module.DB_PATH)
        try:
            row = conn.execute(
                "SELECT id, cash_balance FROM user_profile WHERE id='default'"
            ).fetchone()
        finally:
            conn.close()

        assert row is not None
        assert row[0] == "default"
        assert row[1] == 10000.0

    def test_seeds_ten_watchlist_tickers(self):
        init_db()
        conn = sqlite3.connect(db_module.DB_PATH)
        try:
            rows = conn.execute(
                "SELECT ticker FROM watchlist WHERE user_id='default' ORDER BY ticker"
            ).fetchall()
        finally:
            conn.close()

        tickers = {row[0] for row in rows}
        expected = {"AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "JPM", "V", "NFLX"}
        assert len(rows) == 10
        assert tickers == expected

    def test_idempotent_called_twice(self):
        """Calling init_db twice should not duplicate data or raise errors."""
        init_db()
        init_db()  # Second call should be safe

        conn = sqlite3.connect(db_module.DB_PATH)
        try:
            user_count = conn.execute(
                "SELECT COUNT(*) FROM user_profile WHERE id='default'"
            ).fetchone()[0]
            ticker_count = conn.execute(
                "SELECT COUNT(*) FROM watchlist WHERE user_id='default'"
            ).fetchone()[0]
        finally:
            conn.close()

        assert user_count == 1
        assert ticker_count == 10


class TestGetDb:
    def test_yields_connection_with_row_factory(self):
        init_db()
        gen = get_db()
        conn = next(gen)
        try:
            assert conn.row_factory is sqlite3.Row
        finally:
            # Exhaust the generator cleanly
            try:
                next(gen)
            except StopIteration:
                pass

    def test_rollback_on_exception(self):
        """Verify that an exception inside the with-block triggers rollback."""
        init_db()

        gen = get_db()
        conn = next(gen)

        # Insert a row then raise -- the row should not be committed
        conn.execute(
            "INSERT INTO user_profile (id, cash_balance) VALUES (?, ?)",
            ("rollback_test", 999.0),
        )

        with pytest.raises(RuntimeError):
            gen.throw(RuntimeError("simulated error"))

        # Verify the row was rolled back
        verify_conn = sqlite3.connect(db_module.DB_PATH)
        try:
            row = verify_conn.execute(
                "SELECT id FROM user_profile WHERE id='rollback_test'"
            ).fetchone()
        finally:
            verify_conn.close()

        assert row is None

    def test_commits_on_success(self):
        """Verify that changes made inside the context are committed."""
        init_db()

        gen = get_db()
        conn = next(gen)
        conn.execute(
            "INSERT INTO user_profile (id, cash_balance) VALUES (?, ?)",
            ("commit_test", 5000.0),
        )
        # Exhaust generator to trigger commit
        try:
            next(gen)
        except StopIteration:
            pass

        verify_conn = sqlite3.connect(db_module.DB_PATH)
        try:
            row = verify_conn.execute(
                "SELECT cash_balance FROM user_profile WHERE id='commit_test'"
            ).fetchone()
        finally:
            verify_conn.close()

        assert row is not None
        assert row[0] == 5000.0
