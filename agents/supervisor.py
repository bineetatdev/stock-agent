import agents.supervisor as _self_module

from langgraph.graph import StateGraph, END
from agents.state import AgentState
from agents.fetcher import fetcher_node
from agents.news import news_node
from agents.analyzer import analyzer_node
from agents.alert import alert_node
from agents.command import command_node
from core.config import get_settings
from core.database import get_tracked_stocks


def _route_after_fetcher(state: AgentState) -> str:
    threshold_pct = get_settings().price_threshold_pct
    for symbol, data in state["prices"].items():
        if abs(data.get("pct_change", 0)) >= threshold_pct:
            print(f"[Supervisor] {symbol} crossed {threshold_pct}% threshold → news/analysis")
            return "news"
    print(f"[Supervisor] No stock crossed {threshold_pct}% threshold — quiet check done")
    return END


def _route_after_analyzer(state: AgentState) -> str:
    for text in state["analysis"].values():
        if "VERDICT: ALERT" in text:
            return "alert"
    return END


def _build_scheduled_graph():
    graph = StateGraph(AgentState)
    # Use lambda wrappers so that patches to module-level names are picked up at call time
    graph.add_node("fetcher", lambda state: _self_module.fetcher_node(state))
    graph.add_node("news", lambda state: _self_module.news_node(state))
    graph.add_node("analyzer", lambda state: _self_module.analyzer_node(state))
    graph.add_node("alert", lambda state: _self_module.alert_node(state))
    graph.set_entry_point("fetcher")
    graph.add_conditional_edges("fetcher", _route_after_fetcher, {"news": "news", END: END})
    graph.add_edge("news", "analyzer")
    graph.add_conditional_edges("analyzer", _route_after_analyzer, {"alert": "alert", END: END})
    graph.add_edge("alert", END)
    return graph.compile()


def _build_command_graph():
    graph = StateGraph(AgentState)
    graph.add_node("command", lambda state: _self_module.command_node(state))
    graph.set_entry_point("command")
    graph.add_edge("command", END)
    return graph.compile()


def run_scheduled_check(stocks: list[str], prev_prices: dict) -> dict:
    graph = _build_scheduled_graph()
    initial: AgentState = {
        "stocks": stocks,
        "prices": prev_prices,
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": None,
        "command_chat_id": None,
        "response": None,
        "triggered_by": "scheduler",
    }
    return graph.invoke(initial)


def run_command(command: str, chat_id: str, current_prices: dict) -> dict:
    graph = _build_command_graph()
    initial: AgentState = {
        "stocks": get_tracked_stocks(),
        "prices": current_prices,
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": command,
        "command_chat_id": chat_id,
        "response": None,
        "triggered_by": "command",
    }
    return graph.invoke(initial)
