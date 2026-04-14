# Massive API Reference (formerly Polygon.io)

Reference documentation for the Massive (formerly Polygon.io) REST API as used in FinAlly.

## Overview

Polygon.io rebranded to **Massive** on October 30, 2025. Existing API keys and integrations continue to work unchanged.

- **Base URL**: `https://api.massive.com` (legacy `https://api.polygon.io` still works)
- **Python package**: `massive` — install via `pip install -U massive` or `uv add massive`
- **Min Python version**: 3.9+
- **Auth**: API key passed to `RESTClient(api_key=...)` or set via `POLYGON_API_KEY` env var

## Rate Limits

| Tier | Limit |
|------|-------|
| Free | 5 requests/minute |
| Paid (all tiers) | Unlimited (stay under ~100 req/s in practice) |

For FinAlly we poll on a fixed timer. Free tier: poll every 15 s. Paid: poll every 2–5 s.

## Client Initialization

```python
from massive import RESTClient

# Reads POLYGON_API_KEY from environment automatically
client = RESTClient()

# Or pass the key explicitly (preferred — reads our MASSIVE_API_KEY env var)
import os
client = RESTClient(api_key=os.environ["MASSIVE_API_KEY"])
```

---

## Endpoints Used in FinAlly

### 1. Full Market Snapshot — Multiple Tickers (Primary Endpoint)

Gets current prices for multiple tickers in a **single API call**. This is the main endpoint for polling.

**REST**: `GET /v2/snapshot/locale/us/markets/stocks/tickers`

| Query Parameter | Type | Description |
|---|---|---|
| `tickers` | string (comma-separated) | Tickers to fetch, e.g. `AAPL,GOOGL,MSFT` |
| `include_otc` | boolean | Include OTC securities (default: false) |

**Python client**:
```python
from massive import RESTClient

client = RESTClient(api_key=api_key)

# Get snapshots for specific tickers (one API call)
snapshots = client.get_snapshot_all(
    market_type="stocks",
    tickers=["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"],
)

for snap in snapshots:
    ticker = snap.ticker
    price  = snap.last_trade.price
    prev   = snap.prev_day.close           # previous day's close
    change = snap.todays_change_perc       # % change today
    ts     = snap.last_trade.sip_timestamp # Unix nanoseconds
    print(f"{ticker}: ${price:.2f}  ({change:+.2f}%)")
```

**REST Response structure** (per ticker, camelCase in JSON):
```json
{
  "count": 2,
  "status": "OK",
  "tickers": [
    {
      "ticker": "AAPL",
      "todaysChange": -4.54,
      "todaysChangePerc": -3.50,
      "updated": 1675190399000,
      "day": {
        "o": 129.61,
        "h": 130.15,
        "l": 125.07,
        "c": 125.07,
        "v": 111237700,
        "vw": 127.35
      },
      "lastTrade": {
        "p": 125.07,
        "s": 100,
        "x": 4,
        "t": 1675190399000000000
      },
      "lastQuote": {
        "P": 125.08,
        "S": 1000,
        "p": 125.06,
        "s": 500,
        "t": 1675190399500000000
      },
      "prevDay": {
        "o": 130.10,
        "h": 131.50,
        "l": 128.00,
        "c": 129.61,
        "v": 98000000,
        "vw": 129.80
      },
      "min": { "...": "most recent minute bar" }
    }
  ]
}
```

**Python client attribute names** (snake_case):

| Python attribute | Description |
|---|---|
| `snap.ticker` | Ticker symbol |
| `snap.last_trade.price` | Current price |
| `snap.last_trade.sip_timestamp` | Timestamp (Unix nanoseconds) |
| `snap.last_quote.bid_price` | Best bid |
| `snap.last_quote.ask_price` | Best ask |
| `snap.day.open / .high / .low / .close` | Today's OHLC |
| `snap.day.volume` | Today's volume |
| `snap.prev_day.close` | Previous day's close (used as `previous_price`) |
| `snap.todays_change` | Absolute price change today |
| `snap.todays_change_perc` | Percentage change today |
| `snap.updated` | Unix millisecond timestamp of last update |

**Key fields we extract in FinAlly**:
- `snap.last_trade.price` — current price for trading and display
- `snap.prev_day.close` — previous price reference (or cache the prior poll value)
- `snap.last_trade.sip_timestamp` — divide by 1e9 to get Unix seconds

---

### 2. Single Ticker Snapshot

For detailed data on one ticker (e.g. user clicks a ticker in the watchlist).

**REST**: `GET /v2/snapshot/locale/us/markets/stocks/tickers/{stocksTicker}`

**Python client**:
```python
snap = client.get_snapshot_ticker(
    market_type="stocks",
    ticker="AAPL",
)

print(f"Price:   ${snap.last_trade.price:.2f}")
print(f"Bid/Ask: ${snap.last_quote.bid_price} / ${snap.last_quote.ask_price}")
print(f"Day:     O={snap.day.open} H={snap.day.high} L={snap.day.low} C={snap.day.close}")
print(f"Change:  {snap.todays_change_perc:+.2f}%")
```

