# Market Data Backend — Code Review

**Date:** 2026-04-14
**Reviewer:** Claude Sonnet 4.6
**Scope:** `backend/app/market/` (8 source modules, ~350 LOC) and `backend/tests/market/` (6 test modules, 73 tests)

---

## 1. Test Results

**73 tests collected, 73 passed. 0 failures.**

All tests run cleanly on Python 3.13.7. The five failures noted in the archived prior review (`test_massive.py`) are resolved — the `massive` package is now installed and all 13 Massive tests pass.

```
tests/market/test_cache.py            13 passed
tests/market/test_factory.py           7 passed
tests/market/test_massive.py          13 passed
tests/market/test_models.py           11 passed
tests/market/test_simulator.py        17 passed
tests/market/test_simulator_source.py 10 passed
─────────────────────────────────────────────────
TOTAL                                 73 passed  (2.04s)
```

---

## 2. Lint

**`ruff check app/ tests/` — All checks passed.** No warnings in source or test code.

---

## 3. Coverage

**91% overall.** Up from 84% reported in the prior review (massive_client is now 94%, not 56%).

| Module              | Stmts | Miss | Cover | Uncovered Lines                  |
|---------------------|-------|------|-------|----------------------------------|
| `__init__.py`       | 0     | 0    | 100%  |                                  |
| `cache.py`          | 39    | 0    | 100%  |                                  |
| `factory.py`        | 15    | 0    | 100%  |                                  |
| `interface.py`      | 13    | 0    | 100%  |                                  |
| `models.py`         | 26    | 0    | 100%  |                                  |
| `seed_prices.py`    | 8     | 0    | 100%  |                                  |
| `massive_client.py` | 67    | 4    | 94%   | 85–87 (`_poll_loop` iterations), 125 (`_fetch_snapshots` body) |
| `simulator.py`      | 139   | 3    | 98%   | 149 (dead guard), 268–269 (exception log) |
| `stream.py`         | 36    | 24   | 33%   | 26–48, 62–87 (entire SSE path)   |
| **TOTAL**           | 349   | 31   | **91%** |                                |

The uncovered lines in `massive_client.py` and `simulator.py` are expected and benign (explained below). The 33% on `stream.py` is the only meaningful gap.

---

## 4. Architecture Assessment

The subsystem is cleanly designed around three patterns:

```
MarketDataSource (ABC)
├── SimulatorDataSource  →  GBM + Cholesky correlated moves
└── MassiveDataSource    →  Polygon.io REST poller
        │
        ▼
   PriceCache (thread-safe, version-stamped)
        │
        ├──→ SSE stream  (/api/stream/prices)
        ├──→ Portfolio valuation
        └──→ Trade execution
```

**Strategy pattern** — both data sources implement the same ABC; all downstream code is source-agnostic.

**Shared PriceCache** — producers write, consumers read; version counter enables change-only SSE pushes.

**Separation of concerns** — each of the 8 modules has a single clearly-stated responsibility.

---

## 5. Issues Found

### 5.1 `cache.py:25` — `timestamp or time.time()` falsy-check is subtly wrong (Medium)

```python
ts = timestamp or time.time()
```

If `timestamp=0.0` is passed (Unix epoch), it is treated as falsy and silently replaced with `time.time()`. The correct idiom is:

```python
ts = timestamp if timestamp is not None else time.time()
```

In practice a timestamp of 0 won't occur for real market data, but the Massive client passes `snap.last_trade.timestamp / 1000.0` which is a computed float — a defensive fix is warranted.

### 5.2 `cache.py:65–67` — `version` property reads without holding the lock (Low)

```python
@property
def version(self) -> int:
    return self._version
```

Every other read/write on this class holds `self._lock`. On CPython the GIL makes a single integer read atomic, so this won't corrupt. However it is inconsistent and would be a race under Python 3.13 free-threaded builds (PEP 703). A one-line fix:

```python
@property
def version(self) -> int:
    with self._lock:
        return self._version
```

### 5.3 `stream.py:17` — Module-level `router` shared across `create_stream_router()` calls (Low)

```python
router = APIRouter(prefix="/api/stream", tags=["streaming"])

def create_stream_router(price_cache: PriceCache) -> APIRouter:
    @router.get("/prices")  # registers on the module-level singleton
    async def stream_prices(...): ...
    return router
```

The factory pattern suggests the function creates a new router, but it mutates and returns the module-level singleton. Calling `create_stream_router()` twice (e.g. in test isolation) would register `/prices` twice on the same router object, causing a route conflict. The fix is to instantiate the router inside the factory:

```python
def create_stream_router(price_cache: PriceCache) -> APIRouter:
    router = APIRouter(prefix="/api/stream", tags=["streaming"])
    @router.get("/prices")
    ...
    return router
```

