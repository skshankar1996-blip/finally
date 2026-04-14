"""SSE integration tests for stream.py."""

from __future__ import annotations

import json

from app.market.cache import PriceCache
from app.market.stream import _generate_events, create_stream_router

# ---------------------------------------------------------------------------
# Minimal Request stub
# ---------------------------------------------------------------------------

class _FakeRequest:
    """Minimal stand-in for FastAPI Request used by _generate_events."""

    client = None  # suppresses the "client_ip" log lookup

    def __init__(self, *, disconnect_after: int = 1) -> None:
        """Disconnect after `disconnect_after` is_disconnected() calls."""
        self._checks = 0
        self._disconnect_after = disconnect_after

    async def is_disconnected(self) -> bool:
        self._checks += 1
        return self._checks > self._disconnect_after


# ---------------------------------------------------------------------------
# Factory / router tests (synchronous)
# ---------------------------------------------------------------------------

class TestCreateStreamRouter:
    """Tests for the create_stream_router factory."""

    def test_each_call_returns_independent_router(self):
        """Calling create_stream_router twice must not share state."""
        cache = PriceCache()
        r1 = create_stream_router(cache)
        r2 = create_stream_router(cache)
        assert r1 is not r2

    def test_router_has_prices_route(self):
        """The returned router must expose GET /api/stream/prices."""
        cache = PriceCache()
        router = create_stream_router(cache)
        paths = [r.path for r in router.routes]
        assert "/api/stream/prices" in paths

    def test_registering_twice_does_not_share_routes(self):
        """Routes on one router must not appear on another router."""
        cache = PriceCache()
        r1 = create_stream_router(cache)
        r2 = create_stream_router(cache)
        # Each router has exactly 1 route (/prices)
        assert len(r1.routes) == len(r2.routes) == 1
        # They are distinct route objects
        assert r1.routes[0] is not r2.routes[0]


# ---------------------------------------------------------------------------
# Generator tests (async, via asyncio_mode=auto in pyproject.toml)
# ---------------------------------------------------------------------------

class TestGenerateEvents:
    """Tests for the _generate_events async generator."""

    async def _collect(
        self,
        cache: PriceCache,
        *,
        disconnect_after: int = 1,
        interval: float = 0.0,
    ) -> list[str]:
        """Drive the generator until it terminates and collect all chunks."""
        req = _FakeRequest(disconnect_after=disconnect_after)
        chunks: list[str] = []
        async for chunk in _generate_events(cache, req, interval=interval):
            chunks.append(chunk)
        return chunks

    async def test_first_chunk_is_retry_directive(self):
        """Generator must open every stream with a retry directive."""
        cache = PriceCache()
        chunks = await self._collect(cache)
        assert chunks[0] == "retry: 1000\n\n"

    async def test_no_data_event_when_cache_empty(self):
        """An empty cache must produce only the retry directive, no data events."""
        cache = PriceCache()
        chunks = await self._collect(cache)
        data_chunks = [c for c in chunks if c.startswith("data: ")]
        assert data_chunks == []

    async def test_data_event_emitted_when_cache_has_prices(self):
        """A populated cache must cause a data event to be emitted."""
        cache = PriceCache()
        cache.update("AAPL", 190.50)
        cache.update("GOOGL", 175.00)
        # Allow one extra loop iteration so the data event fires
        chunks = await self._collect(cache, disconnect_after=2)
        data_chunks = [c for c in chunks if c.startswith("data: ")]
        assert len(data_chunks) >= 1

    async def test_data_event_payload_contains_all_tickers(self):
        """The data event JSON must contain every ticker in the cache."""
        cache = PriceCache()
        cache.update("AAPL", 190.50)
        cache.update("GOOGL", 175.00)
        chunks = await self._collect(cache, disconnect_after=2)
        data_chunks = [c for c in chunks if c.startswith("data: ")]
        payload = json.loads(data_chunks[0][len("data: "):])
        assert "AAPL" in payload
        assert "GOOGL" in payload
        assert payload["AAPL"]["price"] == 190.50
        assert payload["GOOGL"]["price"] == 175.00

    async def test_data_event_payload_shape(self):
        """Each ticker entry in the event must carry the required PriceUpdate fields."""
        cache = PriceCache()
        cache.update("TSLA", 250.00)
        chunks = await self._collect(cache, disconnect_after=2)
        data_chunks = [c for c in chunks if c.startswith("data: ")]
        entry = json.loads(data_chunks[0][len("data: "):])[" TSLA".strip()]
        for field in ("ticker", "price", "previous_price", "timestamp", "direction"):
            assert field in entry, f"Missing field: {field}"
        assert entry["ticker"] == "TSLA"
        assert entry["direction"] == "flat"

    async def test_version_deduplication_suppresses_repeated_events(self):
        """If the cache version does not change, no second data event is emitted."""
        cache = PriceCache()
        cache.update("NVDA", 800.00)
        # Let the generator loop 3 times (disconnect after 3rd check).
        # The cache is never updated again, so version stays the same after
        # the first event — subsequent loops must not emit more data events.
        chunks = await self._collect(cache, disconnect_after=3)
        data_chunks = [c for c in chunks if c.startswith("data: ")]
        assert len(data_chunks) == 1

    async def test_new_price_update_triggers_new_event(self):
        """Updating the cache version between loops must produce a second event."""
        cache = PriceCache()
        cache.update("JPM", 200.00)

        req = _FakeRequest(disconnect_after=4)
        chunks: list[str] = []
        loop_count = 0

        async for chunk in _generate_events(cache, req, interval=0.0):
            chunks.append(chunk)
            loop_count += 1
            # After the first data event fires, push a new price
            data_so_far = [c for c in chunks if c.startswith("data: ")]
            if len(data_so_far) == 1 and loop_count == 2:
                cache.update("JPM", 205.00)  # bumps version

        data_chunks = [c for c in chunks if c.startswith("data: ")]
        assert len(data_chunks) == 2

    async def test_generator_stops_on_disconnect(self):
        """Generator must terminate cleanly when is_disconnected() returns True."""
        cache = PriceCache()
        cache.update("AMZN", 180.00)
        # disconnect_after=0 means is_disconnected() is True on the first check
        chunks = await self._collect(cache, disconnect_after=0)
        # Only the initial retry directive before any loop body runs
        assert chunks == ["retry: 1000\n\n"]
