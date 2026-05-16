# Ready-to-use file templates for Python Telegram bot Docker dev setup

## Dockerfile

```dockerfile
# ── Stage 1: deps ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS deps
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Stage 2: runtime ───────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime
WORKDIR /app

RUN addgroup --system bot && adduser --system --ingroup bot bot

COPY --from=deps /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

COPY --chown=bot:bot . .

USER bot

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "import bot.config" || exit 1

CMD ["python", "-m", "bot.main"]
```

---

## docker-compose.yml (SQLite variant — simplest)

```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./data:/app/data
```

---

## docker-compose.yml (Postgres variant)

```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./data:/app/data
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-finance}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-secret}
      POSTGRES_DB: ${POSTGRES_DB:-finance_db}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-finance}"]
      interval: 5s
      timeout: 5s
      retries: 5

volumes:
  pgdata:
```

---

## docker-compose.override.yml

```yaml
services:
  bot:
    build:
      context: .
      target: deps
    volumes:
      - .:/app
      - /app/data
    command: >
      python -m watchfiles --filter python "python -m bot.main" .
    environment:
      - LOG_LEVEL=DEBUG
```

---

## .env.example

```dotenv
# Telegram
BOT_TOKEN=your_bot_token_here

# Database
DATABASE_URL=sqlite:///data/finance.db

# Postgres (optional, uncomment + add db service)
# DATABASE_URL=postgresql://finance:secret@db:5432/finance_db
# POSTGRES_USER=finance
# POSTGRES_PASSWORD=secret
# POSTGRES_DB=finance_db

# App
LOG_LEVEL=INFO
```

---

## .dockerignore

```
__pycache__/
*.pyc
*.pyo
.env
*.env.*
!.env.example
.git/
.gitignore
tests/
*.db
data/
.pytest_cache/
.mypy_cache/
*.log
```

---

## scripts/dev.sh

```bash
#!/usr/bin/env bash
set -e

CMD=${1:-up}

case "$CMD" in
  up)
    [ -f .env ] || (echo "⚠ .env not found. Copy .env.example → .env and fill BOT_TOKEN." && exit 1)
    docker compose up --build
    ;;
  stop)
    docker compose down
    ;;
  logs)
    docker compose logs -f bot
    ;;
  rebuild)
    docker compose build --no-cache && docker compose up
    ;;
  *)
    echo "Usage: ./scripts/dev.sh [up|stop|logs|rebuild]"
    exit 1
    ;;
esac
```
