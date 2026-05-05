from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime
import pytz
from core.config import get_settings
from core.database import get_all_prices, upsert_price, reset_daily_stats

IST = pytz.timezone("Asia/Kolkata")
_scheduler = AsyncIOScheduler(timezone=IST)


def is_market_open() -> bool:
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    open_t = now.replace(hour=9, minute=15, second=0, microsecond=0)
    close_t = now.replace(hour=15, minute=30, second=0, microsecond=0)
    return open_t <= now <= close_t


async def _scheduled_check() -> None:
    if not is_market_open():
        print(f"[Scheduler] Market closed at {datetime.now(IST).strftime('%H:%M IST')}, skipping.")
        return

    from agents.supervisor import run_scheduled_check
    settings = get_settings()
    prev_prices = get_all_prices()
    print(f"[Scheduler] Checking {settings.stock_list}")

    result = run_scheduled_check(stocks=settings.stock_list, prev_prices=prev_prices)

    for symbol, data in result["prices"].items():
        prev_alert_count = prev_prices.get(symbol, {}).get("alert_count", 0)
        added = 1 if symbol in result.get("alerts_sent", []) else 0
        upsert_price(
            symbol=symbol,
            price=data["price"],
            prev_price=data.get("prev_price"),
            open_price=data.get("price") if not prev_prices.get(symbol, {}).get("open_price") else None,
            alert_count=prev_alert_count + added,
        )


async def _morning_reset() -> None:
    reset_daily_stats()
    print("[Scheduler] Daily stats reset.")


def start_scheduler() -> None:
    settings = get_settings()
    _scheduler.add_job(_scheduled_check, "interval", minutes=settings.check_interval_minutes, id="stock_check", replace_existing=True)
    _scheduler.add_job(_morning_reset, "cron", hour=9, minute=0, id="morning_reset", replace_existing=True)
    _scheduler.start()
    print(f"[Scheduler] Started — checking every {settings.check_interval_minutes} min.")


def stop_scheduler() -> None:
    if _scheduler.running:
        _scheduler.shutdown()
        print("[Scheduler] Stopped.")
