from fastapi import APIRouter
from core.database import get_all_prices, get_recent_alerts

router = APIRouter()


@router.get("/api/status")
def get_status():
    return {
        "prices": get_all_prices(),
        "recent_alerts": get_recent_alerts(limit=20),
        "agent_status": "running",
    }


@router.get("/api/alerts")
def get_alerts(limit: int = 50):
    return get_recent_alerts(limit=limit)
