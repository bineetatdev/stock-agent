# Deployment Guide — Agentic Stock Analyzer

## Prerequisites

- Hostinger cloud VM running Ubuntu 22.04+
- Docker and docker-compose installed
- Domain/IP pointing to VM (for Telegram webhook HTTPS)
- Telegram bot token (from @BotFather)
- Groq API key (free tier at console.groq.com)

## One-Time VM Setup

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker $USER
newgrp docker
```

## Clone and Configure

```bash
git clone <your-repo-url> stock-agent
cd stock-agent
mkdir -p data
cp .env.example .env
nano .env   # fill in all values
```

`.env` values to fill in:

| Variable | Description |
|---|---|
| `GROQ_API_KEY` | Groq console API key |
| `TELEGRAM_BOT_TOKEN` | From @BotFather |
| `TELEGRAM_CHAT_ID` | Your Telegram chat/group ID |
| `STOCKS` | Comma-separated NSE symbols, e.g. `POWERINDIA.NS,INDIGO.NS` |
| `PRICE_THRESHOLD_PCT` | Movement % to trigger alert, default `1.0` |
| `CHECK_INTERVAL_MINUTES` | How often to poll, default `15` |
| `WEBHOOK_URL` | `https://<your-vm-ip-or-domain>:8080/telegram/webhook` |

## Start

```bash
docker compose up -d
```

Container starts on port 8080. Access the dashboard at `http://<vm-ip>:8080/dashboard`.

## Verify

```bash
# Check container is running
docker compose ps

# Check logs for errors
docker compose logs -f stock-agent

# Confirm API is responding
curl http://localhost:8080/api/status
```

Expected: JSON with `agent_status`, `prices`, `recent_alerts` keys.

## Telegram Webhook Registration

On startup, the app auto-registers the webhook at the URL in `WEBHOOK_URL`. To verify:

```bash
curl https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo
```

Expected: `"url"` matches your `WEBHOOK_URL`.

If webhook registration fails (e.g. no HTTPS), the bot falls back to no-op (no commands).
Set up Nginx + Let's Encrypt for HTTPS to enable full Telegram webhook support.

## Optional: Nginx + HTTPS (Recommended for Telegram)

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
sudo certbot --nginx -d <your-domain>
```

Nginx config (`/etc/nginx/sites-available/stock-agent`):

```nginx
server {
    listen 443 ssl;
    server_name <your-domain>;

    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Then update `.env`:
```
WEBHOOK_URL=https://<your-domain>/telegram/webhook
```

And restart:
```bash
docker compose restart
```

## Update

```bash
git pull
docker compose build
docker compose up -d
```

Data in `./data/` is preserved across rebuilds (mounted volume).

## Telegram Bot Commands

| Command | Description |
|---|---|
| `/status` | Current price and % change for all tracked stocks |
| `/summary` | Day open vs current, total alerts today |
| `/check` | Trigger an immediate out-of-schedule check |
| `/add SYMBOL` | Add a stock symbol to the tracking list |
| `/remove SYMBOL` | Remove a stock symbol from the tracking list |
| `/help` | List all available commands |

## Troubleshooting

**Container won't start:**
```bash
docker compose logs stock-agent
```
Check for missing `.env` values or port conflicts.

**Port 8080 already in use:**
Edit `docker-compose.yml`, change `"8080:8000"` to another port, then `docker compose up -d`.

**Groq rate limit errors:**
The analyzer falls back to `VERDICT: ALERT` on errors, so alerts still fire. Check logs for frequency.

**SQLite data loss after restart:**
Ensure `./data` directory exists on the VM and volume is mounted:
```yaml
volumes:
  - ./data:/app/data
```
