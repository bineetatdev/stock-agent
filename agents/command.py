from datetime import datetime
import pytz
from agents.state import AgentState
from core.database import get_recent_alerts, get_all_prices, add_tracked_stock, remove_tracked_stock

IST = pytz.timezone("Asia/Kolkata")

_HELP = (
    "<b>Stock Agent Commands</b>\n\n"
    "/status — current prices and % change\n"
    "/summary — day's performance and alert count\n"
    "/check — trigger an immediate stock check\n"
    "/add SYMBOL — add a stock to tracking\n"
    "/remove SYMBOL — remove a stock from tracking\n"
    "/help — show this message"
)


def command_node(state: AgentState) -> dict:
    raw = (state.get("command") or "").strip()
    parts = raw.split()
    cmd = parts[0].lower() if parts else ""
    arg = parts[1].upper() if len(parts) > 1 else ""

    if cmd == "/help":
        return {"response": _HELP}

    if cmd == "/status":
        prices = state.get("prices") or get_all_prices()
        if not prices:
            return {"response": "No price data yet. Prices are fetched during market hours (9:15–15:30 IST)."}
        lines = ["<b>Current Prices</b>"]
        for symbol, data in prices.items():
            name = data.get("name", symbol)
            price = data.get("price", 0)
            pct = data.get("pct_change", 0)
            arrow = "📈" if pct >= 0 else "📉"
            lines.append(f"{arrow} <b>{name}</b>  ₹{price:,.2f}  ({pct:+.2f}%)")
        return {"response": "\n".join(lines)}

    if cmd == "/summary":
        db_prices = get_all_prices()
        alerts = get_recent_alerts(limit=100)
        today = datetime.now(IST).date().isoformat()
        today_alerts = [a for a in alerts if (a.get("triggered_at") or "").startswith(today)]
        lines = [f"<b>Daily Summary — {today}</b>", f"Total alerts today: {len(today_alerts)}", ""]
        for symbol, data in db_prices.items():
            name = data.get("name", symbol)
            price = data.get("price", 0)
            open_p = data.get("open_price")
            if open_p:
                pct = (price - open_p) / open_p * 100
                arrow = "📈" if pct >= 0 else "📉"
                lines.append(f"{arrow} <b>{name}</b>  ₹{price:,.2f}  ({pct:+.2f}% from open)")
            else:
                lines.append(f"<b>{name}</b>  ₹{price:,.2f}")
        return {"response": "\n".join(lines)}

    if cmd == "/add" and arg:
        add_tracked_stock(arg)
        return {"response": f"✅ <code>{arg}</code> added to tracking. It will be included in the next scheduled check."}

    if cmd == "/remove" and arg:
        removed = remove_tracked_stock(arg)
        if removed:
            return {"response": f"✅ <code>{arg}</code> removed from tracking."}
        return {"response": f"⚠️ <code>{arg}</code> is not in the tracking list."}

    if cmd == "/check":
        return {"response": "⏳ Check triggered — you'll receive alerts if anything significant is found."}

    return {"response": f"Unknown command: <code>{raw}</code>\n\nType /help for available commands."}
