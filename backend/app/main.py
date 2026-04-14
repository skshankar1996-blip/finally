"""FinAlly FastAPI application entry point."""

import asyncio
import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.portfolio import router as portfolio_router
from app.api.watchlist import router as watchlist_router
from app.db import init_db
from app.db.database import DB_PATH
from app.market import PriceCache, create_market_data_source

logger = logging.getLogger(__name__)

# Load .env from project root (two levels up from backend/app/main.py → project root)
_env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(_env_path)


async def _snapshot_task(app: FastAPI) -> None:
    """Background task: record portfolio snapshot every 30 seconds."""
    import uuid

    while True:
        await asyncio.sleep(30)
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            try:
                user_row = conn.execute(
                    "SELECT cash_balance FROM user_profile WHERE id='default'"
                ).fetchone()
                cash_balance = user_row["cash_balance"] if user_row else 10000.0

                position_rows = conn.execute(
                    "SELECT ticker, quantity FROM positions WHERE user_id='default'"
                ).fetchall()
                position_value = 0.0
                cache: PriceCache = app.state.cache
                for row in position_rows:
                    price = cache.get_price(row["ticker"]) or 0.0
                    position_value += price * row["quantity"]

                total_value = cash_balance + position_value
                conn.execute(
                    "INSERT INTO portfolio_snapshots (id, user_id, total_value) "
                    "VALUES (?, 'default', ?)",
                    (str(uuid.uuid4()), total_value),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception as e:
            logger.warning("Portfolio snapshot failed: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database
    init_db()

    # Set up market data
    cache = PriceCache()
    source = create_market_data_source(cache)

    # Load watchlist from DB to seed the market source
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT ticker FROM watchlist WHERE user_id='default'"
        ).fetchall()
        tickers = [row[0] for row in rows]
    finally:
        conn.close()

    await source.start(tickers)

    app.state.cache = cache
    app.state.market_source = source

    # Start snapshot background task
    snapshot_task = asyncio.create_task(_snapshot_task(app))

    logger.info("FinAlly backend started. Watching %d tickers.", len(tickers))

    yield

    # Shutdown
    snapshot_task.cancel()
    try:
        await snapshot_task
    except asyncio.CancelledError:
        pass
    await source.stop()
    logger.info("FinAlly backend stopped.")


app = FastAPI(title="FinAlly", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(health_router, prefix="/api")
app.include_router(watchlist_router, prefix="/api")
app.include_router(portfolio_router, prefix="/api")
app.include_router(chat_router, prefix="/api")


from fastapi import Request
from fastapi.responses import StreamingResponse
from app.market.stream import _generate_events


@app.get("/api/stream/prices")
async def stream_prices(request: Request):
    """SSE endpoint for live price updates."""
    cache: PriceCache = request.app.state.cache
    return StreamingResponse(
        _generate_events(cache, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# Serve frontend static files (Next.js export)
_static_dir = Path(__file__).parent.parent / "static"
if _static_dir.exists():
    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="static")
