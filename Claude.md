# AGENTS.md — Telegram finace manager Bot (Python)

This file describes the **project context** and **rules for AI agents** (Cursor, etc.) when working in this repository.

## Project Overview

A Python Telegram bot “Finance manager”: Show balance and spending summary, log income and expenses, spending breakdown by category and 

## Tech Stack

- **Language**: Python 3.10+ (see `pyproject.toml` or `requirements.txt`)
- **Telegram framework**: `aiogram` or `pyTelegramBotAPI` (`telebot`) — use whatever is already installed in the repo
- **Config/secrets**: environment variables or `.env` (never commit to the repo)
- **Storage (expected)**: SQLite/PostgreSQL (depends on deployment)

## Project Structure (target)

Adapt to the actual repository structure (below is the target layout):

```
bot/
  main.py          # entrypoint
  config.py        # env/.env settings
  handlers/        # Telegram handlers (thin)
  keyboards/       # inline/reply keyboards, callback data
  services/        # business logic, integrations
  utils/           # utilities
requirements.txt | pyproject.toml
.env.example
```

Architecture rules:
- Put new handlers into dedicated modules under `bot/handlers/`.
- Keep business logic in `bot/services/` or `bot/usecases/` (handlers must remain thin).
- Do not mix Telegram-specific code and pure domain logic in the same module.

## Commands

`python -m bot.main`



## Reference Documentation (in-repo)

If these files exist, treat them as the source of truth for requirements and conventions:
- `PRD.md` — product requirements and MVP scope
- `bot/config.py` / `settings` — configuration and environment variables
- `bot/handlers/*` — commands and user flows
- `bot/services/*` — business logic

## Special Rules (Must Follow)

- Never commit or hardcode Telegram tokens, API keys, passwords, DSNs, or other secrets.
- Read secrets only from the environment (`os.getenv`, pydantic settings, etc.).
- Prefer small, clear changes; do not do large refactors unless explicitly requested.
- Preserve the current architecture and coding style.
- For `aiogram`: register handlers via routers/dispatcher; do not manually parse `update`.
- Keep callback data and commands centralized (e.g., `bot/keyboards/constants.py`).
- Log Telegram API errors, but show friendly user messages without tracebacks.
- Do not block the event loop (for `aiogram`): move long operations to background tasks/thread pool.
- Respect Telegram API limits; avoid spam and infinite send loops.


