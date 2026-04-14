# Market Simulator Design

Approach and code structure for simulating realistic stock prices when no `MASSIVE_API_KEY` is configured.

---

## Overview

The simulator uses **Geometric Brownian Motion (GBM)** — the standard model underlying Black-Scholes option pricing. Prices evolve continuously with random noise, can never go negative, and exhibit the lognormal distribution seen in real equity markets.

Key properties:
- Updates at ~500 ms intervals (configurable)
- Correlated moves across tickers (tech stocks move together, etc.)
- Per-ticker volatility and drift parameters matching real-world behavior
- Occasional random "events" — sudden 2–5% moves that add visual drama
- Dynamically add/remove tickers at runtime without restarting

---

## GBM Mathematics

At each discrete time step a stock price evolves as:

```
S(t + dt) = S(t) × exp((μ - σ²/2) × dt  +  σ × √dt × Z)
```

| Variable | Meaning |
|---|---|
| `S(t)` | Current price |
| `μ` (mu) | Annualized drift / expected return (e.g. 0.05 = 5%) |
| `σ` (sigma) | Annualized volatility (e.g. 0.20 = 20%) |
| `dt` | Time step as a fraction of one trading year |
| `Z` | Standard normal random variable drawn from N(0, 1) |

### Calibrating `dt` for 500 ms ticks

A trading year has approximately 252 days × 6.5 hours × 3600 seconds = 5,896,800 seconds.

```
dt = 0.5 / 5_896_800  ≈  8.48e-8
```

This tiny `dt` produces sub-cent moves per tick that accumulate naturally into realistic intraday ranges over a simulated session.

**Sanity check**: with `σ = 0.20` and 500 ms ticks, the expected per-tick standard deviation is:
```
σ × √dt = 0.20 × √(8.48e-8) ≈ 0.0058%
```
For a $190 stock that's ±$0.011 per tick — realistic.

---

## Correlated Moves

Real stocks don't move independently. Tech stocks tend to rise and fall together. We use **Cholesky decomposition** of a correlation matrix to produce correlated random draws:

```
Given correlation matrix C, compute L = cholesky(C)
Then: Z_correlated = L @ Z_independent
```

where `Z_independent` is a vector of i.i.d. standard normals. The Cholesky factor `L` is lower-triangular and satisfies `L @ Lᵀ = C`.

### Default Correlation Groups

| Group | Tickers | Intra-group ρ | Cross-group ρ |
|---|---|---|---|
| Tech | AAPL, GOOGL, MSFT, AMZN, META, NVDA, NFLX | 0.60 | 0.30 |
| Finance | JPM, V | 0.50 | 0.30 |
| Idiosyncratic | TSLA | — | 0.25 |
| Unknown (dynamic) | any new ticker | — | 0.30 |

TSLA uses a lower cross-group correlation (0.25) because it behaves more like a momentum/meme stock than a pure tech company.

---

## Random Events

Every tick, each ticker has a small probability of a sudden price shock — simulating news, earnings surprises, or market dislocations.

```python
EVENT_PROBABILITY = 0.001   # 0.1% per tick

if random.random() < EVENT_PROBABILITY:
    shock = random.uniform(0.02, 0.05) * random.choice([-1, 1])
    price *= (1 + shock)
```

With 500 ms ticks this fires roughly once every 8 minutes per ticker. With 10 tickers, expect an event somewhere in the watchlist roughly every 50 seconds — enough to keep the UI visually interesting.

---

## Seed Prices

Realistic starting prices for the default watchlist tickers:

```python
# backend/app/market/seed_prices.py

SEED_PRICES: dict[str, float] = {
    "AAPL":  190.0,
    "GOOGL": 175.0,
    "MSFT":  420.0,
    "AMZN":  185.0,
    "TSLA":  250.0,
    "NVDA":  800.0,
    "META":  500.0,
    "JPM":   195.0,
    "V":     280.0,
    "NFLX":  600.0,
}
```

Tickers not in this dictionary (added dynamically by the user or AI) start at `$100.00` — a round number that's clearly simulated, avoids absurdly high or low starting points, and matches the PLAN spec.

---

## Per-Ticker Parameters

Each ticker has its own volatility and drift calibrated against historical behavior:

```python
# backend/app/market/seed_prices.py

TICKER_PARAMS: dict[str, dict] = {
    "AAPL":  {"sigma": 0.22, "mu": 0.05},
    "GOOGL": {"sigma": 0.25, "mu": 0.05},
    "MSFT":  {"sigma": 0.20, "mu": 0.05},
    "AMZN":  {"sigma": 0.28, "mu": 0.05},
    "TSLA":  {"sigma": 0.50, "mu": 0.03},   # High vol, lower expected drift
    "NVDA":  {"sigma": 0.40, "mu": 0.08},   # High vol, strong growth drift
    "META":  {"sigma": 0.30, "mu": 0.05},
    "JPM":   {"sigma": 0.18, "mu": 0.04},   # Low vol (bank)
    "V":     {"sigma": 0.17, "mu": 0.04},   # Low vol (payments)
    "NFLX":  {"sigma": 0.35, "mu": 0.05},
}

DEFAULT_PARAMS: dict = {"sigma": 0.25, "mu": 0.05}
```

`sigma` is annualized historical volatility. `mu` is annualized expected return (drift term). For a demo that runs minutes to hours, drift has negligible effect but is included for mathematical correctness.

---

## Implementation

### `GBMSimulator` — Pure Math, No I/O

```python
# backend/app/market/gbm.py
import math
import random
import numpy as np

from .seed_prices import SEED_PRICES, TICKER_PARAMS, DEFAULT_PARAMS

DT = 0.5 / (252 * 6.5 * 3600)   # 500 ms step in trading-year fraction
EVENT_PROBABILITY = 0.001


class GBMSimulator:
    """Generates correlated GBM price paths for multiple tickers.

    Pure computation class — no async, no I/O. SimulatorDataSource drives it.
    """

    def __init__(
        self,
        tickers: list[str],
        dt: float = DT,
        event_probability: float = EVENT_PROBABILITY,
    ) -> None:
        self._dt = dt
        self._event_prob = event_probability
        self._prices: dict[str, float] = {}
        self._params: dict[str, dict] = {}
        self._tickers: list[str] = []
        self._cholesky: np.ndarray | None = None

        for ticker in tickers:
            self.add_ticker(ticker)

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def add_ticker(self, ticker: str) -> None:
        """Add a ticker mid-session. Rebuilds correlation matrix."""
        if ticker in self._prices:
            return
        self._tickers.append(ticker)
        self._prices[ticker] = SEED_PRICES.get(ticker, 100.0)
        self._params[ticker] = TICKER_PARAMS.get(ticker, DEFAULT_PARAMS)
        self._rebuild_cholesky()

    def remove_ticker(self, ticker: str) -> None:
        """Remove a ticker mid-session. Rebuilds correlation matrix."""
        if ticker not in self._prices:
            return
        self._tickers.remove(ticker)
        del self._prices[ticker]
        del self._params[ticker]
        self._rebuild_cholesky()

    def step(self) -> dict[str, float]:
        """Advance one time step. Returns {ticker: new_price} for all active tickers."""
        n = len(self._tickers)
        if n == 0:
            return {}

        # Draw correlated standard normals
        z_independent = np.random.standard_normal(n)
        z = self._cholesky @ z_independent if self._cholesky is not None else z_independent

        result: dict[str, float] = {}
        for i, ticker in enumerate(self._tickers):
            mu    = self._params[ticker]["mu"]
            sigma = self._params[ticker]["sigma"]

            # GBM step (log-normal update)
            drift     = (mu - 0.5 * sigma ** 2) * self._dt
            diffusion = sigma * math.sqrt(self._dt) * float(z[i])
            self._prices[ticker] *= math.exp(drift + diffusion)

            # Occasional random shock
            if random.random() < self._event_prob:
                shock = random.uniform(0.02, 0.05) * random.choice([-1, 1])
                self._prices[ticker] *= (1 + shock)

            result[ticker] = round(self._prices[ticker], 2)

        return result

    def get_price(self, ticker: str) -> float | None:
        """Return the current internal price for a ticker (before next step)."""
        return self._prices.get(ticker)

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #

    def _rebuild_cholesky(self) -> None:
        """Rebuild Cholesky factor of the correlation matrix. O(n²)."""
        n = len(self._tickers)
        if n <= 1:
            self._cholesky = None
            return

        corr = np.eye(n)
        for i in range(n):
            for j in range(i + 1, n):
                rho = self._get_correlation(self._tickers[i], self._tickers[j])
                corr[i, j] = rho
                corr[j, i] = rho

        self._cholesky = np.linalg.cholesky(corr)

    def _get_correlation(self, t1: str, t2: str) -> float:
        """Return the pairwise correlation coefficient for two tickers."""
        TECH    = {"AAPL", "GOOGL", "MSFT", "AMZN", "META", "NVDA", "NFLX"}
        FINANCE = {"JPM", "V"}

        in_tech_1 = t1 in TECH;    in_tech_2 = t2 in TECH
        in_fin_1  = t1 in FINANCE; in_fin_2  = t2 in FINANCE

        if in_tech_1 and in_tech_2:
            return 0.60   # Same tech group: highly correlated
        if in_fin_1 and in_fin_2:
            return 0.50   # Same finance group: moderately correlated
        if t1 == "TSLA" or t2 == "TSLA":
            return 0.25   # TSLA is idiosyncratic
        return 0.30       # Cross-sector or unknown: baseline
```

