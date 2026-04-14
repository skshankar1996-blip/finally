# FinAlly — AI Trading Workstation

A Bloomberg-inspired trading terminal that streams live market data, simulates portfolio trading, and integrates an LLM chat assistant that can analyze positions and execute trades via natural language.

Built entirely by coding agents as a capstone project for an agentic AI coding course.

## Features

- **Live price streaming** via SSE with green/red flash animations and sparklines
- **Simulated portfolio** — $10k virtual cash, market orders, instant fills
- **Portfolio visualizations** — heatmap (treemap), P&L chart, positions table
- **AI chat assistant** — analyzes holdings, suggests and auto-executes trades
- **Watchlist management** — add/remove tickers manually or via AI

## Stack

Single Docker container on port 8000:

| Layer | Tech |
|---|---|
| Frontend | Next.js static export, TypeScript, Tailwind CSS |
| Backend | FastAPI (Python/uv), SSE streaming |
| Database | SQLite, lazy-initialized |
| AI | LiteLLM → OpenRouter (Cerebras) with structured outputs |
| Market data | GBM simulator (default) or Massive/Polygon API |

## Quick Start

```bash
cp .env.example .env
# Add OPENROUTER_API_KEY to .env

docker build -t finally .
docker run -v finally-data:/app/db -p 8000:8000 --env-file .env finally
# Open http://localhost:8000
```

Or use the helper scripts:

```bash
./scripts/start_mac.sh   # macOS/Linux
.\scripts\start_windows.ps1  # Windows
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | OpenRouter key for AI chat |
| `MASSIVE_API_KEY` | No | Polygon.io key for real market data (omit to use simulator) |
| `LLM_MOCK` | No | `true` for deterministic mock responses (CI/testing) |

## Project Structure

```
finally/
├── frontend/    # Next.js app
├── backend/     # FastAPI app + SQLite schema
├── scripts/     # Docker start/stop helpers
├── test/        # Playwright E2E tests
├── planning/    # Spec and agent contracts
└── db/          # SQLite volume mount (runtime only)
```
