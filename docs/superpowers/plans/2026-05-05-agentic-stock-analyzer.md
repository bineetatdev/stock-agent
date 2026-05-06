# Agentic Stock Analyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate `monitor.py` into a LangGraph multi-agent system with Groq reasoning, FastAPI dashboard, Telegram bot commands, and Docker deployment on Hostinger port 8080.

**Architecture:** A LangGraph `StateGraph` with a supervisor that routes to FetcherAgent → NewsAgent → AnalysisAgent → AlertAgent on scheduled runs, and to CommandAgent for Telegram bot commands. FastAPI serves the dashboard and Telegram webhook; APScheduler triggers the graph every 15 minutes during NSE market hours (9:15–15:30 IST, Mon–Fri).

**Tech Stack:** Python 3.13, LangGraph, LangChain-Groq (llama-3.3-70b-versatile), FastAPI, APScheduler, SQLite, yfinance, Docker + docker-compose

---

### Task 1: Project scaffold, config, and test harness

**Files:**
- Create: `.gitignore`
- Create: `requirements.txt` (replaces existing)
- Create: `.env.example`
- Create: `pytest.ini`
- Create: `core/__init__.py`
- Create: `core/config.py`
- Create: `tests/__init__.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Initialize git and directory structure**

```bash
git init
mkdir -p agents api/routes core static tests data
touch agents/__init__.py api/__init__.py api/routes/__init__.py core/__init__.py tests/__init__.py
```

- [ ] **Step 2: Write `.gitignore`**

```
.env
.venv/
__pycache__/
*.pyc
data/
.pytest_cache/
*.egg-info/
dist/
```

- [ ] **Step 3: Write `requirements.txt`**

```
langgraph>=0.2.0
langchain-groq>=0.2.0
langchain-core>=0.3.0
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
apscheduler>=3.10.0
pydantic-settings>=2.0.0
yfinance>=0.2.0
requests>=2.31.0
pytz>=2024.1
httpx>=0.27.0
pytest>=8.0.0
pytest-asyncio>=0.23.0
```

- [ ] **Step 4: Install dependencies**

```bash
.venv/bin/pip install -r requirements.txt
```

Expected: all packages install with no errors.

- [ ] **Step 5: Write `.env.example`**

```env
GROQ_API_KEY=your_groq_api_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here
STOCKS=POWERINDIA.NS,INDIGO.NS,GMRINFRA.NS,NBCC.NS
PRICE_THRESHOLD_PCT=1.0
CHECK_INTERVAL_MINUTES=15
WEBHOOK_URL=https://your-vm-ip:8080/telegram/webhook
```

- [ ] **Step 6: Write `pytest.ini`**

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **Step 7: Write `core/config.py`**

```python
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

    @property
    def stock_list(self) -> list[str]:
        return [s.strip() for s in self.stocks.split(",")]

    @property
    def threshold(self) -> float:
        return self.price_threshold_pct / 100

    model_config = {"env_file": ".env"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 8: Write `tests/test_config.py`**

```python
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
```

- [ ] **Step 9: Run tests**

```bash
.venv/bin/pytest tests/test_config.py -v
```

Expected: 2 tests PASS.

- [ ] **Step 10: Commit**

```bash
git add .gitignore requirements.txt .env.example pytest.ini core/ tests/
git commit -m "feat: project scaffold with core config"
```

---

### Task 2: Database layer

**Files:**
- Create: `core/database.py`
- Create: `tests/test_database.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_database.py
import pytest
from unittest.mock import patch
from pathlib import Path


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    import core.database as db_module
    monkeypatch.setattr(db_module, "DB_PATH", tmp_path / "test.db")
    db_module.init_db()
    return db_module


def test_save_and_get_alert(tmp_db):
    tmp_db.save_alert(
        symbol="POWERINDIA.NS",
        name="Hitachi Energy",
        price=8420.0,
        prev_price=8320.0,
        pct_change=1.2,
        analysis="Strong upward move. VERDICT: ALERT",
    )
    alerts = tmp_db.get_recent_alerts(limit=10)
    assert len(alerts) == 1
    assert alerts[0]["symbol"] == "POWERINDIA.NS"
    assert alerts[0]["price"] == 8420.0


def test_upsert_and_get_prices(tmp_db):
    tmp_db.upsert_price(
        symbol="INDIGO.NS",
        price=4210.0,
        prev_price=4190.0,
        open_price=4200.0,
        alert_count=0,
    )
    prices = tmp_db.get_all_prices()
    assert "INDIGO.NS" in prices
    assert prices["INDIGO.NS"]["price"] == 4210.0


def test_upsert_preserves_open_price(tmp_db):
    tmp_db.upsert_price(symbol="NBCC.NS", price=148.0, prev_price=None, open_price=145.0, alert_count=0)
    tmp_db.upsert_price(symbol="NBCC.NS", price=150.0, prev_price=148.0, open_price=999.0, alert_count=1)
    prices = tmp_db.get_all_prices()
    assert prices["NBCC.NS"]["open_price"] == 145.0


def test_reset_daily_stats(tmp_db):
    tmp_db.upsert_price(symbol="GMRINFRA.NS", price=92.0, prev_price=None, open_price=90.0, alert_count=3)
    tmp_db.reset_daily_stats()
    prices = tmp_db.get_all_prices()
    assert prices["GMRINFRA.NS"]["open_price"] is None
    assert prices["GMRINFRA.NS"]["alert_count"] == 0
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_database.py -v
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError`.

- [ ] **Step 3: Write `core/database.py`**

```python
import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path("data/stock_agent.db")


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS alerts (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol       TEXT NOT NULL,
                name         TEXT NOT NULL,
                price        REAL NOT NULL,
                prev_price   REAL,
                pct_change   REAL,
                analysis     TEXT,
                triggered_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS prices (
                symbol          TEXT PRIMARY KEY,
                price           REAL,
                prev_price      REAL,
                open_price      REAL,
                alert_count     INTEGER DEFAULT 0,
                last_checked_at DATETIME
            );
        """)


def save_alert(
    symbol: str,
    name: str,
    price: float,
    prev_price: float | None,
    pct_change: float | None,
    analysis: str | None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO alerts (symbol, name, price, prev_price, pct_change, analysis)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (symbol, name, price, prev_price, pct_change, analysis),
        )


def upsert_price(
    symbol: str,
    price: float,
    prev_price: float | None,
    open_price: float | None,
    alert_count: int,
) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO prices (symbol, price, prev_price, open_price, alert_count, last_checked_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(symbol) DO UPDATE SET
                   price=excluded.price,
                   prev_price=excluded.prev_price,
                   open_price=COALESCE(prices.open_price, excluded.open_price),
                   alert_count=excluded.alert_count,
                   last_checked_at=excluded.last_checked_at""",
            (symbol, price, prev_price, open_price, alert_count, now),
        )


def get_recent_alerts(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY triggered_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_prices() -> dict[str, dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM prices").fetchall()
    return {r["symbol"]: dict(r) for r in rows}


def reset_daily_stats() -> None:
    with get_connection() as conn:
        conn.execute("UPDATE prices SET open_price = NULL, alert_count = 0")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_database.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add core/database.py tests/test_database.py
git commit -m "feat: SQLite database layer with alerts and prices tables"
```

---

### Task 3: AgentState + FetcherAgent

**Files:**
- Create: `agents/state.py`
- Create: `agents/fetcher.py`
- Create: `tests/conftest.py`
- Create: `tests/test_fetcher.py`

- [ ] **Step 1: Write `agents/state.py`**

```python
from typing import TypedDict


class AgentState(TypedDict):
    stocks: list[str]
    prices: dict[str, dict]       # {symbol: {price, prev_price, pct_change, name}}
    news: dict[str, list[str]]    # {symbol: [headline, ...]}
    analysis: dict[str, str]      # {symbol: full LLM response}
    alerts_sent: list[str]        # symbols for which alerts were sent this run
    command: str | None           # e.g. "/status" or "/add POWERINDIA.NS"
    command_chat_id: str | None   # Telegram chat_id to reply to
    response: str | None          # CommandAgent reply text
    triggered_by: str             # "scheduler" | "command" | "manual"
```

- [ ] **Step 2: Write `tests/conftest.py`**

```python
import os
os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-bot-token")
os.environ.setdefault("TELEGRAM_CHAT_ID", "123456")

from agents.state import AgentState


def make_state(**overrides) -> AgentState:
    base: AgentState = {
        "stocks": ["POWERINDIA.NS"],
        "prices": {},
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": None,
        "command_chat_id": None,
        "response": None,
        "triggered_by": "scheduler",
    }
    base.update(overrides)
    return base
```

- [ ] **Step 3: Write failing test**

```python
# tests/test_fetcher.py
from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_fetcher_populates_prices():
    mock_ticker = MagicMock()
    mock_ticker.fast_info.last_price = 8420.0

    with patch("agents.fetcher.yf.Ticker", return_value=mock_ticker):
        from agents.fetcher import fetcher_node
        result = fetcher_node(make_state())

    assert "POWERINDIA.NS" in result["prices"]
    assert result["prices"]["POWERINDIA.NS"]["price"] == 8420.0


def test_fetcher_calculates_pct_change():
    mock_ticker = MagicMock()
    mock_ticker.fast_info.last_price = 8420.0

    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8320.0, "prev_price": None, "pct_change": 0.0, "name": "Hitachi Energy"}
    })

    with patch("agents.fetcher.yf.Ticker", return_value=mock_ticker):
        from agents.fetcher import fetcher_node
        result = fetcher_node(state)

    pct = result["prices"]["POWERINDIA.NS"]["pct_change"]
    assert abs(pct - 1.2) < 0.01


def test_fetcher_handles_yfinance_error():
    with patch("agents.fetcher.yf.Ticker", side_effect=Exception("network error")):
        from agents.fetcher import fetcher_node
        result = fetcher_node(make_state())

    assert result["prices"] == {}
```

- [ ] **Step 4: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_fetcher.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 5: Write `agents/fetcher.py`**

```python
import time
import yfinance as yf
from agents.state import AgentState

STOCK_NAMES: dict[str, str] = {
    "POWERINDIA.NS": "Hitachi Energy",
    "INDIGO.NS": "IndiGo",
    "GMRINFRA.NS": "GMR Infra",
    "NBCC.NS": "NBCC",
}


def get_display_name(symbol: str) -> str:
    return STOCK_NAMES.get(symbol, symbol.replace(".NS", "").replace(".BO", ""))


def fetcher_node(state: AgentState) -> dict:
    prev_prices = state.get("prices", {})
    new_prices: dict[str, dict] = {}

    for symbol in state["stocks"]:
        try:
            ticker = yf.Ticker(symbol)
            price: float = ticker.fast_info.last_price
            time.sleep(1)
        except Exception as exc:
            print(f"[FetcherAgent] Error fetching {symbol}: {exc}")
            continue

        prev = prev_prices.get(symbol, {}).get("price")
        pct_change = ((price - prev) / prev * 100) if prev else 0.0

        new_prices[symbol] = {
            "price": price,
            "prev_price": prev,
            "pct_change": pct_change,
            "name": get_display_name(symbol),
        }

    return {"prices": new_prices}
```

- [ ] **Step 6: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_fetcher.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add agents/state.py agents/fetcher.py tests/conftest.py tests/test_fetcher.py
git commit -m "feat: AgentState and FetcherAgent with yfinance price pull"
```

---

### Task 4: NewsAgent

**Files:**
- Create: `agents/news.py`
- Create: `tests/test_news.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_news.py
from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_news_agent_fetches_headlines_for_significant_movers():
    mock_ticker = MagicMock()
    mock_ticker.news = [
        {"content": {"title": "Hitachi wins large grid order"}},
        {"content": {"title": "Power sector outlook positive"}},
    ]

    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}
    })

    with patch("agents.news.yf.Ticker", return_value=mock_ticker):
        from agents.news import news_node
        result = news_node(state)

    assert "POWERINDIA.NS" in result["news"]
    assert "Hitachi wins large grid order" in result["news"]["POWERINDIA.NS"]


