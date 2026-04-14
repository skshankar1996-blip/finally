# Market Data Interface Design

Unified Python interface for market data in FinAlly. Two implementations — simulator and Massive API — sit behind one abstract interface. All downstream code (SSE streaming, price cache, portfolio valuation, trade execution) is source-agnostic.

---

## Core Data Model

```python
# backend/app/market/models.py
from dataclasses import dataclass

@dataclass
class PriceUpdate:
    """A single price update for one ticker."""
    ticker: str
    price: float
    previous_price: float
    timestamp: float      # Unix seconds
    change: float         # price - previous_price
    direction: str        # "up", "down", or "flat"
```

`PriceUpdate` is the only type that leaves the market data layer. Everything downstream works exclusively with these objects.

---

## Abstract Interface

```python
# backend/app/market/interface.py
from abc import ABC, abstractmethod

class MarketDataSource(ABC):
    """Abstract interface for market data providers.

    Implementors write price updates into a shared PriceCache.
    They do NOT return prices directly — they push on their own schedule.
    """

    @abstractmethod
    async def start(self, tickers: list[str]) -> None:
        """Begin producing price updates for the given tickers."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop producing price updates and clean up."""

    @abstractmethod
    async def add_ticker(self, ticker: str) -> None:
        """Add a ticker to the active set. Takes effect immediately."""

    @abstractmethod
    async def remove_ticker(self, ticker: str) -> None:
        """Remove a ticker from the active set and evict it from the cache."""

    @abstractmethod
    def get_tickers(self) -> list[str]:
        """Return the current list of active tickers."""
```

---

## Price Cache

Shared in-memory store. Both implementations write here; SSE streaming and trade execution read from here.

```python
# backend/app/market/interface.py  (same file as ABC)
import time
from threading import Lock

class PriceCache:
    """Thread-safe cache of latest prices per ticker."""

    def __init__(self) -> None:
        self._prices: dict[str, PriceUpdate] = {}
        self._lock = Lock()

    def update(self, ticker: str, price: float, timestamp: float | None = None) -> PriceUpdate:
        """Upsert price for a ticker. Returns the resulting PriceUpdate."""
        with self._lock:
            ts = timestamp or time.time()
            previous = self._prices.get(ticker)
            previous_price = previous.price if previous else price

            if price > previous_price:
                direction = "up"
            elif price < previous_price:
                direction = "down"
            else:
                direction = "flat"

            update = PriceUpdate(
                ticker=ticker,
                price=price,
                previous_price=previous_price,
                timestamp=ts,
                change=round(price - previous_price, 4),
                direction=direction,
            )
            self._prices[ticker] = update
            return update

    def get(self, ticker: str) -> PriceUpdate | None:
        """Get the latest price for a single ticker."""
        with self._lock:
            return self._prices.get(ticker)

    def get_all(self) -> dict[str, PriceUpdate]:
        """Return a snapshot of all current prices (shallow copy)."""
        with self._lock:
            return dict(self._prices)

    def remove(self, ticker: str) -> None:
        """Evict a ticker from the cache."""
        with self._lock:
            self._prices.pop(ticker, None)
```

---

## Factory Function

Select the implementation at startup based on environment variables.

```python
# backend/app/market/factory.py
import os

from .interface import MarketDataSource, PriceCache

def create_market_data_source(price_cache: PriceCache) -> MarketDataSource:
    """Return the appropriate MarketDataSource for the current environment.

    Uses Massive API if MASSIVE_API_KEY is set and non-empty.
    Falls back to the built-in simulator otherwise.
    """
    api_key = os.environ.get("MASSIVE_API_KEY", "").strip()

    if api_key:
        from .massive_client import MassiveDataSource
        return MassiveDataSource(api_key=api_key, price_cache=price_cache)
    else:
        from .simulator import SimulatorDataSource
        return SimulatorDataSource(price_cache=price_cache)
```

---

## Massive Implementation

```python
# backend/app/market/massive_client.py
import asyncio
from massive import RESTClient

from .interface import MarketDataSource, PriceCache

class MassiveDataSource(MarketDataSource):
    """Polls the Massive REST API and writes updates into PriceCache."""

    def __init__(
        self,
        api_key: str,
        price_cache: PriceCache,
        poll_interval: float = 15.0,   # seconds — safe for free tier (5 req/min)
    ) -> None:
        self._client = RESTClient(api_key=api_key)
        self._cache = price_cache
        self._interval = poll_interval
        self._tickers: list[str] = []
        self._task: asyncio.Task | None = None

    async def start(self, tickers: list[str]) -> None:
        self._tickers = list(tickers)
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def add_ticker(self, ticker: str) -> None:
        if ticker not in self._tickers:
            self._tickers.append(ticker)

    async def remove_ticker(self, ticker: str) -> None:
        self._tickers = [t for t in self._tickers if t != ticker]
        self._cache.remove(ticker)

    def get_tickers(self) -> list[str]:
        return list(self._tickers)

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #

    async def _poll_loop(self) -> None:
        while True:
            await self._poll_once()
            await asyncio.sleep(self._interval)

    async def _poll_once(self) -> None:
        tickers = list(self._tickers)
        if not tickers:
            return

        try:
            snapshots = await asyncio.to_thread(
                self._client.get_snapshot_all,
                market_type="stocks",
                tickers=tickers,
            )
            for snap in snapshots:
                if snap.last_trade is None:
                    continue   # No recent trade data — skip
                self._cache.update(
                    ticker=snap.ticker,
                    price=snap.last_trade.price,
                    # sip_timestamp is nanoseconds; convert to seconds
                    timestamp=snap.last_trade.sip_timestamp / 1e9,
                )
        except Exception as exc:
            # Never crash the background task — just log and retry next cycle
            print(f"[MassiveDataSource] poll error: {exc}")
```

