"""Chat API endpoint."""

import json
import sqlite3
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_market_source, get_price_cache
from app.db import get_db
from app.db.models import ChatRequest, ChatResponse
from app.llm import process_chat
from app.market import MarketDataSource, PriceCache

router = APIRouter()


def _build_portfolio_context(db: sqlite3.Connection, cache: PriceCache) -> dict:
    """Build portfolio context dict for the LLM prompt."""
    user_row = db.execute(
        "SELECT cash_balance FROM user_profile WHERE id='default'"
    ).fetchone()
    cash_balance = user_row["cash_balance"] if user_row else 10000.0

    position_rows = db.execute(
        "SELECT ticker, quantity, avg_cost FROM positions WHERE user_id='default'"
    ).fetchall()
    positions = []
    total_position_value = 0.0
    for row in position_rows:
        ticker = row["ticker"]
        quantity = row["quantity"]
        avg_cost = row["avg_cost"]
        current_price = cache.get_price(ticker) or avg_cost
        unrealized_pnl = (current_price - avg_cost) * quantity
        pnl_percent = (current_price - avg_cost) / avg_cost * 100 if avg_cost else 0.0
        total_position_value += current_price * quantity
        positions.append({
            "ticker": ticker,
            "quantity": quantity,
            "avg_cost": avg_cost,
            "current_price": current_price,
            "unrealized_pnl": round(unrealized_pnl, 2),
            "pnl_percent": round(pnl_percent, 2),
        })

    watchlist_rows = db.execute(
        "SELECT ticker FROM watchlist WHERE user_id='default' ORDER BY added_at ASC"
    ).fetchall()
    watchlist = []
    for row in watchlist_rows:
        ticker = row["ticker"]
        price = cache.get_price(ticker)
        watchlist.append({"ticker": ticker, "price": price})

    return {
        "cash_balance": cash_balance,
        "total_value": cash_balance + total_position_value,
        "positions": positions,
        "watchlist": watchlist,
    }


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    db: Annotated[sqlite3.Connection, Depends(get_db)],
    cache: Annotated[PriceCache, Depends(get_price_cache)],
    source: Annotated[MarketDataSource, Depends(get_market_source)],
) -> ChatResponse:
    # Load chat history (last 20 messages)
    history_rows = db.execute(
        "SELECT role, content FROM chat_messages WHERE user_id='default' "
        "ORDER BY created_at DESC LIMIT 20"
    ).fetchall()
    chat_history = [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(history_rows)
    ]

    portfolio_context = _build_portfolio_context(db, cache)

    # Call LLM
    llm_result = await process_chat(body.message, portfolio_context, chat_history)

    executed_trades = []
    errors = []

    # Auto-execute trades
    for trade in llm_result.get("trades", []):
        ticker = trade.get("ticker", "").upper()
        side = trade.get("side", "").lower()
        quantity = trade.get("quantity", 0)

        if not ticker or side not in ("buy", "sell") or quantity <= 0:
            errors.append(f"Invalid trade: {trade}")
            continue

        price = cache.get_price(ticker)
        if price is None:
            errors.append(f"No price available for {ticker}")
            continue

        user_row = db.execute(
            "SELECT cash_balance FROM user_profile WHERE id='default'"
        ).fetchone()
        cash_balance = user_row["cash_balance"] if user_row else 0.0

        if side == "buy":
            total_cost = price * quantity
            if cash_balance < total_cost:
                errors.append(
                    f"Insufficient cash to buy {quantity} {ticker}: "
                    f"need ${total_cost:.2f}, have ${cash_balance:.2f}"
                )
                continue
            db.execute(
                "UPDATE user_profile SET cash_balance = cash_balance - ? WHERE id='default'",
                (total_cost,),
            )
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
            db.execute(
                "INSERT INTO trades (id, user_id, ticker, side, quantity, price) "
                "VALUES (?, 'default', ?, 'buy', ?, ?)",
                (str(uuid.uuid4()), ticker, quantity, price),
            )
            executed_trades.append(
                {"ticker": ticker, "side": "buy", "quantity": quantity, "price": price}
            )

        else:  # sell
            existing = db.execute(
                "SELECT quantity FROM positions WHERE user_id='default' AND ticker=?",
                (ticker,),
            ).fetchone()
            if not existing or existing["quantity"] < quantity:
                held = existing["quantity"] if existing else 0
                errors.append(
                    f"Cannot sell {quantity} {ticker}: only have {held} shares"
                )
                continue
            proceeds = price * quantity
            db.execute(
                "UPDATE user_profile SET cash_balance = cash_balance + ? WHERE id='default'",
                (proceeds,),
            )
            new_qty = existing["quantity"] - quantity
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
            db.execute(
                "INSERT INTO trades (id, user_id, ticker, side, quantity, price) "
                "VALUES (?, 'default', ?, 'sell', ?, ?)",
                (str(uuid.uuid4()), ticker, quantity, price),
            )
            executed_trades.append(
                {"ticker": ticker, "side": "sell", "quantity": quantity, "price": price}
            )

    # Auto-execute watchlist changes
    for change in llm_result.get("watchlist_changes", []):
        ticker = change.get("ticker", "").upper()
        action = change.get("action", "").lower()
        if not ticker or action not in ("add", "remove"):
            continue

        if action == "add":
            existing = db.execute(
                "SELECT id FROM watchlist WHERE user_id='default' AND ticker=?", (ticker,)
            ).fetchone()
            if not existing:
                db.execute(
                    "INSERT INTO watchlist (id, user_id, ticker) VALUES (?, 'default', ?)",
                    (str(uuid.uuid4()), ticker),
                )
                try:
                    await source.add_ticker(ticker)
                except Exception:
                    pass
        elif action == "remove":
            db.execute(
                "DELETE FROM watchlist WHERE user_id='default' AND ticker=?", (ticker,)
            )
            try:
                await source.remove_ticker(ticker)
            except Exception:
                pass

    # Persist messages
    actions_json = json.dumps({
        "trades": llm_result.get("trades", []),
        "watchlist_changes": llm_result.get("watchlist_changes", []),
        "executed_trades": executed_trades,
        "errors": errors,
    })
    db.execute(
        "INSERT INTO chat_messages (id, user_id, role, content) VALUES (?, 'default', 'user', ?)",
        (str(uuid.uuid4()), body.message),
    )
    db.execute(
        "INSERT INTO chat_messages (id, user_id, role, content, actions) "
        "VALUES (?, 'default', 'assistant', ?, ?)",
        (str(uuid.uuid4()), llm_result["message"], actions_json),
    )

    return ChatResponse(
        message=llm_result["message"],
        trades=llm_result.get("trades", []),
        watchlist_changes=llm_result.get("watchlist_changes", []),
        executed_trades=executed_trades,
        errors=errors,
    )
