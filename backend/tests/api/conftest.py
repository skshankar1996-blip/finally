"""Shared fixtures for API tests."""

import sqlite3
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.db.database as db_module
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.portfolio import router as portfolio_router
from app.api.watchlist import router as watchlist_router
from app.db import init_db
from app.market import PriceCache


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Provide a temp database path and initialize it."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_path)
    init_db()
    return db_path


@pytest.fixture
def mock_cache():
    """Provide a PriceCache populated with test prices."""
    cache = PriceCache()
    cache.update("AAPL", 195.50)
    cache.update("GOOGL", 175.20)
    cache.update("MSFT", 380.00)
    cache.update("TSLA", 250.00)
    return cache


@pytest.fixture
def mock_source():
    """Provide a mock MarketDataSource."""
    source = MagicMock()
    source.add_ticker = AsyncMock()
    source.remove_ticker = AsyncMock()
    return source


@pytest.fixture
def test_app(tmp_db, mock_cache, mock_source):
    """Build a minimal FastAPI test app with all routes and mocked state."""
    application = FastAPI()
    application.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    application.include_router(health_router, prefix="/api")
    application.include_router(watchlist_router, prefix="/api")
    application.include_router(portfolio_router, prefix="/api")
    application.include_router(chat_router, prefix="/api")

    application.state.cache = mock_cache
    application.state.market_source = mock_source
    return application
