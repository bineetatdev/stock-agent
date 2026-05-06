# Production Deployment Design: Agentic Stock Analyzer

**Date:** 2026-05-05
**Status:** Approved

---

## Overview

Migrate the existing `monitor.py` polling script into a LangGraph-based multi-agent system deployed as a Docker container on a Hostinger cloud VM. The system uses a SupervisorAgent to orchestrate specialized sub-agents that fetch prices, research news, reason with Groq LLM, and send Telegram alerts. A FastAPI web dashboard and Telegram bot commands provide observability and control.

---

## Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────┐
│                   Docker Container                   │
│                                                      │
│  ┌──────────────┐      ┌───────────────────────────┐│
│  │  FastAPI App │      │   LangGraph Supervisor    ││
│  │              │      │                           ││
│  │  /dashboard  │─────▶│  SupervisorAgent          ││
│  │  /api/status │      │  ├── FetcherAgent          ││
│  │  Telegram    │      │  ├── NewsAgent             ││
│  │  Webhook     │─────▶│  ├── AnalysisAgent (Groq) ││
│  └──────────────┘      │  ├── AlertAgent            ││
│                        │  └── CommandAgent          ││
│  ┌──────────────┐      └───────────────────────────┘│
│  │  APScheduler │─────▶  runs every 15 min          │
│  └──────────────┘                                    │
│                                                      │
│  ┌──────────────┐  ┌──────────┐  ┌───────────────┐  │
│  │  SQLite DB   │  │  .env    │  │  Static HTML  │  │
│  │  (alerts,    │  │  secrets │  │  dashboard    │  │
│  │   prices)    │  └──────────┘  └───────────────┘  │
│  └──────────────┘                                    │
└─────────────────────────────────────────────────────┘
```

### Project Structure

```
stock-agent/
├── agents/
│   ├── supervisor.py      # LangGraph supervisor graph
│   ├── fetcher.py         # FetcherAgent — yfinance price pull
│   ├── news.py            # NewsAgent — web search for news
│   ├── analyzer.py        # AnalysisAgent — Groq LLM reasoning
│   ├── alert.py           # AlertAgent — Telegram formatter/sender
│   └── command.py         # CommandAgent — handles bot commands
├── api/
│   ├── app.py             # FastAPI app (dashboard + webhook)
│   └── routes/
│       ├── dashboard.py   # /dashboard HTML route
│       ├── status.py      # /api/status JSON route
│       └── webhook.py     # /telegram/webhook POST route
├── core/
│   ├── config.py          # Loads .env, exposes settings
│   ├── database.py        # SQLite models (alerts, prices)
│   └── scheduler.py       # APScheduler — triggers supervisor every 15 min
├── static/
│   └── dashboard.html     # Lightweight dashboard UI
├── .env                   # Secrets (never committed)
├── .env.example           # Template for secrets
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

### Technology Stack

| Concern | Choice | Reason |
|---|---|---|
| Agent framework | LangGraph | Supervisor pattern, stateful graphs |
| LLM | Groq (llama-3.3-70b) | Free tier, fast inference |
| Web framework | FastAPI | Async, lightweight |
| Scheduler | APScheduler | Works inside async FastAPI |
| Database | SQLite | Zero-config, sufficient for 4 stocks |
| Secrets | `.env` file | Simple, Docker-compatible |
| Container | Docker + docker-compose | Single command deployment |

---

## Agent Design

### LangGraph Shared State

```python
class AgentState(TypedDict):
    stocks: list[str]           # symbols to check
    prices: dict                # {symbol: {price, prev_price, pct_change}}
    news: dict                  # {symbol: [article titles]}
    analysis: dict              # {symbol: LLM reasoning string}
    alerts_to_send: list[str]   # formatted messages
    command: str | None         # Telegram command if triggered by user
    response: str | None        # reply to Telegram command
    triggered_by: str           # "scheduler" | "command" | "manual"
```

### Agent Responsibilities

