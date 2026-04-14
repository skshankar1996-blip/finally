"""Tests for LLM service module."""

import pytest

from app.llm.context import format_portfolio_context
from app.llm.service import MOCK_RESPONSE, process_chat


@pytest.mark.asyncio
async def test_mock_mode_returns_fixed_response(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "true")
    result = await process_chat("hello", {}, [])
    assert result["message"] == MOCK_RESPONSE["message"]
    assert result["trades"] == []
    assert result["watchlist_changes"] == [{"ticker": "PYPL", "action": "add"}]


@pytest.mark.asyncio
async def test_mock_mode_case_insensitive(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "TRUE")
    result = await process_chat("test", {}, [])
    assert result["message"] == MOCK_RESPONSE["message"]


@pytest.mark.asyncio
async def test_error_handling_returns_graceful_message(monkeypatch):
    monkeypatch.delenv("LLM_MOCK", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")

    import litellm

    async def mock_acompletion(*args, **kwargs):
        raise RuntimeError("API connection failed")

    monkeypatch.setattr(litellm, "acompletion", mock_acompletion)

    result = await process_chat("buy 10 AAPL", {}, [])
    assert "error" in result["message"].lower()
    assert result["trades"] == []
    assert result["watchlist_changes"] == []


def test_format_portfolio_context_with_positions():
    ctx = {
        "cash_balance": 7500.00,
        "total_value": 12340.50,
        "positions": [
            {
                "ticker": "AAPL",
                "quantity": 10,
                "avg_cost": 190.00,
                "current_price": 195.50,
                "unrealized_pnl": 55.00,
                "pnl_percent": 2.89,
            }
        ],
        "watchlist": [
            {"ticker": "AAPL", "price": 195.50},
            {"ticker": "GOOGL", "price": None},
        ],
    }
    text = format_portfolio_context(ctx)
    assert "Cash: $7500.00" in text
    assert "Total Value: $12340.50" in text
    assert "AAPL: 10 shares @ $190.00 avg" in text
    assert "GOOGL" in text


def test_format_portfolio_context_empty():
    ctx = {"cash_balance": 10000.0, "total_value": 10000.0, "positions": [], "watchlist": []}
    text = format_portfolio_context(ctx)
    assert "Cash: $10000.00" in text
    assert "None" in text
    assert "Watchlist: (empty)" in text


def test_format_portfolio_context_watchlist_with_prices():
    ctx = {
        "cash_balance": 5000.0,
        "total_value": 5000.0,
        "positions": [],
        "watchlist": [{"ticker": "TSLA", "price": 250.00}],
    }
    text = format_portfolio_context(ctx)
    assert "TSLA ($250.00)" in text


@pytest.mark.asyncio
async def test_mock_mode_false_does_not_return_mock(monkeypatch):
    """When LLM_MOCK is not set, should not return mock response (may fail without API key)."""
    monkeypatch.delenv("LLM_MOCK", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")

    import litellm

    async def mock_acompletion(*args, **kwargs):
        raise ValueError("no api key")

    monkeypatch.setattr(litellm, "acompletion", mock_acompletion)

    result = await process_chat("test", {}, [])
    # Should NOT be the mock response, should be an error response
    assert result["message"] != MOCK_RESPONSE["message"]
