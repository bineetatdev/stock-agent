import requests
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from api.routes.status import router as status_router
from api.routes.webhook import router as webhook_router
from api.routes.dashboard import router as dashboard_router
from core.database import init_db, init_tracked_stocks
from core.config import get_settings


def _register_webhook() -> None:
    settings = get_settings()
    if not settings.webhook_url:
        print("[App] WEBHOOK_URL not set, skipping webhook registration.")
        return
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook"
    try:
        payload: dict = {"url": settings.webhook_url}
        if settings.telegram_webhook_secret:
            payload["secret_token"] = settings.telegram_webhook_secret
        resp = requests.post(url, json=payload, timeout=10)
        print(f"[App] Telegram webhook: {resp.json()}")
    except Exception as exc:
        print(f"[App] Webhook registration failed: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    init_tracked_stocks(get_settings().stock_list)
    _register_webhook()
    from core.scheduler import start_scheduler
    start_scheduler()
    yield
    from core.scheduler import stop_scheduler
    stop_scheduler()


def create_app() -> FastAPI:
    app = FastAPI(title="Stock Agent", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory="static"), name="static")
    app.include_router(status_router)
    app.include_router(webhook_router)
    app.include_router(dashboard_router)
    return app


app = create_app()