def test_news_agent_skips_small_movers():
    state = make_state(prices={
        "INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}
    })

    from agents.news import news_node
    result = news_node(state)

    assert "INDIGO.NS" not in result["news"]


def test_news_agent_handles_missing_title_field():
    mock_ticker = MagicMock()
    mock_ticker.news = [{"no_content_key": {}}]

    state = make_state(prices={
        "POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.5, "name": "Hitachi Energy"}
    })

    with patch("agents.news.yf.Ticker", return_value=mock_ticker):
        from agents.news import news_node
        result = news_node(state)

    assert result["news"].get("POWERINDIA.NS", []) == []
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_news.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write `agents/news.py`**

```python
import yfinance as yf
from agents.state import AgentState
from core.config import get_settings


def news_node(state: AgentState) -> dict:
    settings = get_settings()
    threshold_pct = settings.price_threshold_pct
    news: dict[str, list[str]] = {}

    for symbol, data in state["prices"].items():
        if abs(data.get("pct_change", 0)) < threshold_pct:
            continue
        try:
            ticker = yf.Ticker(symbol)
            articles = ticker.news[:5]
            headlines = []
            for article in articles:
                title = (
                    article.get("content", {}).get("title")
                    or article.get("title", "")
                )
                if title:
                    headlines.append(title)
            if headlines:
                news[symbol] = headlines
        except Exception as exc:
            print(f"[NewsAgent] Error fetching news for {symbol}: {exc}")

    return {"news": news}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_news.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add agents/news.py tests/test_news.py
git commit -m "feat: NewsAgent fetches headlines for significant movers"
```

