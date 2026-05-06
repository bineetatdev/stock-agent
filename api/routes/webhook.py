import asyncio
import requests
from fastapi import APIRouter, Header, Request
from core.config import get_settings
from agents.supervisor import run_command, run_scheduled_check
from core.database import get_all_prices, get_tracked_stocks

router = APIRouter()


def _send_reply(chat_id: str, text: str) -> None:
    settings = get_settings()
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        requests.post(
            url,
            data={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=10,
        )
    except Exception as exc:
        print(f"[Webhook] Reply error: {exc}")


@router.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    settings = get_settings()
    if settings.telegram_webhook_secret and x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
        return {"ok": False}

    body = await request.json()
    message = body.get("message", {})
    chat_id = str(message.get("chat", {}).get("id", ""))
    text = message.get("text", "").strip()

    if not text.startswith("/"):
        return {"ok": True}

    # /check triggers the full scheduled pipeline in a background thread so the
    # webhook returns immediately; AlertAgent sends Telegram notifications directly.
    if text.lower() == "/check" and chat_id:
        _send_reply(chat_id, "⏳ Running immediate check — you'll receive alerts if anything significant is found.")
        current_prices = get_all_prices()
        asyncio.create_task(
            asyncio.to_thread(run_scheduled_check, get_tracked_stocks(), current_prices)
        )
        return {"ok": True}

    current_prices = get_all_prices()
    result = run_command(command=text, chat_id=chat_id, current_prices=current_prices)
    response_text = result.get("response", "")

    if response_text and chat_id:
        _send_reply(chat_id, response_text)

    return {"ok": True}