### `SimulatorDataSource` — Async Driver

Lives in `simulator.py` alongside `GBMSimulator` (or in the same file). Implements `MarketDataSource` and drives the simulator in an async loop.

```python
# backend/app/market/simulator.py
import asyncio

from .interface import MarketDataSource, PriceCache
from .gbm import GBMSimulator


class SimulatorDataSource(MarketDataSource):
    """Wraps GBMSimulator in an async loop and writes updates into PriceCache."""

    def __init__(
        self,
        price_cache: PriceCache,
        update_interval: float = 0.5,   # seconds between ticks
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
            if self._sim:
                prices = self._sim.step()
                for ticker, price in prices.items():
                    self._cache.update(ticker=ticker, price=price)
            await asyncio.sleep(self._interval)
```

---

## File Structure

```
backend/
  app/
    market/
      __init__.py
      models.py        # PriceUpdate dataclass
      interface.py     # MarketDataSource ABC + PriceCache
      factory.py       # create_market_data_source()
      massive_client.py  # MassiveDataSource
      simulator.py     # SimulatorDataSource (async driver)
      gbm.py           # GBMSimulator (pure math, no I/O)
      seed_prices.py   # SEED_PRICES, TICKER_PARAMS, DEFAULT_PARAMS
```

Separating `GBMSimulator` (pure math) from `SimulatorDataSource` (async integration) makes unit testing straightforward — you can test price generation without any async infrastructure.

---

## Behavioral Notes

### Mathematical Guarantees
- **Prices never go negative** — GBM is multiplicative: `exp(x) > 0` always
- **Correct lognormal distribution** — the Itô correction `(μ - σ²/2)dt` ensures `E[S(t)] = S(0)·exp(μt)`
- **Correlation matrix is PSD** — Cholesky decomposition requires positive semi-definite input. Our correlation structure (all correlations between 0.25 and 0.60, diagonal = 1) satisfies this for any number of tickers

### Dynamic Ticker Addition
When a ticker is added mid-session:
1. `add_ticker(ticker)` is called on `GBMSimulator`
2. It appends the new ticker with `price = SEED_PRICES.get(ticker, 100.0)`
3. `_rebuild_cholesky()` runs — O(n²) in the number of active tickers, negligible for n < 50
4. The next `step()` call includes the new ticker

### Cholesky Rebuild Cost
For n tickers: O(n²) to build the correlation matrix, O(n³) for Cholesky factorization. At n=50 this is still sub-millisecond in numpy. No concern for practical use.

### Typical Intraday Ranges (Simulation vs Reality)
With 500 ms ticks and a ~6.5 hour session:

| Ticker | σ (annual) | Expected intraday range |
|---|---|---|
| AAPL | 0.22 | ±1.1% |
| TSLA | 0.50 | ±2.5% |
| NVDA | 0.40 | ±2.0% |
| JPM | 0.18 | ±0.9% |

These match real observed intraday ranges, making the simulation believable.

### Random Events Frequency
- Per ticker: `0.001 × 2 ticks/s = 0.002 events/s` → once every ~8 minutes
- For 10 tickers: once every ~50 seconds somewhere in the watchlist
- For 1 ticker: once every ~8 minutes

The `EVENT_PROBABILITY` constant in `gbm.py` can be tuned up for demo purposes.
