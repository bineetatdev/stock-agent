import yfinance as yf
from agents.state import AgentState
from core.config import get_settings


def news_node(state: AgentState) -> dict:
    settings = get_settings()
    threshold_pct = settings.price_threshold_pct
    news: dict[str, list[str]] = {}

    for symbol, data in state["prices"].items():
        if abs(data.get("pct_change", 0)) < threshold_pct:
            continue
        try:
            ticker = yf.Ticker(symbol)
            articles = ticker.news[:5]
            headlines = []
            for article in articles:
                title = (
                    article.get("content", {}).get("title")
                    or article.get("title", "")
                )
                if title:
                    headlines.append(title)
            if headlines:
                news[symbol] = headlines
        except Exception as exc:
            print(f"[NewsAgent] Error fetching news for {symbol}: {exc}")

    return {"news": news}
