"""Watchlist API endpoints."""

import re
import sqlite3
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api.deps import get_market_source, get_price_cache
from app.db import get_db
from app.db.models import WatchlistResponse, WatchlistTicker
from app.market import MarketDataSource, PriceCache

router = APIRouter()

TICKER_RE = re.compile(r"^[A-Z]{1,10}$")


class AddTickerRequest(BaseModel):
    ticker: str


@router.get("/watchlist", response_model=WatchlistResponse)
async def get_watchlist(
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    cache: Annotated[PriceCache, Depends(get_price_cache)],
) -> WatchlistResponse:
    rows = db.execute(
        "SELECT ticker FROM watchlist WHERE user_id='default' ORDER BY added_at ASC"
    ).fetchall()

    tickers = []
    for row in rows:
        ticker = row["ticker"]
        update = cache.get(ticker)
        if update is not None:
            tickers.append(
                WatchlistTicker(
                    ticker=ticker,
                    price=update.price,
                    previous_price=update.previous_price,
                    change_percent=round(update.change_percent, 2),
                    direction=update.direction,
                )
            )
        else:
            tickers.append(
                WatchlistTicker(
                    ticker=ticker,
                    price=None,
                    previous_price=None,
                    change_percent=None,
                    direction=None,
                )
            )

    return WatchlistResponse(tickers=tickers)


@router.post("/watchlist", status_code=status.HTTP_201_CREATED)
async def add_ticker(
    request: Request,
    body: AddTickerRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    source: Annotated[MarketDataSource, Depends(get_market_source)],
) -> dict:
    ticker = body.ticker.strip().upper()
    if not TICKER_RE.match(ticker):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid ticker symbol: {ticker}",
        )

    existing = db.execute(
        "SELECT id FROM watchlist WHERE user_id='default' AND ticker=?", (ticker,)
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{ticker} is already on your watchlist",
        )

    db.execute(
        "INSERT INTO watchlist (id, user_id, ticker) VALUES (?, 'default', ?)",
        (str(uuid.uuid4()), ticker),
    )
    await source.add_ticker(ticker)
    return {"status": "ok", "ticker": ticker}


@router.delete("/watchlist/{ticker}")
async def remove_ticker(
    ticker: str,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    source: Annotated[MarketDataSource, Depends(get_market_source)],
) -> dict:
    ticker = ticker.upper()
    row = db.execute(
        "SELECT id FROM watchlist WHERE user_id='default' AND ticker=?", (ticker,)
    ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{ticker} is not on your watchlist",
        )

    db.execute(
        "DELETE FROM watchlist WHERE user_id='default' AND ticker=?", (ticker,)
    )
    await source.remove_ticker(ticker)
    return {"status": "ok"}
