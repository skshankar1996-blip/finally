"""Portfolio context formatting for LLM prompts."""


def format_portfolio_context(portfolio_context: dict) -> str:
    """Format the portfolio dict into human-readable text for the system prompt.

    Args:
        portfolio_context: Dict with keys: cash_balance, total_value, positions, watchlist

    Returns:
        Formatted string describing the current portfolio state.
    """
    cash_balance = portfolio_context.get("cash_balance", 0.0)
    total_value = portfolio_context.get("total_value", 0.0)
    positions = portfolio_context.get("positions", [])
    watchlist = portfolio_context.get("watchlist", [])

    lines = [
        "Current Portfolio:",
        f"Cash: ${cash_balance:.2f}",
        f"Total Value: ${total_value:.2f}",
        "",
        "Positions:",
    ]

    if positions:
        for pos in positions:
            ticker = pos.get("ticker", "")
            qty = pos.get("quantity", 0)
            avg_cost = pos.get("avg_cost", 0.0)
            current_price = pos.get("current_price", 0.0)
            unrealized_pnl = pos.get("unrealized_pnl", 0.0)
            pnl_percent = pos.get("pnl_percent", 0.0)
            lines.append(
                f"{ticker}: {qty} shares @ ${avg_cost:.2f} avg, "
                f"current ${current_price:.2f}, "
                f"PnL: ${unrealized_pnl:.2f} ({pnl_percent:.1f}%)"
            )
    else:
        lines.append("None")

    lines.append("")

    # Format watchlist tickers with prices
    if watchlist:
        watchlist_parts = []
        for item in watchlist:
            ticker = item.get("ticker", "")
            price = item.get("price")
            if price is not None:
                watchlist_parts.append(f"{ticker} (${price:.2f})")
            else:
                watchlist_parts.append(ticker)
        lines.append(f"Watchlist: {', '.join(watchlist_parts)}")
    else:
        lines.append("Watchlist: (empty)")

    return "\n".join(lines)
