"""Tests for watchlist endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_get_watchlist_returns_tickers(test_app, mock_cache):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.get("/api/watchlist")
    assert response.status_code == 200
    data = response.json()
    assert "tickers" in data
    # Default seed has 10 tickers
    assert len(data["tickers"]) == 10
    tickers = [t["ticker"] for t in data["tickers"]]
    assert "AAPL" in tickers


@pytest.mark.asyncio
async def test_get_watchlist_includes_prices(test_app, mock_cache):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.get("/api/watchlist")
    data = response.json()
    aapl = next(t for t in data["tickers"] if t["ticker"] == "AAPL")
    assert aapl["price"] == pytest.approx(195.50, rel=0.01)
    assert aapl["direction"] in ("up", "down", "flat")


@pytest.mark.asyncio
async def test_get_watchlist_null_price_for_unknown_ticker(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.get("/api/watchlist")
    data = response.json()
    # Some tickers may not be in the mock cache (only AAPL, GOOGL, MSFT, TSLA are set)
    unknown = next((t for t in data["tickers"] if t["ticker"] not in ("AAPL", "GOOGL", "MSFT", "TSLA")), None)
    if unknown:
        assert unknown["price"] is None


@pytest.mark.asyncio
async def test_add_ticker_success(test_app, mock_source):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post("/api/watchlist", json={"ticker": "PYPL"})
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "ok"
    assert data["ticker"] == "PYPL"
    mock_source.add_ticker.assert_called_once_with("PYPL")


@pytest.mark.asyncio
async def test_add_ticker_normalizes_to_uppercase(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post("/api/watchlist", json={"ticker": "pypl"})
    assert response.status_code == 201
    assert response.json()["ticker"] == "PYPL"


@pytest.mark.asyncio
async def test_add_ticker_duplicate_returns_409(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post("/api/watchlist", json={"ticker": "AAPL"})
    assert response.status_code == 409
    assert "already on your watchlist" in response.json()["detail"]


@pytest.mark.asyncio
async def test_remove_ticker_success(test_app, mock_source):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.delete("/api/watchlist/AAPL")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    mock_source.remove_ticker.assert_called_once_with("AAPL")


@pytest.mark.asyncio
async def test_remove_ticker_not_found_returns_404(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.delete("/api/watchlist/UNKNOWN")
    assert response.status_code == 404
