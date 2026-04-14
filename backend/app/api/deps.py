"""Shared FastAPI dependencies for FinAlly API routes."""

from fastapi import Request

from app.market import MarketDataSource, PriceCache


def get_price_cache(request: Request) -> PriceCache:
    """Return the PriceCache stored in app state."""
    return request.app.state.cache


def get_market_source(request: Request) -> MarketDataSource:
    """Return the MarketDataSource stored in app state."""
    return request.app.state.market_source