---

### 3. Previous Day Bar

The prior trading day's OHLCV for a ticker. Useful for seeding `previous_price` on startup.

**REST**: `GET /v2/aggs/ticker/{stocksTicker}/prev`

| Parameter | Type | Description |
|---|---|---|
| `stocksTicker` | string (path) | Ticker symbol, e.g. `AAPL` |
| `adjusted` | boolean (query) | Adjust for splits (default: true) |

**Response** (each result in `results` array):

| Field | Description |
|---|---|
| `o` | Open |
| `h` | High |
| `l` | Low |
| `c` | Close |
| `v` | Volume |
| `vw` | Volume-weighted average price |
| `t` | Unix millisecond timestamp |
| `n` | Transaction count |

**Python client**:
```python
for agg in client.get_previous_close_agg(ticker="AAPL"):
    print(f"Prev close: ${agg.close}")
    print(f"OHLC: O={agg.open} H={agg.high} L={agg.low} C={agg.close}")
    print(f"Volume: {agg.volume:,}")
```

---

### 4. Aggregates (Historical Bars)

Historical OHLCV bars over a date range. Not required for live polling but used if we add historical charts.

**REST**: `GET /v2/aggs/ticker/{stocksTicker}/range/{multiplier}/{timespan}/{from}/{to}`

**Python client**:
```python
aggs = []
for a in client.list_aggs(
    ticker="AAPL",
    multiplier=1,
    timespan="day",        # "minute", "hour", "day", "week", "month", "quarter", "year"
    from_="2024-01-01",
    to="2024-01-31",
    limit=50000,
):
    aggs.append(a)

for a in aggs:
    print(f"t={a.timestamp}  O={a.open} H={a.high} L={a.low} C={a.close} V={a.volume}")
```

---

### 5. Last Trade / Last Quote

Individual endpoints for the most recent trade or NBBO quote.

```python
# Most recent trade
trade = client.get_last_trade(ticker="AAPL")
print(f"Last trade: ${trade.price} × {trade.size} shares")

# Most recent NBBO quote
quote = client.get_last_quote(ticker="AAPL")
print(f"Bid: ${quote.bid_price} × {quote.bid_size}")
print(f"Ask: ${quote.ask_price} × {quote.ask_size}")
```

---

## How FinAlly Uses the API

The Massive poller runs as an async background task:

1. Collect all tickers from the watchlist
2. Call `get_snapshot_all()` with all tickers — **one API call**
3. Extract `last_trade.price` and `prev_day.close` from each snapshot
4. Write to the shared in-memory `PriceCache`
5. Sleep for the poll interval, then repeat

```python
import asyncio
import os
from massive import RESTClient

async def poll_massive(api_key: str, get_tickers, price_cache, interval: float = 15.0):
    """Poll Massive API and update the shared price cache."""
    client = RESTClient(api_key=api_key)

    while True:
        tickers = get_tickers()
        if tickers:
            try:
                snapshots = await asyncio.to_thread(
                    client.get_snapshot_all,
                    market_type="stocks",
                    tickers=tickers,
                )
                for snap in snapshots:
                    if snap.last_trade is None:
                        continue
                    price_cache.update(
                        ticker=snap.ticker,
                        price=snap.last_trade.price,
                        # Timestamps are nanoseconds; convert to seconds
                        timestamp=snap.last_trade.sip_timestamp / 1e9,
                    )
            except Exception as e:
                # Log and continue — don't crash the background task
                print(f"Massive poll error: {e}")

        await asyncio.sleep(interval)
```

---

## Error Handling

| HTTP Status | Meaning | Action |
|---|---|---|
| 401 | Invalid API key | Fail fast — misconfiguration |
| 403 | Plan doesn't include endpoint | Check account tier |
| 429 | Rate limit exceeded (free: 5/min) | Increase poll interval |
| 5xx | Server error | Client retries automatically (3 retries) |

```python
from massive.rest.exceptions import AuthError, RateLimitError

try:
    snapshots = client.get_snapshot_all(market_type="stocks", tickers=tickers)
except AuthError:
    raise RuntimeError("Invalid MASSIVE_API_KEY — check your .env")
except RateLimitError:
    await asyncio.sleep(60)   # Back off for a full minute
```

---

## Notes

- The snapshot endpoint returns all requested tickers in **one call** — essential for staying within free-tier rate limits
- Timestamps from `lastTrade` and `lastQuote` are Unix **nanoseconds**; `updated` is Unix **milliseconds**
- During market-closed hours `last_trade.price` reflects the last traded price (may include after-hours)
- The `day` object resets at market open; during pre-market, values may lag from the previous session
- When a ticker has no recent trade (e.g. very illiquid), `last_trade` may be `None` — always null-check
- The Python client uses snake_case attribute names even though the raw JSON is camelCase
