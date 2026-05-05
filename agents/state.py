from typing import TypedDict


class AgentState(TypedDict):
    stocks: list[str]
    prices: dict[str, dict]       # {symbol: {price, prev_price, pct_change, name}}
    news: dict[str, list[str]]    # {symbol: [headline, ...]}
    analysis: dict[str, str]      # {symbol: full LLM response}
    alerts_sent: list[str]        # symbols for which alerts were sent this run
    command: str | None           # e.g. "/status" or "/add POWERINDIA.NS"
    command_chat_id: str | None   # Telegram chat_id to reply to
    response: str | None          # CommandAgent reply text
    triggered_by: str             # "scheduler" | "command" | "manual"
