import requests
from fastapi import APIRouter, Request
from core.config import get_settings
from agents.supervisor import run_command
from core.database import get_all_prices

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
async def telegram_webhook(request: Request):
    body = await request.json()
    message = body.get("message", {})
    chat_id = str(message.get("chat", {}).get("id", ""))
    text = message.get("text", "").strip()

    if not text.startswith("/"):
        return {"ok": True}

    current_prices = get_all_prices()
    result = run_command(command=text, chat_id=chat_id, current_prices=current_prices)
    response_text = result.get("response", "")

    if response_text and chat_id:
        _send_reply(chat_id, response_text)

    return {"ok": True}
