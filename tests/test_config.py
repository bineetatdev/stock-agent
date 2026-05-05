import os
import pytest
from unittest.mock import patch


def test_stock_list_parsing():
    env = {
        "GROQ_API_KEY": "test-key",
        "TELEGRAM_BOT_TOKEN": "test-token",
        "TELEGRAM_CHAT_ID": "123",
        "STOCKS": "POWERINDIA.NS,INDIGO.NS",
    }
    with patch.dict(os.environ, env, clear=True):
        from core.config import Settings
        s = Settings()
        assert s.stock_list == ["POWERINDIA.NS", "INDIGO.NS"]


def test_threshold_conversion():
    env = {
        "GROQ_API_KEY": "test-key",
        "TELEGRAM_BOT_TOKEN": "test-token",
        "TELEGRAM_CHAT_ID": "123",
        "PRICE_THRESHOLD_PCT": "2.5",
    }
    with patch.dict(os.environ, env, clear=True):
        from core.config import Settings
        s = Settings()
        assert s.threshold == 0.025