---

### Task 5: AnalysisAgent (Groq)

**Files:**
- Create: `agents/analyzer.py`
- Create: `tests/test_analyzer.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_analyzer.py
from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def test_analyzer_returns_alert_verdict():
    mock_llm = MagicMock()
    mock_llm.invoke.return_value.content = (
        "Hitachi Energy surged on strong order inflow. Move appears fundamental. VERDICT: ALERT"
    )

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={"POWERINDIA.NS": ["Hitachi wins large grid order"]},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    assert "POWERINDIA.NS" in result["analysis"]
    assert "VERDICT: ALERT" in result["analysis"]["POWERINDIA.NS"]


def test_analyzer_skips_symbols_below_threshold():
    mock_llm = MagicMock()

    state = make_state(
        prices={"INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}},
        news={},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    mock_llm.invoke.assert_not_called()
    assert result["analysis"] == {}


def test_analyzer_falls_back_on_groq_error():
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = Exception("rate limit")

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={},
    )

    with patch("agents.analyzer.ChatGroq", return_value=mock_llm):
        from agents.analyzer import analyzer_node
        result = analyzer_node(state)

    assert "VERDICT: ALERT" in result["analysis"]["POWERINDIA.NS"]
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_analyzer.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write `agents/analyzer.py`**

```python
from langchain_groq import ChatGroq
from agents.state import AgentState
from core.config import get_settings