### 5.4 `stream.py` — No tests for the SSE path (Low)

`stream.py` is at 33% coverage (only imports and the module-level router creation are exercised). The `_generate_events` generator and `stream_prices` endpoint — the primary consumer of PriceCache — have zero test coverage.

An ASGI integration test using `httpx.AsyncClient` + `starlette.testclient.TestClient` would cover:
- SSE events are yielded when the cache has data
- Version-based deduplication suppresses redundant pushes
- Disconnect handling terminates the loop

This is the most significant testing gap. PriceCache and the SSE consumer interact at the critical path; a bug here (e.g., race between version check and get_all) would be invisible until production.

### 5.5 `simulator.py:149` — Unreachable duplicate guard (Trivial)

```python
def _add_ticker_internal(self, ticker: str) -> None:
    if ticker in self._prices:  # Line 149 — never reached
        return
```

Both callers already guard against duplicates before calling this method (`add_ticker` checks `if ticker in self._prices: return` at line 123; the constructor iterates a unique input list). The dead guard is why line 149 shows as uncovered. It can be removed, or a comment can explain why it's intentionally defensive.

---

## 6. Design Observations

### What's done well

**GBM implementation is mathematically correct.** The formula `S(t+dt) = S(t) * exp((mu - 0.5*sigma²)*dt + sigma*sqrt(dt)*Z)` is the exact Euler–Maruyama discretisation of lognormal GBM. Prices can never go negative. The `dt` value (~8.5e-8 for 500ms ticks) is correctly computed from trading calendar seconds.

**Cholesky decomposition for correlations.** Using `np.linalg.cholesky` on the sector-based correlation matrix is the standard, correct approach. The correlation structure (tech 0.6, finance 0.5, cross/TSLA 0.3) is realistic. Rebuilding on every add/remove is O(n²) but n ≤ 50, so negligible.

**Per-ticker volatility parameters are well-calibrated.** TSLA at σ=0.50 vs V at σ=0.17 reflects real-world annualised volatility differences. NVDA at μ=0.08 (higher drift) is a deliberate design choice.

**Random event shocks.** ~0.1% per tick per ticker × 10 tickers × 2 ticks/sec ≈ one event every ~50 seconds. This is enough for visual drama without destabilising prices.

**Background task lifecycle is correct.** Both sources use `asyncio.create_task`, check `not self._task.done()` before cancelling, and await the task to propagate `CancelledError`. `stop()` is idempotent on both implementations.

**PriceCache as single point of truth.** Producers and consumers are fully decoupled. The shallow copy in `get_all()` prevents consumers from accidentally mutating the store.

**SSE version-based deduplication.** The `last_version != current_version` check avoids pushing unchanged data every 500ms. The `retry: 1000\n\n` directive at stream open ensures browser EventSource auto-reconnects within 1 second. `X-Accel-Buffering: no` proactively disables nginx SSE buffering.

**Input normalisation in MassiveDataSource.** `add_ticker` and `remove_ticker` call `.upper().strip()` — the SimulatorDataSource does not. This asymmetry is minor (the factory never gives you both at once) but worth noting for future refactoring.

### Missing tests

| Gap | Risk |
|-----|------|
| No SSE integration test for `stream.py` | Medium — primary output path untested |
| No concurrent PriceCache write test | Low — lock usage looks correct; empirical verification would confirm |
| No full 10-ticker GBM test | Low — Cholesky with the full default set exercises the largest matrix |

---

## 7. Verdict

**The market data backend is production-quality for a simulated trading application.** The GBM math is correct, the architecture is clean, all 73 tests pass, lint is clean, and the prior review's issues (build config, lazy imports, return type annotations, unused imports, test mocks) have been fully resolved.

### Must fix
*Nothing is blocking.* The implementation integrates cleanly with the rest of the application as-is.

### Should fix
1. **`cache.py:25`** — Change `timestamp or time.time()` to `timestamp if timestamp is not None else time.time()`. Semantically correct and defensive.
2. **`stream.py`** — Add at least one SSE integration test using `httpx.AsyncClient`. The SSE path is the primary data delivery mechanism and deserves coverage.
3. **`stream.py:17`** — Move `router = APIRouter(...)` inside `create_stream_router()` so the factory is truly isolated.

### Nice to have
4. **`cache.py:65`** — Put `version` property read under the lock for consistency (and forward-compatibility with no-GIL Python).
5. **`simulator.py:149`** — Remove or comment the unreachable guard in `_add_ticker_internal`.
6. **`massive_client.py`** — Normalise tickers to uppercase in `SimulatorDataSource.add_ticker`/`remove_ticker` to match `MassiveDataSource` behaviour (parity for when the factory switches modes).
