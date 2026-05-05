import os
os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-bot-token")
os.environ.setdefault("TELEGRAM_CHAT_ID", "123456")

from agents.state import AgentState


def make_state(**overrides) -> AgentState:
    base: AgentState = {
        "stocks": ["POWERINDIA.NS"],
        "prices": {},
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": None,
        "command_chat_id": None,
        "response": None,
        "triggered_by": "scheduler",
    }
    base.update(overrides)
    return base
