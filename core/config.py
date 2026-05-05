from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    groq_api_key: str
    telegram_bot_token: str
    telegram_chat_id: str
    stocks: str = "POWERINDIA.NS,INDIGO.NS,GMRINFRA.NS,NBCC.NS"
    price_threshold_pct: float = 1.0
    check_interval_minutes: int = 15
    webhook_url: str = ""
    telegram_webhook_secret: str = ""

    @property
    def stock_list(self) -> list[str]:
        return [s.strip() for s in self.stocks.split(",") if s.strip()]

    @property
    def threshold(self) -> float:
        return self.price_threshold_pct / 100

    model_config = {"env_file": ".env"}


@lru_cache
def get_settings() -> Settings:
    return Settings()

def clear_settings_cache() -> None:
    get_settings.cache_clear()