_PROMPT = (
    "{name} ({symbol}) moved {pct:+.2f}% in the last 15 minutes. "
    "Recent news: {news}. "
    "Is this move significant or noise? "
    "Provide a 2-sentence analysis and end with exactly: VERDICT: ALERT or VERDICT: IGNORE."
)


def analyzer_node(state: AgentState) -> dict:
    settings = get_settings()
    threshold_pct = settings.price_threshold_pct
    analysis: dict[str, str] = {}

    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        groq_api_key=settings.groq_api_key,
        temperature=0.2,
    )

    for symbol, data in state["prices"].items():
        if abs(data.get("pct_change", 0)) < threshold_pct:
            continue

        headlines = state["news"].get(symbol, [])
        news_str = "; ".join(headlines[:3]) if headlines else "No recent news found."

        prompt = _PROMPT.format(
            name=data["name"],
            symbol=symbol,
            pct=data["pct_change"],
            news=news_str,
        )

        try:
            response = llm.invoke(prompt)
            analysis[symbol] = response.content
        except Exception as exc:
            print(f"[AnalysisAgent] Groq error for {symbol}: {exc}")
            analysis[symbol] = f"Analysis unavailable due to error. VERDICT: ALERT"

    return {"analysis": analysis}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_analyzer.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add agents/analyzer.py tests/test_analyzer.py
git commit -m "feat: AnalysisAgent with Groq llama-3.3-70b ALERT/IGNORE verdict"
```

---

### Task 6: AlertAgent

**Files:**
- Create: `agents/alert.py`
- Create: `tests/test_alert.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_alert.py
from unittest.mock import patch, MagicMock, call
from tests.conftest import make_state


def test_alert_agent_sends_telegram_for_alert_verdict():
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        news={"POWERINDIA.NS": ["Hitachi wins large grid order"]},
        analysis={"POWERINDIA.NS": "Strong move on fundamentals. VERDICT: ALERT"},
    )

    with patch("agents.alert.requests.post", return_value=mock_resp) as mock_post, \
         patch("agents.alert.save_alert") as mock_save:
        from agents.alert import alert_node
        result = alert_node(state)

    mock_post.assert_called_once()
    mock_save.assert_called_once()
    assert "POWERINDIA.NS" in result["alerts_sent"]


def test_alert_agent_skips_ignore_verdict():
    state = make_state(
        prices={"INDIGO.NS": {"price": 4210.0, "prev_price": 4190.0, "pct_change": 1.1, "name": "IndiGo"}},
        analysis={"INDIGO.NS": "Minor fluctuation, likely noise. VERDICT: IGNORE"},
    )

    with patch("agents.alert.requests.post") as mock_post:
        from agents.alert import alert_node
        result = alert_node(state)

    mock_post.assert_not_called()
    assert result["alerts_sent"] == []