---

## Simulator Implementation (Sketch)

```python
# backend/app/market/simulator.py
import asyncio

from .interface import MarketDataSource, PriceCache
from .gbm import GBMSimulator   # See MARKET_SIMULATOR.md

class SimulatorDataSource(MarketDataSource):
    """Runs GBM simulation and writes price updates into PriceCache every 500 ms."""

    def __init__(
        self,
        price_cache: PriceCache,
        update_interval: float = 0.5,   # seconds between price ticks
    ) -> None:
        self._cache = price_cache
        self._interval = update_interval
        self._tickers: list[str] = []
        self._sim: GBMSimulator | None = None
        self._task: asyncio.Task | None = None

    async def start(self, tickers: list[str]) -> None:
        self._tickers = list(tickers)
        self._sim = GBMSimulator(tickers=self._tickers)
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def add_ticker(self, ticker: str) -> None:
        if ticker not in self._tickers:
            self._tickers.append(ticker)
            if self._sim:
                self._sim.add_ticker(ticker)

    async def remove_ticker(self, ticker: str) -> None:
        self._tickers = [t for t in self._tickers if t != ticker]
        if self._sim:
            self._sim.remove_ticker(ticker)
        self._cache.remove(ticker)

    def get_tickers(self) -> list[str]:
        return list(self._tickers)

    async def _run_loop(self) -> None:
        while True:
            prices = self._sim.step()   # dict[str, float]
            for ticker, price in prices.items():
                self._cache.update(ticker=ticker, price=price)
            await asyncio.sleep(self._interval)
```

---

## Integration with SSE Streaming

The SSE endpoint reads from `PriceCache` on its own 500 ms timer and pushes to all connected clients. This is independent of how often the underlying source updates the cache.

```python
# backend/app/routes/stream.py
import asyncio
import json
from fastapi import Request
from fastapi.responses import StreamingResponse

from ..market.interface import PriceCache

async def price_stream_generator(price_cache: PriceCache, request: Request):
    """Async generator that yields SSE events every 500 ms."""
    while True:
        if await request.is_disconnected():
            break

        prices = price_cache.get_all()
        data = {
            ticker: {
                "ticker":         p.ticker,
                "price":          p.price,
                "previous_price": p.previous_price,
                "change":         p.change,
                "direction":      p.direction,
                "timestamp":      p.timestamp,
            }
            for ticker, p in prices.items()
        }
        yield f"data: {json.dumps(data)}\n\n"
        await asyncio.sleep(0.5)

def prices_sse_endpoint(price_cache: PriceCache):
    async def endpoint(request: Request):
        return StreamingResponse(
            price_stream_generator(price_cache, request),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",   # disable nginx buffering
            },
        )
    return endpoint
```

---

## Integration with Trade Execution

Portfolio routes read the current price synchronously from the cache — no async call needed:

```python
from ..market.interface import PriceCache

def execute_trade(ticker: str, quantity: float, side: str, price_cache: PriceCache, db):
    update = price_cache.get(ticker)
    if update is None:
        raise HTTPException(400, f"No price data for {ticker} — try again in a moment")
    current_price = update.price
    # ... proceed with trade at current_price
```

---

## Application Lifecycle

```python
# backend/app/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI

from .market.interface import PriceCache
from .market.factory import create_market_data_source
from .db import get_watchlist_tickers   # reads from SQLite

price_cache = PriceCache()
market_source = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global market_source
    initial_tickers = get_watchlist_tickers()       # e.g. ["AAPL","GOOGL",...]
    market_source = create_market_data_source(price_cache)
    await market_source.start(initial_tickers)
    yield
    await market_source.stop()

app = FastAPI(lifespan=lifespan)
```

---

## File Structure

```
backend/
  app/
    market/
      __init__.py
      models.py          # PriceUpdate dataclass
      interface.py       # MarketDataSource ABC + PriceCache
      factory.py         # create_market_data_source()
      massive_client.py  # MassiveDataSource
      simulator.py       # SimulatorDataSource
      gbm.py             # GBMSimulator (pure math, no I/O)
      seed_prices.py     # SEED_PRICES, TICKER_PARAMS, DEFAULT_PARAMS constants
```

---

## Design Decisions

| Decision | Rationale |
|---|---|
| Push-into-cache, not pull-on-demand | SSE reads every 500 ms regardless of source cadence; decouples streaming rate from poll rate |
| `asyncio.to_thread()` for Massive client | The `massive` SDK is synchronous — running it in a thread pool avoids blocking the event loop |
| `previous_price` from cache, not API | Gives per-tick deltas for flash animations rather than day-change deltas |
| Never crash background tasks | A transient API error shouldn't kill the live feed; log and retry next cycle |
| `remove_ticker` evicts from cache | Prevents stale tickers appearing in SSE stream after watchlist removal |
