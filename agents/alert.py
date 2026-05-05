import requests
from datetime import datetime
import pytz
from agents.state import AgentState
from core.config import get_settings
from core.database import save_alert

IST = pytz.timezone("Asia/Kolkata")


def _now_ist() -> str:
    return datetime.now(IST).strftime("%H:%M IST")


def _send_telegram(token: str, chat_id: str, message: str) -> bool:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = requests.post(
            url,
            data={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
            timeout=10,
        )
        return resp.status_code == 200
    except Exception as exc:
        print(f"[AlertAgent] Telegram error: {exc}")
        return False


def alert_node(state: AgentState) -> dict:
    settings = get_settings()
    alerts_sent: list[str] = []

    for symbol, analysis_text in state["analysis"].items():
        if "VERDICT: ALERT" not in analysis_text:
            continue

        data = state["prices"].get(symbol, {})
        price: float = data.get("price", 0)
        prev: float | None = data.get("prev_price")
        pct: float = data.get("pct_change", 0)
        name: str = data.get("name", symbol)
        arrow = "📈" if pct >= 0 else "📉"
        headlines = state["news"].get(symbol, [])
        headline_line = f'\n📰 News: "{headlines[0][:80]}"' if headlines else ""
        reasoning = analysis_text.split("VERDICT:")[0].strip()

        msg = (
            f"🚨 <b>STOCK ALERT — {name}</b>\n"
            f"{arrow} Price moved <b>{pct:+.2f}%</b>\n"
            f"💰 Current: <b>₹{price:,.2f}</b>"
            f"{f' | Prev: ₹{prev:,.2f}' if prev else ''}"
            f"{headline_line}\n"
            f"🤖 {reasoning}\n"
            f"⏰ {_now_ist()}"
        )

        sent = _send_telegram(settings.telegram_bot_token, settings.telegram_chat_id, msg)
        if sent:
            alerts_sent.append(symbol)
            save_alert(
                symbol=symbol,
                name=name,
                price=price,
                prev_price=prev,
                pct_change=pct,
                analysis=analysis_text,
            )

    return {"alerts_sent": alerts_sent}
