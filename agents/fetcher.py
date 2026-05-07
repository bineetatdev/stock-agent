import time
import yfinance as yf
from agents.state import AgentState

STOCK_NAMES: dict[str, str] = {
    "POWERINDIA.NS": "Hitachi Energy",
    "INDIGO.NS": "IndiGo",
    "GMRINFRA.NS": "GMR Infra",
    "NBCC.NS": "NBCC",
}


def get_display_name(symbol: str) -> str:
    return STOCK_NAMES.get(symbol, symbol.replace(".NS", "").replace(".BO", ""))


def fetcher_node(state: AgentState) -> dict:
    prev_prices = state.get("prices", {})
    new_prices: dict[str, dict] = {}

    for symbol in state["stocks"]:
        try:
            ticker = yf.Ticker(symbol)
            # interval="1m" gives live intraday prices; period="1d" alone returns
            # only the previous session's daily candle, which never changes intraday.
            hist = ticker.history(period="1d", interval="1m")
            if not hist.empty:
                price = float(hist["Close"].iloc[-1])
            else:
                price = float(ticker.fast_info.last_price)
            time.sleep(1)
        except Exception as exc:
            print(f"[FetcherAgent] Error fetching {symbol}: {exc}")
            continue

        prev = prev_prices.get(symbol, {}).get("price")
        pct_change = ((price - prev) / prev * 100) if prev else 0.0

        if prev:
            print(f"[FetcherAgent] {symbol}: ₹{price:.2f} ({pct_change:+.2f}% | prev ₹{prev:.2f})")
        else:
            print(f"[FetcherAgent] {symbol}: ₹{price:.2f} (no prev price yet)")

        new_prices[symbol] = {
            "price": price,
            "prev_price": prev,
            "pct_change": pct_change,
            "name": get_display_name(symbol),
        }

    return {"prices": new_prices}
