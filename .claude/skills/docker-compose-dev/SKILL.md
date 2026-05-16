---
name: docker-compose-dev
description: >
  Optimize, generate, and manage docker-compose setups for local development of
  Python Telegram bots (or any Python service). Use this skill whenever the user
  mentions docker-compose, Dockerfile, container setup, local dev environment,
  "how to run with Docker", "docker build is slow", ".env in docker", hot-reload
  in container, or wants to spin up a bot + database locally. Also trigger when
  the user asks to "add Docker support", "containerize the bot", or "set up dev
  environment". Covers: fast builds (layer caching), small images (multi-stage),
  env var management (.env), SQLite vs Postgres toggle, hot-reload with watchfiles,
  and one-command dev startup.
---

# Docker-Compose Dev Skill

## Overview

This skill produces a ready-to-use local dev environment for a Python Telegram bot:

| File | Purpose |
|------|---------|
| `Dockerfile` | Multi-stage, cache-optimised, non-root |
| `docker-compose.yml` | Bot + optional Postgres, mounts source for hot-reload |
| `docker-compose.override.yml` | Dev-only overrides (hot-reload, debug port) |
| `.env.example` | All required vars documented, no secrets committed |
| `scripts/dev.sh` | One-command dev workflow |
| `.dockerignore` | Keep image lean |

---

## Step 1 — Read the project

Before generating files:
1. Check `AGENTS.md` for framework (aiogram vs telebot) and entrypoint (`bot/main.py`).
2. Check `requirements.txt` / `pyproject.toml` for dependencies.
3. Check if SQLite or Postgres is used — determines whether to add a `db` service.
4. Check `.env.example` if it exists — preserve existing var names.

---

## Step 2 — Generate files

### Dockerfile (multi-stage, optimised)

```dockerfile
# ── Stage 1: deps (cached as long as requirements.txt doesn't change) ──
FROM python:3.11-slim AS deps
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Stage 2: runtime ──
FROM python:3.11-slim AS runtime
WORKDIR /app

# Non-root user for security
RUN addgroup --system bot && adduser --system --ingroup bot bot

# Copy installed packages from deps stage
COPY --from=deps /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

# Copy source
COPY --chown=bot:bot . .

USER bot

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "import bot.config" || exit 1

CMD ["python", "-m", "bot.main"]
```

Key optimisations:
- **deps stage cached** — `pip install` only reruns when `requirements.txt` changes.
- **slim base** — ~50MB vs ~400MB for the full image.
- **non-root** — bot runs as unprivileged user.
- **HEALTHCHECK** — Docker knows if the process is alive.

---

### docker-compose.yml (base)

```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./data:/app/data        # SQLite db persistence
    depends_on:
      db:
        condition: service_healthy

  db:                            # Remove this service if using SQLite only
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

### docker-compose.override.yml (dev only — never commit secrets)

```yaml
# Automatically loaded by docker-compose in dev.
# Add to .gitignore if it contains secrets.
services:
  bot:
    build:
      context: .
      target: deps          # Use deps stage — source mounted, no COPY needed
    volumes:
      - .:/app              # Mount entire source for hot-reload
      - /app/data           # Keep data volume intact
    command: >
      python -m watchfiles --filter python "python -m bot.main" .
    environment:
      - LOG_LEVEL=DEBUG
```

Hot-reload requires `watchfiles` in `requirements.txt`:
```
watchfiles>=0.21
```

---

### .env.example

```dotenv
# Telegram
BOT_TOKEN=your_bot_token_here

# Database — choose one:
# SQLite (default, no extra service needed)
DATABASE_URL=sqlite:///data/finance.db

# Postgres (uncomment to use, add db service to compose)
# DATABASE_URL=postgresql://finance:secret@db:5432/finance_db
# POSTGRES_USER=finance
# POSTGRES_PASSWORD=secret
# POSTGRES_DB=finance_db

# App
LOG_LEVEL=INFO
```

---

### .dockerignore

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

### scripts/dev.sh

```bash
#!/usr/bin/env bash
set -e

# One-command dev workflow for the Telegram finance bot.
# Usage:
#   ./scripts/dev.sh          — build + start with hot-reload
#   ./scripts/dev.sh stop     — stop all containers
#   ./scripts/dev.sh logs     — tail bot logs
#   ./scripts/dev.sh rebuild  — force full rebuild

CMD=${1:-up}

case "$CMD" in
  up)
    [ -f .env ] || (echo "⚠ .env not found. Copy .env.example → .env and fill in BOT_TOKEN." && exit 1)
    docker compose up --build
    ;;
  stop)
    docker compose down
    ;;
  logs)
    docker compose logs -f bot
    ;;
  rebuild)
    docker compose build --no-cache
    docker compose up
    ;;
  *)
    echo "Unknown command: $CMD"
    echo "Usage: ./scripts/dev.sh [up|stop|logs|rebuild]"
    exit 1
    ;;
esac
```

Make executable: `chmod +x scripts/dev.sh`

---

## Step 3 — SQLite vs Postgres

| Scenario | Action |
|----------|--------|
| SQLite only (default MVP) | Remove `db` service from compose, mount `./data:/app/data` |
| Postgres (dev parity with prod) | Keep `db` service, set `DATABASE_URL` to postgres DSN |
| Toggle between both | Use `DATABASE_URL` in `.env` — app reads from env, no code change |

---

## Step 4 — Checklist before running

- [ ] `.env` exists and `BOT_TOKEN` is filled in
- [ ] `watchfiles` is in `requirements.txt` (for hot-reload)
- [ ] `data/` directory exists: `mkdir -p data`
- [ ] Docker Desktop / Docker Engine is running
- [ ] `scripts/dev.sh` is executable: `chmod +x scripts/dev.sh`

Then: `./scripts/dev.sh` — bot starts with hot-reload in ~10 seconds.

---

## Common issues

| Problem | Fix |
|---------|-----|
| `pip install` runs every build | Make sure `COPY requirements.txt .` is BEFORE `COPY . .` |
| `.env` vars not loaded | Use `env_file: .env` in compose, not `environment:` |
| DB not ready when bot starts | Add `depends_on: db: condition: service_healthy` |
| Hot-reload not working | Check `watchfiles` is installed, source is mounted at `/app` |
| Image too large | Confirm `multi-stage` build is used; check `.dockerignore` |
