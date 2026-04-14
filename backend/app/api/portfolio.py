"""Portfolio API endpoints."""

import sqlite3
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_price_cache
from app.db import get_db
from app.db.models import (
    PortfolioHistoryResponse,
    PortfolioResponse,
    PortfolioSnapshot,
    Position,
    TradeRequest,
    TradeResponse,
)
from app.market import PriceCache

router = APIRouter()


def _get_portfolio(db: sqlite3.Connection, cache: PriceCache) -> PortfolioResponse:
    """Build a PortfolioResponse from DB + live prices."""
    user_row = db.execute(
        "SELECT cash_balance FROM user_profile WHERE id='default'"
    ).fetchone()
    cash_balance = user_row["cash_balance"] if user_row else 10000.0

    position_rows = db.execute(
        "SELECT ticker, quantity, avg_cost FROM positions WHERE user_id='default'"
    ).fetchall()

    positions = []
    position_value = 0.0
    for row in position_rows:
        ticker = row["ticker"]
        quantity = row["quantity"]
        avg_cost = row["avg_cost"]
        current_price = cache.get_price(ticker) or avg_cost
        unrealized_pnl = (current_price - avg_cost) * quantity
        pnl_percent = (current_price - avg_cost) / avg_cost * 100 if avg_cost else 0.0
        position_value += current_price * quantity
        positions.append(
            Position(
                ticker=ticker,
                quantity=quantity,
                avg_cost=avg_cost,
                current_price=current_price,
                unrealized_pnl=round(unrealized_pnl, 2),
                pnl_percent=round(pnl_percent, 2),
            )
        )

    total_value = cash_balance + position_value
    return PortfolioResponse(
        cash_balance=round(cash_balance, 2),
        total_value=round(total_value, 2),
        positions=positions,
    )


def _record_snapshot(db: sqlite3.Connection, total_value: float) -> None:
    db.execute(
        "INSERT INTO portfolio_snapshots (id, user_id, total_value) VALUES (?, 'default', ?)",
        (str(uuid.uuid4()), total_value),
    )


@router.get("/portfolio", response_model=PortfolioResponse)
async def get_portfolio(
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    cache: Annotated[PriceCache, Depends(get_price_cache)],
) -> PortfolioResponse:
    return _get_portfolio(db, cache)


@router.post("/portfolio/trade", response_model=TradeResponse)
async def execute_trade(
    body: TradeRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    cache: Annotated[PriceCache, Depends(get_price_cache)],
) -> TradeResponse:
    ticker = body.ticker.strip().upper()
    quantity = body.quantity
    side = body.side.lower()

    if quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be positive",
        )
    if side not in ("buy", "sell"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Side must be 'buy' or 'sell'",
        )

    price = cache.get_price(ticker)
    if price is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No price available for {ticker}",
        )

    user_row = db.execute(
        "SELECT cash_balance FROM user_profile WHERE id='default'"
    ).fetchone()
    cash_balance = user_row["cash_balance"] if user_row else 0.0

    if side == "buy":
        total_cost = price * quantity
        if cash_balance < total_cost:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient cash: need ${total_cost:.2f}, have ${cash_balance:.2f}",
            )
        # Deduct cash
        db.execute(
            "UPDATE user_profile SET cash_balance = cash_balance - ? WHERE id='default'",
            (total_cost,),
        )
        # Upsert position
        existing = db.execute(
            "SELECT quantity, avg_cost FROM positions WHERE user_id='default' AND ticker=?",
            (ticker,),
        ).fetchone()
        if existing:
            old_qty = existing["quantity"]
            old_avg = existing["avg_cost"]
            new_qty = old_qty + quantity
            new_avg = (old_avg * old_qty + price * quantity) / new_qty
            db.execute(
                "UPDATE positions SET quantity=?, avg_cost=?, updated_at=datetime('now') "
                "WHERE user_id='default' AND ticker=?",
                (new_qty, new_avg, ticker),
            )
        else:
            db.execute(
                "INSERT INTO positions (id, user_id, ticker, quantity, avg_cost) "
                "VALUES (?, 'default', ?, ?, ?)",
                (str(uuid.uuid4()), ticker, quantity, price),
            )
        # Record trade
        db.execute(
            "INSERT INTO trades (id, user_id, ticker, side, quantity, price) "
            "VALUES (?, 'default', ?, 'buy', ?, ?)",
            (str(uuid.uuid4()), ticker, quantity, price),
        )
        # Snapshot
        portfolio = _get_portfolio(db, cache)
        _record_snapshot(db, portfolio.total_value)

        return TradeResponse(
            status="ok",
            ticker=ticker,
            side="buy",
            quantity=quantity,
            price=price,
            total_cost=round(total_cost, 2),
        )

    else:  # sell
        total_proceeds = price * quantity
        existing = db.execute(
            "SELECT quantity FROM positions WHERE user_id='default' AND ticker=?",
            (ticker,),
        ).fetchone()
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No position in {ticker}",
            )
        held = existing["quantity"]
        if held < quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient shares: have {held}, trying to sell {quantity}",
            )
        # Add cash
        db.execute(
            "UPDATE user_profile SET cash_balance = cash_balance + ? WHERE id='default'",
            (total_proceeds,),
        )
        # Update/delete position
        new_qty = held - quantity
        if new_qty == 0:
            db.execute(
                "DELETE FROM positions WHERE user_id='default' AND ticker=?", (ticker,)
            )
        else:
            db.execute(
                "UPDATE positions SET quantity=?, updated_at=datetime('now') "
                "WHERE user_id='default' AND ticker=?",
                (new_qty, ticker),
            )
        # Record trade
        db.execute(
            "INSERT INTO trades (id, user_id, ticker, side, quantity, price) "
            "VALUES (?, 'default', ?, 'sell', ?, ?)",
            (str(uuid.uuid4()), ticker, quantity, price),
        )
        # Snapshot
        portfolio = _get_portfolio(db, cache)
        _record_snapshot(db, portfolio.total_value)

        return TradeResponse(
            status="ok",
            ticker=ticker,
            side="sell",
            quantity=quantity,
            price=price,
            total_cost=round(total_proceeds, 2),
        )


@router.get("/portfolio/history", response_model=PortfolioHistoryResponse)
async def get_portfolio_history(
    db: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PortfolioHistoryResponse:
    rows = db.execute(
        "SELECT total_value, recorded_at FROM portfolio_snapshots "
        "WHERE user_id='default' AND recorded_at >= datetime('now', '-24 hours') "
        "ORDER BY recorded_at ASC LIMIT 500"
    ).fetchall()

    snapshots = [
        PortfolioSnapshot(
            timestamp=row["recorded_at"],
            total_value=row["total_value"],
        )
        for row in rows
    ]
    return PortfolioHistoryResponse(snapshots=snapshots)
