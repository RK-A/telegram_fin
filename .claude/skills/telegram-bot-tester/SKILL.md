---
name: telegram-bot-tester
description: >
  Automate testing of a Telegram bot by generating test cases, running them via
  a Python mock harness (no real Telegram needed) AND optionally against a live bot
  in a test chat. Use this skill whenever the user wants to test, validate, or QA
  a Telegram bot — including command handling (/add, /balance, /report), natural
  language parsing ("spent 50 on food"), onboarding flows (/start, currency setup),
  or budget alerts. Trigger on phrases like "test the bot", "run bot tests",
  "check if /add works", "write test cases for the bot", "does the bot handle NL input".
  Also trigger when the user shares AGENTS.md or PRD.md and asks about testing.
---

# Telegram Bot Tester Skill

## Overview

This skill automates QA for a Python Telegram bot. It covers two test modes:

| Mode | When to use |
|------|-------------|
| **Mock** (no Telegram) | Fast local CI, unit-level handler checks |
| **Live** (real bot) | End-to-end smoke tests against a deployed bot |

Both modes share the same test-case format. You can run either or both.

---

## Step 1 — Understand the bot

Before generating tests, gather context:

1. Read `PRD.md` if present — extract commands, NL patterns, categories, budget rules.
2. Read `AGENTS.md` if present — note the framework (aiogram vs telebot) and project layout.
3. Scan `bot/handlers/` for registered commands and message handlers.
4. Note the storage backend (SQLite/Postgres) — tests may need DB setup/teardown.

---

## Step 2 — Generate test cases

Test cases live in `tests/cases.json`. Generate them with the script or write manually.

### Test case schema

```json
{
  "id": "tc_001",
  "description": "Human-readable description",
  "mode": "mock | live | both",
  "user_id": 12345,
  "input": "/add 50 food coffee",
  "setup": ["reset_db"],
  "assertions": [
    { "type": "contains", "value": "✅" },
    { "type": "contains", "value": "50" },
    { "type": "not_contains", "value": "Error" }
  ]
}
```

### Assertion types

| type | checks |
|------|--------|
| `contains` | response text includes value |
| `not_contains` | response text does NOT include value |
| `starts_with` | response starts with value |
| `matches_regex` | response matches regex pattern |
| `db_row_exists` | a DB row matching a query exists after the command |

### Setup hooks

| hook | action |
|------|--------|
| `reset_db` | Drop and recreate all tables (fresh state) |
| `seed_user` | Insert a test user row |
| `seed_transactions` | Insert sample transactions for report tests |
| `set_budget` | Insert a budget row for alert tests |

### Coverage to aim for (MVP)

See `references/test-cases-template.json` for a full starter set covering:

- `/start` onboarding + currency selection
- `/add` with valid amount, category, optional note
- `/add` with missing / malformed args
- `/income` happy path
- `/balance` after transactions
- `/report week` and `/report month`
- `/budget set` and `/budget view`
- Natural language: "spent 50 on food", "got paid 1000"
- Budget alert at 80% and 100%
- Unknown command → friendly error

---

## Step 3 — Run mock tests

The mock harness (`scripts/run_mock_tests.py`) imports the bot's handlers directly,
feeds fake `Update` objects, and captures the replies — no Telegram token needed.

```bash
# Install deps (once)
pip install pytest pytest-asyncio aiogram --break-system-packages

# Run all mock tests
python scripts/run_mock_tests.py --cases tests/cases.json

# Run a single test by id
python scripts/run_mock_tests.py --cases tests/cases.json --id tc_001

# Run only mock-mode cases
python scripts/run_mock_tests.py --cases tests/cases.json --mode mock
```

Output: `tests/results_mock.json` + a summary printed to stdout.

---

## Step 4 — Run live tests (optional)

The live runner (`scripts/run_live_tests.py`) sends real messages to a test bot
and reads replies via long-polling.

```bash
# Requires env vars:
# TEST_BOT_TOKEN  — bot token for your test bot
# TEST_CHAT_ID    — your personal chat ID (get from @userinfobot)

python scripts/run_live_tests.py --cases tests/cases.json --mode live
```

Output: `tests/results_live.json` + stdout summary.

> ⚠️ Never use your production bot token for tests. Create a separate test bot via @BotFather.

---

## Step 5 — Review results

Both runners produce the same results schema:

```json
[
  {
    "id": "tc_001",
    "status": "pass | fail | error",
    "input": "/add 50 food coffee",
    "response": "✅ Expense added: 50 EUR — food",
    "failed_assertions": [],
    "duration_ms": 42
  }
]
```

Generate a human-readable report:

```bash
python scripts/report.py tests/results_mock.json
python scripts/report.py tests/results_live.json
```

---

## Step 6 — Iterate

If tests fail:
1. Check `failed_assertions` — is the bot response wrong, or is the assertion too strict?
2. Fix the bot handler OR adjust the assertion.
3. Re-run.

Add new test cases whenever a bug is found ("bug → test → fix" loop).

---

## File layout produced by this skill

```
tests/
  cases.json               ← test case definitions
  results_mock.json        ← mock run output
  results_live.json        ← live run output (if run)
scripts/
  run_mock_tests.py        ← mock harness
  run_live_tests.py        ← live harness
  report.py                ← results reporter
references/
  test-cases-template.json ← starter test cases for MVP finance bot
```

---

## Notes

- For **aiogram** bots: the mock harness patches `bot.send_message` and captures calls.
- For **telebot** bots: the mock harness patches `bot.reply_to` / `bot.send_message`.
- DB teardown uses the same ORM/connection as the bot — no separate test DB config needed for SQLite; for Postgres use `TEST_DATABASE_URL` env var.
- Keep test `user_id` values in the 10000–19999 range to avoid collisions with real users.