| Agent | Input | Output | Tools |
|---|---|---|---|
| **FetcherAgent** | stock symbols | prices dict with % change | yfinance |
| **NewsAgent** | symbols with significant moves | news dict | `yfinance.news` (primary), `duckduckgo-search` (optional) |
| **AnalysisAgent** | prices + news | analysis dict (Groq reasoning) | Groq LLM |
| **AlertAgent** | analysis + prices | sends Telegram message | Telegram API |
| **CommandAgent** | Telegram `/command` | text response back to user | DB reads, supervisor |

### Supervisor Routing Logic

```
Scheduled run (every 15 min, market hours only):
  FetcherAgent
    → if any stock moved ≥ threshold: NewsAgent → AnalysisAgent → AlertAgent
    → else: log quiet check, done

Telegram command run:
  CommandAgent routes:
    /status   → current prices + last alert time
    /summary  → today's open vs current, alert count
    /add XXXX → add stock symbol to tracking list
    /remove X → remove stock from tracking list
    /check    → trigger immediate out-of-schedule check
    /help     → list all commands
```

### AnalysisAgent Groq Prompt

The LLM receives structured context and returns a judgment:

> "{name} ({symbol}) moved {pct}% in the last 15 minutes. Recent news: '{headline}'. Is this move significant or noise? Provide a 2-sentence analysis and end with exactly: VERDICT: ALERT or VERDICT: IGNORE."

If verdict is `ALERT` → AlertAgent fires. If `IGNORE` → silent log only.

---

## Web Dashboard

Single-page HTML served at `/dashboard`. Polls `/api/status` every 30 seconds via vanilla JS.

**Displays:**
- Agent status (Running/Stopped) and next scheduled check countdown
- Live price table: symbol, price, % change, last Groq analysis snippet
- Recent alerts list (last 24h) from SQLite

**API Endpoints:**
- `GET /dashboard` — HTML page
- `GET /api/status` — JSON: prices, agent state, recent alerts
- `GET /api/alerts?limit=50` — alert history
- `POST /telegram/webhook` — receives Telegram updates

---

## Telegram Bot Commands

Webhook registered on startup at `https://<VM-IP>:8080/telegram/webhook`.

| Command | Response |
|---|---|
| `/status` | Current price, % change, last analysis for all stocks |
| `/summary` | Day open vs current, total alerts today |
| `/add SYMBOL` | Add stock to tracking, confirm |
| `/remove SYMBOL` | Remove stock from tracking, confirm |
| `/check` | Trigger immediate check |
| `/help` | List all commands |

---

## Database Schema

```sql
CREATE TABLE alerts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol        TEXT NOT NULL,
    name          TEXT NOT NULL,
    price         REAL NOT NULL,
    prev_price    REAL,
    pct_change    REAL,
    analysis      TEXT,
    triggered_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE prices (
    symbol           TEXT PRIMARY KEY,
    price            REAL,
    prev_price       REAL,
    open_price       REAL,
    alert_count      INTEGER DEFAULT 0,
    last_checked_at  DATETIME
);
```

---

## Deployment

### docker-compose.yml

```yaml
services:
  stock-agent:
    build: .
    restart: always
    ports:
      - "8080:8000"       # VM port 8080 → container 8000
    env_file: .env
    volumes:
      - ./data:/app/data  # SQLite DB persists outside container
```

### .env Variables

```env
GROQ_API_KEY=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
STOCKS=POWERINDIA.NS,INDIGO.NS,GMRINFRA.NS,NBCC.NS
PRICE_THRESHOLD_PCT=1.0
CHECK_INTERVAL_MINUTES=15
WEBHOOK_URL=https://<your-vm-ip>:8080/telegram/webhook
```

### Hostinger VM Setup (one-time)

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
git clone <your-repo>
cd stock-agent
cp .env.example .env
# fill in .env with real credentials
docker compose up -d
```

### Optional: Nginx + HTTPS

Install nginx + certbot for SSL (required for Telegram webhooks over HTTPS):
- Nginx listens on 443, proxies to container port 8000
- Free SSL via Let's Encrypt

Without HTTPS, the system falls back to Telegram long-polling mode.

---

## Security Notes

- Telegram bot token and Groq API key must only live in `.env` (never committed)
- `.env` added to `.gitignore`
- `.env.example` committed as a template with placeholder values
- SQLite file stored in `./data/` volume, not inside the container image
