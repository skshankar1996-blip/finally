"""Pydantic models for FinAlly API request/response shapes."""

from pydantic import BaseModel


class Position(BaseModel):
    ticker: str
    quantity: float
    avg_cost: float
    current_price: float
    unrealized_pnl: float
    pnl_percent: float


class PortfolioResponse(BaseModel):
    cash_balance: float
    total_value: float
    positions: list[Position]


class TradeRequest(BaseModel):
    ticker: str
    quantity: float
    side: str  # "buy" or "sell"


class TradeResponse(BaseModel):
    status: str
    ticker: str | None = None
    side: str | None = None
    quantity: float | None = None
    price: float | None = None
    total_cost: float | None = None
    message: str | None = None


class WatchlistTicker(BaseModel):
    ticker: str
    price: float | None
    previous_price: float | None
    change_percent: float | None
    direction: str | None


class WatchlistResponse(BaseModel):
    tickers: list[WatchlistTicker]


class PortfolioSnapshot(BaseModel):
    timestamp: str
    total_value: float


class PortfolioHistoryResponse(BaseModel):
    snapshots: list[PortfolioSnapshot]


class ChatMessage(BaseModel):
    role: str
    content: str
    actions: dict | None = None


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    message: str
    trades: list[dict] = []
    watchlist_changes: list[dict] = []
    executed_trades: list[dict] = []
    errors: list[str] = []