def test_alert_message_contains_stock_name_and_price():
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    state = make_state(
        prices={"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}},
        analysis={"POWERINDIA.NS": "Strong move. VERDICT: ALERT"},
    )

    with patch("agents.alert.requests.post", return_value=mock_resp) as mock_post, \
         patch("agents.alert.save_alert"):
        from agents.alert import alert_node
        alert_node(state)

    message_text = mock_post.call_args.kwargs["data"]["text"]
    assert "Hitachi Energy" in message_text
    assert "8,420" in message_text
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_alert.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write `agents/alert.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_alert.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add agents/alert.py tests/test_alert.py
git commit -m "feat: AlertAgent sends Telegram messages for ALERT verdicts"
```

---

### Task 7: CommandAgent

**Files:**
- Create: `agents/command.py`
- Create: `tests/test_command.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_command.py
from unittest.mock import patch, MagicMock
from tests.conftest import make_state


def cmd_state(text: str, **kwargs):
    return make_state(command=text, command_chat_id="123", triggered_by="command", **kwargs)


def test_help_command_lists_all_commands():
    from agents.command import command_node
    result = command_node(cmd_state("/help"))
    assert "/status" in result["response"]
    assert "/summary" in result["response"]
    assert "/check" in result["response"]


def test_status_command_returns_prices():
    state = cmd_state("/status", prices={
        "POWERINDIA.NS": {"price": 8420.0, "pct_change": 1.2, "name": "Hitachi Energy", "prev_price": 8320.0}
    })
    from agents.command import command_node
    result = command_node(state)
    assert "Hitachi Energy" in result["response"]
    assert "8,420" in result["response"]


def test_add_command_returns_confirmation_with_symbol():
    from agents.command import command_node
    result = command_node(cmd_state("/add SBIN.NS"))
    assert "SBIN.NS" in result["response"]


def test_remove_command_returns_confirmation_with_symbol():
    from agents.command import command_node
    result = command_node(cmd_state("/remove INDIGO.NS"))
    assert "INDIGO.NS" in result["response"]


def test_unknown_command_returns_help_hint():
    from agents.command import command_node
    result = command_node(cmd_state("/unknown"))
    assert "/help" in result["response"]


def test_check_command_sets_triggered_by():
    from agents.command import command_node
    result = command_node(cmd_state("/check"))
    assert "check" in result["response"].lower() or "trigger" in result["response"].lower()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_command.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write `agents/command.py`**

```python
from datetime import datetime
import pytz
from agents.state import AgentState
from core.database import get_recent_alerts, get_all_prices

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
        return {"response": f"✅ To add <code>{arg}</code>, update STOCKS in your .env and restart the agent."}

    if cmd == "/remove" and arg:
        return {"response": f"✅ To remove <code>{arg}</code>, update STOCKS in your .env and restart the agent."}

    if cmd == "/check":
        return {"response": "⏳ Triggering an immediate check — you'll receive alerts if anything significant is found."}

    return {"response": f"Unknown command: <code>{raw}</code>\n\nType /help for available commands."}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_command.py -v
```

Expected: 6 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add agents/command.py tests/test_command.py
git commit -m "feat: CommandAgent handles /status /summary /check /add /remove /help"
```

---

### Task 8: SupervisorAgent (LangGraph graph)

**Files:**
- Create: `agents/supervisor.py`
- Create: `tests/test_supervisor.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_supervisor.py
from unittest.mock import patch


def _node(return_val: dict):
    def node(state):
        return return_val
    return node


def test_scheduled_run_routes_through_full_pipeline():
    with patch("agents.supervisor.fetcher_node", _node({"prices": {"POWERINDIA.NS": {"price": 8420.0, "prev_price": 8320.0, "pct_change": 1.2, "name": "Hitachi Energy"}}})), \
         patch("agents.supervisor.news_node", _node({"news": {"POWERINDIA.NS": ["Grid order win"]}})), \
         patch("agents.supervisor.analyzer_node", _node({"analysis": {"POWERINDIA.NS": "Strong move. VERDICT: ALERT"}})), \
         patch("agents.supervisor.alert_node", _node({"alerts_sent": ["POWERINDIA.NS"]})):
        from agents.supervisor import run_scheduled_check
        result = run_scheduled_check(stocks=["POWERINDIA.NS"], prev_prices={})

    assert result["alerts_sent"] == ["POWERINDIA.NS"]


def test_scheduled_run_stops_after_fetcher_when_no_significant_move():
    with patch("agents.supervisor.fetcher_node", _node({"prices": {"INDIGO.NS": {"price": 4210.0, "prev_price": 4200.0, "pct_change": 0.2, "name": "IndiGo"}}})), \
         patch("agents.supervisor.news_node", _node({"news": {}})) as mock_news, \
         patch("agents.supervisor.alert_node", _node({"alerts_sent": []})) as mock_alert:
        from agents.supervisor import run_scheduled_check
        result = run_scheduled_check(stocks=["INDIGO.NS"], prev_prices={})

    mock_news.assert_not_called()
    mock_alert.assert_not_called()
    assert result["alerts_sent"] == []


def test_command_run_invokes_command_node():
    with patch("agents.supervisor.command_node", _node({"response": "Current prices: ..."})):
        from agents.supervisor import run_command
        result = run_command(command="/status", chat_id="123", current_prices={})

    assert result["response"] == "Current prices: ..."
```

- [ ] **Step 2: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_supervisor.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write `agents/supervisor.py`**

```python
from langgraph.graph import StateGraph, END
from agents.state import AgentState
from agents.fetcher import fetcher_node
from agents.news import news_node
from agents.analyzer import analyzer_node
from agents.alert import alert_node
from agents.command import command_node
from core.config import get_settings


def _route_after_fetcher(state: AgentState) -> str:
    threshold_pct = get_settings().price_threshold_pct
    for data in state["prices"].values():
        if abs(data.get("pct_change", 0)) >= threshold_pct:
            return "news"
    return END


def _route_after_analyzer(state: AgentState) -> str:
    for text in state["analysis"].values():
        if "VERDICT: ALERT" in text:
            return "alert"
    return END


def _build_scheduled_graph():
    graph = StateGraph(AgentState)
    graph.add_node("fetcher", fetcher_node)
    graph.add_node("news", news_node)
    graph.add_node("analyzer", analyzer_node)
    graph.add_node("alert", alert_node)
    graph.set_entry_point("fetcher")
    graph.add_conditional_edges("fetcher", _route_after_fetcher, {"news": "news", END: END})
    graph.add_edge("news", "analyzer")
    graph.add_conditional_edges("analyzer", _route_after_analyzer, {"alert": "alert", END: END})
    graph.add_edge("alert", END)
    return graph.compile()


def _build_command_graph():
    graph = StateGraph(AgentState)
    graph.add_node("command", command_node)
    graph.set_entry_point("command")
    graph.add_edge("command", END)
    return graph.compile()


_scheduled_graph = _build_scheduled_graph()
_command_graph = _build_command_graph()


def run_scheduled_check(stocks: list[str], prev_prices: dict) -> dict:
    initial: AgentState = {
        "stocks": stocks,
        "prices": prev_prices,
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": None,
        "command_chat_id": None,
        "response": None,
        "triggered_by": "scheduler",
    }
    return _scheduled_graph.invoke(initial)


def run_command(command: str, chat_id: str, current_prices: dict) -> dict:
    initial: AgentState = {
        "stocks": get_settings().stock_list,
        "prices": current_prices,
        "news": {},
        "analysis": {},
        "alerts_sent": [],
        "command": command,
        "command_chat_id": chat_id,
        "response": None,
        "triggered_by": "command",
    }
    return _command_graph.invoke(initial)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
.venv/bin/pytest tests/test_supervisor.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 5: Run all tests so far**

```bash
.venv/bin/pytest tests/ -v
```

Expected: All tests PASS.

- [ ] **Step 6: Commit**

```bash
git add agents/supervisor.py tests/test_supervisor.py
git commit -m "feat: LangGraph supervisor with conditional routing between agents"
```

---

### Task 9: FastAPI app + routes

**Files:**
- Create: `api/routes/status.py`
- Create: `api/routes/webhook.py`
- Create: `api/routes/dashboard.py`
- Create: `api/app.py`
- Create: `tests/test_api.py`

- [ ] **Step 1: Write `api/routes/status.py`**

```python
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
```

- [ ] **Step 2: Write `api/routes/webhook.py`**

```python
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
```

- [ ] **Step 3: Write `api/routes/dashboard.py`**

```python
import os
from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()


@router.get("/dashboard")
def dashboard():
    return FileResponse(os.path.join("static", "dashboard.html"))
```

- [ ] **Step 4: Write `api/app.py`**

```python
import requests
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from api.routes.status import router as status_router
from api.routes.webhook import router as webhook_router
from api.routes.dashboard import router as dashboard_router
from core.database import init_db
from core.config import get_settings


def _register_webhook() -> None:
    settings = get_settings()
    if not settings.webhook_url:
        print("[App] WEBHOOK_URL not set, skipping webhook registration.")
        return
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook"
    try:
        resp = requests.post(url, json={"url": settings.webhook_url}, timeout=10)
        print(f"[App] Telegram webhook: {resp.json()}")
    except Exception as exc:
        print(f"[App] Webhook registration failed: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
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
```

- [ ] **Step 5: Write failing test**

```python
# tests/test_api.py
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
```

- [ ] **Step 6: Run test to verify it fails**

```bash
.venv/bin/pytest tests/test_api.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 7: Run tests after implementation**

```bash
.venv/bin/pytest tests/test_api.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 8: Commit**

```bash
git add api/ tests/test_api.py
git commit -m "feat: FastAPI app with /api/status, /telegram/webhook, /dashboard routes"
```

---

### Task 10: APScheduler + market hours + DB sync

**Files:**
- Create: `core/scheduler.py`

- [ ] **Step 1: Write `core/scheduler.py`**

```python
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
    _scheduler.add_job(_scheduled_check, "interval", minutes=settings.check_interval_minutes, id="stock_check")
    _scheduler.add_job(_morning_reset, "cron", hour=9, minute=0, id="morning_reset")
    _scheduler.start()
    print(f"[Scheduler] Started — checking every {settings.check_interval_minutes} min.")


def stop_scheduler() -> None:
    if _scheduler.running:
        _scheduler.shutdown()
        print("[Scheduler] Stopped.")
```

- [ ] **Step 2: Run all tests to confirm nothing is broken**

```bash
.venv/bin/pytest tests/ -v
```

Expected: All tests PASS.

- [ ] **Step 3: Commit**

```bash
git add core/scheduler.py
git commit -m "feat: APScheduler with market hours gate and morning stats reset"
```

---

### Task 11: Dashboard HTML

**Files:**
- Create: `static/dashboard.html`

- [ ] **Step 1: Write `static/dashboard.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Stock Agent Dashboard</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; padding: 24px; }
    h1 { font-size: 1.5rem; margin-bottom: 4px; }
    .meta { font-size: 0.85rem; color: #94a3b8; margin-bottom: 24px; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 0.75rem; font-weight: 600; background: #166534; color: #bbf7d0; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 32px; }
    th { text-align: left; padding: 10px 12px; background: #1e293b; font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.05em; }
    td { padding: 12px; border-bottom: 1px solid #1e293b; font-size: 0.9rem; }
    tr:hover td { background: #1e293b; }
    .up { color: #4ade80; }
    .down { color: #f87171; }
    .alert-item { padding: 10px 0; border-bottom: 1px solid #1e293b; font-size: 0.88rem; }
    .alert-time { color: #94a3b8; font-size: 0.8rem; }
    h2 { font-size: 1.1rem; margin-bottom: 12px; color: #cbd5e1; }
    .muted { color: #94a3b8; }
  </style>
</head>
<body>
  <h1>📊 Stock Agent Dashboard</h1>
  <div class="meta">
    Status: <span class="badge">Running</span>
    &nbsp;|&nbsp; Last updated: <span id="last-updated">—</span>
  </div>

  <h2>Live Prices</h2>
  <table>
    <thead>
      <tr><th>Stock</th><th>Price (₹)</th><th>Change</th><th>Last Analysis</th></tr>
    </thead>
    <tbody id="prices-body">
      <tr><td colspan="4" class="muted">Loading...</td></tr>
    </tbody>
  </table>

  <h2>Recent Alerts</h2>
  <div id="alerts-list"><p class="muted">Loading...</p></div>

  <script>
    async function refresh() {
      try {
        const res = await fetch('/api/status');
        const data = await res.json();
        document.getElementById('last-updated').textContent = new Date().toLocaleTimeString('en-IN');

        const tbody = document.getElementById('prices-body');
        const prices = data.prices || {};
        const entries = Object.entries(prices);
        if (!entries.length) {
          tbody.innerHTML = '<tr><td colspan="4" class="muted">No data yet — prices fetched during market hours (9:15–15:30 IST, Mon–Fri)</td></tr>';
        } else {
          tbody.innerHTML = entries.map(([symbol, d]) => {
            const pct = (d.pct_change || 0);
            const cls = pct >= 0 ? 'up' : 'down';
            const arrow = pct >= 0 ? '📈' : '📉';
            const pctStr = (pct >= 0 ? '+' : '') + pct.toFixed(2) + '%';
            const analysis = (d.analysis || '').split('VERDICT:')[0].trim().slice(0, 60);
            const price = (d.price || 0).toLocaleString('en-IN', {minimumFractionDigits: 2});
            return `<tr>
              <td><b>${d.name || symbol}</b><br><small class="muted">${symbol}</small></td>
              <td>₹${price}</td>
              <td class="${cls}">${arrow} ${pctStr}</td>
              <td class="muted" style="font-size:0.82rem">${analysis || '—'}</td>
            </tr>`;
          }).join('');
        }

        const alertsDiv = document.getElementById('alerts-list');
        const alerts = (data.recent_alerts || []).slice(0, 10);
        if (!alerts.length) {
          alertsDiv.innerHTML = '<p class="muted">No alerts today.</p>';
        } else {
          alertsDiv.innerHTML = alerts.map(a => {
            const pct = (a.pct_change || 0);
            const arrow = pct >= 0 ? '📈' : '📉';
            const snippet = (a.analysis || '').split('VERDICT:')[0].trim().slice(0, 80);
            return `<div class="alert-item">
              <span class="alert-time">${a.triggered_at || ''}</span><br>
              🚨 <b>${a.name}</b> ${arrow} ${(pct >= 0 ? '+' : '') + pct.toFixed(2)}%
              <span class="muted" style="font-size:0.82rem"> — ${snippet}</span>
            </div>`;
          }).join('');
        }
      } catch (e) {
        console.error('Refresh failed:', e);
      }
    }

    refresh();
    setInterval(refresh, 30000);
  </script>
</body>
</html>
```

- [ ] **Step 2: Verify dashboard loads via uvicorn**

```bash
.venv/bin/python -c "
import subprocess, time, urllib.request
p = subprocess.Popen(['.venv/bin/uvicorn', 'api.app:app', '--port', '8001'])
time.sleep(4)
try:
    r = urllib.request.urlopen('http://localhost:8001/dashboard')
    assert b'Stock Agent Dashboard' in r.read()
    print('Dashboard OK')
finally:
    p.terminate()
"
```

Expected: prints `Dashboard OK`.

- [ ] **Step 3: Commit**

```bash
git add static/dashboard.html
git commit -m "feat: dark-mode dashboard with auto-refresh every 30 seconds"
```

---

### Task 12: Dockerfile + docker-compose

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `.dockerignore`

- [ ] **Step 1: Write `Dockerfile`**

```dockerfile
FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data static

EXPOSE 8000

CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: Write `docker-compose.yml`**

```yaml
services:
  stock-agent:
    build: .
    restart: always
    ports:
      - "8080:8000"
    env_file: .env
    volumes:
      - ./data:/app/data
```

- [ ] **Step 3: Write `.dockerignore`**

```
.env
.venv/
__pycache__/
*.pyc
.pytest_cache/
data/
*.egg-info/
.git/
docs/
tests/
```

- [ ] **Step 4: Build Docker image**

```bash
docker build -t stock-agent:latest .
```

Expected: Build completes with exit code 0.

- [ ] **Step 5: Run container smoke test**

```bash
docker run --rm -d -p 8080:8000 \
  -e GROQ_API_KEY=test \
  -e TELEGRAM_BOT_TOKEN=test \
  -e TELEGRAM_CHAT_ID=123 \
  --name stock-agent-test stock-agent:latest

sleep 4
curl -s http://localhost:8080/api/status | python3 -m json.tool
docker stop stock-agent-test
```

Expected: JSON with `prices`, `recent_alerts`, `agent_status`.

- [ ] **Step 6: Commit**

```bash
git add Dockerfile docker-compose.yml .dockerignore
git commit -m "feat: Docker and docker-compose for Hostinger VM deployment on port 8080"
```

---

### Task 13: Final verification + deploy instructions

**Files:**
- Create: `DEPLOY.md`

- [ ] **Step 1: Run full test suite**

```bash
.venv/bin/pytest tests/ -v --tb=short
```

Expected: All tests PASS. Fix any failures before continuing.

- [ ] **Step 2: Write `DEPLOY.md`**

```markdown
# Deploying to Hostinger VM

## One-time VM setup

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin git
sudo usermod -aG docker $USER && newgrp docker
```

## Clone and configure

```bash
git clone <your-repo-url> stock-agent
cd stock-agent
cp .env.example .env
nano .env   # fill in GROQ_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, WEBHOOK_URL
```

## Start

```bash
docker compose up -d
docker compose logs -f
```

## Access

- Dashboard: `http://<your-vm-ip>:8080/dashboard`
- Status API: `http://<your-vm-ip>:8080/api/status`

## Update

```bash
git pull
docker compose up -d --build
```
```

- [ ] **Step 3: Final commit**

```bash
git add DEPLOY.md
git commit -m "docs: Hostinger VM deployment instructions"
```
