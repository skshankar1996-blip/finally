"""Tests for portfolio endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_get_portfolio_shape(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.get("/api/portfolio")
    assert response.status_code == 200
    data = response.json()
    assert "cash_balance" in data
    assert "total_value" in data
    assert "positions" in data
    assert data["cash_balance"] == pytest.approx(10000.0)
    assert data["positions"] == []


@pytest.mark.asyncio
async def test_buy_trade_succeeds(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 10, "side": "buy"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["ticker"] == "AAPL"
    assert data["side"] == "buy"
    assert data["quantity"] == 10
    assert data["price"] == pytest.approx(195.50, rel=0.01)
    assert data["total_cost"] == pytest.approx(1955.0, rel=0.01)


@pytest.mark.asyncio
async def test_buy_deducts_cash(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 10, "side": "buy"},
        )
        portfolio = await client.get("/api/portfolio")
    data = portfolio.json()
    assert data["cash_balance"] == pytest.approx(10000.0 - 1955.0, rel=0.01)
    assert len(data["positions"]) == 1
    assert data["positions"][0]["ticker"] == "AAPL"


@pytest.mark.asyncio
async def test_buy_insufficient_cash_returns_400(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 100, "side": "buy"},
        )
    # 100 * 195.50 = 19550 > 10000
    assert response.status_code == 400
    assert "Insufficient cash" in response.json()["detail"]


@pytest.mark.asyncio
async def test_sell_succeeds_and_adds_cash(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 10, "side": "buy"},
        )
        response = await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 5, "side": "sell"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["side"] == "sell"


@pytest.mark.asyncio
async def test_sell_removes_position_when_fully_sold(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 10, "side": "buy"},
        )
        await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 10, "side": "sell"},
        )
        portfolio = await client.get("/api/portfolio")
    assert portfolio.json()["positions"] == []


@pytest.mark.asyncio
async def test_sell_without_position_returns_400(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        response = await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 5, "side": "sell"},
        )
    assert response.status_code == 400
    assert "No position" in response.json()["detail"]


@pytest.mark.asyncio
async def test_portfolio_history_returns_snapshots(test_app):
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        # Execute a trade to trigger a snapshot
        await client.post(
            "/api/portfolio/trade",
            json={"ticker": "AAPL", "quantity": 1, "side": "buy"},
        )
        response = await client.get("/api/portfolio/history")
    assert response.status_code == 200
    data = response.json()
    assert "snapshots" in data
    assert len(data["snapshots"]) >= 1
    snap = data["snapshots"][0]
    assert "timestamp" in snap
    assert "total_value" in snap
