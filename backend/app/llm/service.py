"""LLM service for FinAlly chat integration via LiteLLM/OpenRouter/Cerebras."""

import json
import logging
import os

import litellm
from pydantic import BaseModel

from app.llm.context import format_portfolio_context

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are FinAlly, an AI trading assistant for a simulated portfolio. You help users analyze their portfolio, suggest trades, and execute them.

Your portfolio context will be provided in each message. You can:
- Analyze portfolio composition, risk concentration, and P&L
- Suggest and execute trades when the user asks
- Add/remove tickers from the watchlist
- Be concise and data-driven

Always respond with valid JSON matching the required schema. The "message" field contains your conversational response shown to the user. Use "trades" to execute trades and "watchlist_changes" to manage the watchlist."""

MOCK_RESPONSE = {
    "message": "I've reviewed your portfolio. You have a healthy mix of positions. I've added PYPL to your watchlist for monitoring.",
    "trades": [],
    "watchlist_changes": [{"ticker": "PYPL", "action": "add"}],
}


class TradeAction(BaseModel):
    ticker: str
    side: str  # "buy" or "sell"
    quantity: float


class WatchlistChange(BaseModel):
    ticker: str
    action: str  # "add" or "remove"


class LLMChatResponse(BaseModel):
    message: str
    trades: list[TradeAction] = []
    watchlist_changes: list[WatchlistChange] = []


async def process_chat(
    message: str,
    portfolio_context: dict,
    chat_history: list[dict],
) -> dict:
    """Process a chat message through the LLM and return structured response.

    Args:
        message: The user's message text
        portfolio_context: Dict with cash_balance, total_value, positions, watchlist
        chat_history: List of prior messages [{role, content}, ...]

    Returns:
        Dict with keys: message, trades, watchlist_changes
    """
    if os.environ.get("LLM_MOCK", "").lower() == "true":
        return MOCK_RESPONSE

    portfolio_text = format_portfolio_context(portfolio_context)
    full_system = f"{SYSTEM_PROMPT}\n\n{portfolio_text}"

    messages = [{"role": "system", "content": full_system}]
    for msg in chat_history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": message})

    try:
        response = await litellm.acompletion(
            model="openrouter/openai/gpt-oss-120b",
            messages=messages,
            response_format=LLMChatResponse,
            temperature=0.7,
            max_tokens=1000,
            extra_headers={"x-or-organization-id": "Cerebras"},
            api_key=os.environ.get("OPENROUTER_API_KEY"),
            api_base="https://openrouter.ai/api/v1",
        )
        content = response.choices[0].message.content
        parsed = LLMChatResponse.model_validate_json(content)
        return {
            "message": parsed.message,
            "trades": [t.model_dump() for t in parsed.trades],
            "watchlist_changes": [w.model_dump() for w in parsed.watchlist_changes],
        }
    except Exception as e:
        logger.error("LLM call failed: %s", e)
        return {
            "message": "I encountered an error processing your request. Please try again.",
            "trades": [],
            "watchlist_changes": [],
        }
