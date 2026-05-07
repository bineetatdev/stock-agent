from langchain_groq import ChatGroq
from agents.state import AgentState
from core.config import get_settings

_PROMPT = (
    "{name} ({symbol}) moved {pct:+.2f}% in the last 15 minutes. "
    "Recent news: {news}. "
    "Is this move significant or noise? "
    "Provide a 2-sentence analysis and end with exactly: VERDICT: ALERT or VERDICT: IGNORE."
)


def analyzer_node(state: AgentState) -> dict:
    settings = get_settings()
    threshold_pct = settings.price_threshold_pct
    analysis: dict[str, str] = {}

    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        groq_api_key=settings.groq_api_key,
        temperature=0.2,
    )

    for symbol, data in state["prices"].items():
        if abs(data.get("pct_change", 0)) < threshold_pct:
            continue

        headlines = state["news"].get(symbol, [])
        news_str = "; ".join(headlines[:3]) if headlines else "No recent news found."

        prompt = _PROMPT.format(
            name=data["name"],
            symbol=symbol,
            pct=data["pct_change"],
            news=news_str,
        )

        try:
            response = llm.invoke(prompt)
            analysis[symbol] = response.content
            verdict = "ALERT" if "VERDICT: ALERT" in response.content else "IGNORE"
            print(f"[AnalysisAgent] {symbol}: VERDICT {verdict}")
        except Exception as exc:
            print(f"[AnalysisAgent] Groq error for {symbol}: {exc}")
            analysis[symbol] = f"Analysis unavailable due to error. VERDICT: ALERT"

    return {"analysis": analysis}
