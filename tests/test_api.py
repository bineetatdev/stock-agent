import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


@pytest.fixture
async def app():
    # Minimal test app — skips lifespan so scheduler/DB setup is not needed
    from api.routes.status import router as status_router
    from api.routes.webhook import router as webhook_router
    from api.routes.dashboard import router as dashboard_router
    test_app = FastAPI()
    test_app.mount("/static", StaticFiles(directory="static"), name="static")
    test_app.include_router(status_router)
    test_app.include_router(webhook_router)
    test_app.include_router(dashboard_router)
    return test_app


async def test_status_endpoint_returns_json(app):
    with patch("api.routes.status.get_all_prices", return_value={}), \
         patch("api.routes.status.get_recent_alerts", return_value=[]):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/status")

    assert response.status_code == 200
    data = response.json()
    assert "prices" in data
    assert "recent_alerts" in data
    assert data["agent_status"] == "running"


async def test_webhook_ignores_non_command_messages(app):
    payload = {"message": {"chat": {"id": "123"}, "text": "hello"}}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/telegram/webhook", json=payload)

    assert response.status_code == 200
    assert response.json() == {"ok": True}


async def test_webhook_dispatches_command(app):
    payload = {"message": {"chat": {"id": "123"}, "text": "/help"}}
    with patch("api.routes.webhook.run_command", return_value={"response": "help text"}), \
         patch("api.routes.webhook._send_reply") as mock_reply, \
         patch("api.routes.webhook.get_all_prices", return_value={}):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/telegram/webhook", json=payload)

    assert response.status_code == 200
    mock_reply.assert_called_once_with("123", "help text")


async def test_webhook_rejects_invalid_secret(app):
    from core.config import clear_settings_cache
    import os
    os.environ["TELEGRAM_WEBHOOK_SECRET"] = "correct-secret"
    clear_settings_cache()
    try:
        payload = {"message": {"chat": {"id": "123"}, "text": "/help"}}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/telegram/webhook",
                json=payload,
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
            )
        assert response.status_code == 200
        assert response.json() == {"ok": False}
    finally:
        del os.environ["TELEGRAM_WEBHOOK_SECRET"]
        clear_settings_cache()


async def test_webhook_check_triggers_scheduled_run(app):
    payload = {"message": {"chat": {"id": "123"}, "text": "/check"}}
    with patch("api.routes.webhook.run_scheduled_check"), \
         patch("api.routes.webhook._send_reply") as mock_reply, \
         patch("api.routes.webhook.get_all_prices", return_value={}), \
         patch("api.routes.webhook.get_tracked_stocks", return_value=["POWERINDIA.NS"]), \
         patch("asyncio.to_thread", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/telegram/webhook", json=payload)

    assert response.status_code == 200
    mock_reply.assert_called_once()
    reply_text = mock_reply.call_args[0][1]
    assert "check" in reply_text.lower() or "immediate" in reply_text.lower()
