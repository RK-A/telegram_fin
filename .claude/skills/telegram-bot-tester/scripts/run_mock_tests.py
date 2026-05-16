"""
Mock test harness for aiogram/telebot Telegram bots.
Runs handler functions directly — no real Telegram token needed.

Usage:
    python scripts/run_mock_tests.py --cases tests/cases.json
    python scripts/run_mock_tests.py --cases tests/cases.json --id tc_003
    python scripts/run_mock_tests.py --cases tests/cases.json --mode mock
"""
import argparse
import asyncio
import importlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

# ── Make sure the project root is on sys.path ──────────────────────────────
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ── DB helpers ─────────────────────────────────────────────────────────────

def _get_db_path() -> str:
    return os.getenv("TEST_DATABASE_URL", str(ROOT / "test_finance.db"))


def _get_conn():
    db = _get_db_path()
    return sqlite3.connect(db)


def run_setup_hook(hook: str, user_id: int):
    conn = _get_conn()
    cur = conn.cursor()
    if hook == "reset_db":
        cur.executescript("""
            DROP TABLE IF EXISTS transactions;
            DROP TABLE IF EXISTS budgets;
            DROP TABLE IF EXISTS users;
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                currency TEXT NOT NULL DEFAULT 'EUR',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                category TEXT,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                limit_cents INTEGER NOT NULL,
                UNIQUE(user_id, category)
            );
        """)
    elif hook == "seed_user":
        cur.execute(
            "INSERT OR IGNORE INTO users(id, currency) VALUES (?, 'EUR')",
            (user_id,)
        )
    elif hook == "seed_transactions":
        cur.execute("INSERT OR IGNORE INTO users(id, currency) VALUES (?, 'EUR')", (user_id,))
        cur.executemany(
            "INSERT INTO transactions(user_id, type, amount_cents, category) VALUES (?,?,?,?)",
            [
                (user_id, "income",  100000, None),
                (user_id, "expense",  3000, "food"),
                (user_id, "expense",  1500, "transport"),
                (user_id, "expense",  2000, "food"),
            ]
        )
    elif hook == "set_budget":
        cur.execute("INSERT OR IGNORE INTO users(id, currency) VALUES (?, 'EUR')", (user_id,))
        cur.execute(
            "INSERT OR REPLACE INTO budgets(user_id, category, limit_cents) VALUES (?,?,?)",
            (user_id, "food", 10000)  # 100 EUR limit
        )
    conn.commit()
    conn.close()


def check_db_assertion(query: str) -> bool:
    conn = _get_conn()
    cur = conn.cursor()
    try:
        cur.execute(query)
        return cur.fetchone() is not None
    except Exception:
        return False
    finally:
        conn.close()


# ── Fake Telegram objects ──────────────────────────────────────────────────

def make_fake_update(user_id: int, text: str):
    """Build a minimal fake aiogram/telebot Update."""
    user = MagicMock()
    user.id = user_id
    user.first_name = "TestUser"
    user.username = "testuser"

    chat = MagicMock()
    chat.id = user_id

    message = MagicMock()
    message.from_user = user
    message.chat = chat
    message.text = text
    message.message_id = 1

    update = MagicMock()
    update.message = message
    return update, message


# ── Capture bot replies ────────────────────────────────────────────────────

captured_replies: list[str] = []


def capture_reply(*args, **kwargs):
    text = args[1] if len(args) > 1 else kwargs.get("text", "")
    captured_replies.append(str(text))
    return MagicMock()


async def async_capture_reply(*args, **kwargs):
    return capture_reply(*args, **kwargs)


# ── Dispatch ──────────────────────────────────────────────────────────────

async def dispatch(text: str, user_id: int) -> str:
    """
    Try to call the appropriate handler based on the message text.
    Works with both aiogram and telebot style handlers.
    Patches bot.send_message / bot.reply_to to capture output.
    """
    global captured_replies
    captured_replies = []

    _, message = make_fake_update(user_id, text)

    # Detect framework
    try:
        from bot import config  # noqa: F401
    except ImportError:
        pass

    framework = "unknown"
    try:
        import aiogram  # noqa: F401
        framework = "aiogram"
    except ImportError:
        pass
    try:
        import telebot  # noqa: F401
        framework = "telebot"
    except ImportError:
        pass

    # Import handlers package
    handlers_pkg = ROOT / "bot" / "handlers"
    handler_modules = [
        importlib.import_module(f"bot.handlers.{p.stem}")
        for p in handlers_pkg.glob("*.py")
        if p.stem != "__init__"
    ] if handlers_pkg.exists() else []

    # Patch send functions
    patch_targets = [
        "bot.main.bot.send_message",
        "bot.main.bot.reply_to",
        "aiogram.Bot.send_message",
        "telebot.TeleBot.send_message",
        "telebot.TeleBot.reply_to",
    ]

    patches = []
    for t in patch_targets:
        try:
            p = patch(t, side_effect=async_capture_reply if framework == "aiogram" else capture_reply)
            p.start()
            patches.append(p)
        except (AttributeError, ModuleNotFoundError):
            pass

    try:
        # Try to find and call the right handler
        cmd = text.split()[0] if text.startswith("/") else None
        handled = False

        for mod in handler_modules:
            for attr_name in dir(mod):
                attr = getattr(mod, attr_name)
                if not callable(attr):
                    continue
                # Match by convention: handle_add, add_handler, cmd_add, etc.
                if cmd:
                    cmd_name = cmd.lstrip("/")
                    if any(part == cmd_name for part in attr_name.lower().split("_")):
                        try:
                            result = attr(message)
                            if asyncio.iscoroutine(result):
                                await result
                            handled = True
                            break
                        except Exception:
                            pass
                else:
                    # Natural language — try message handlers
                    if "message" in attr_name.lower() or "nl" in attr_name.lower():
                        try:
                            result = attr(message)
                            if asyncio.iscoroutine(result):
                                await result
                            handled = True
                            break
                        except Exception:
                            pass
            if handled:
                break

        if not handled:
            captured_replies.append("[no handler matched]")

    finally:
        for p in patches:
            p.stop()

    return "\n".join(captured_replies) if captured_replies else ""


# ── Assertion checker ─────────────────────────────────────────────────────

def check_assertion(assertion: dict, response: str) -> tuple[bool, str]:
    t = assertion["type"]
    v = assertion.get("value", "")
    if t == "contains":
        ok = v.lower() in response.lower()
        return ok, f"expected to contain '{v}'"
    elif t == "not_contains":
        ok = v.lower() not in response.lower()
        return ok, f"expected NOT to contain '{v}'"
    elif t == "starts_with":
        ok = response.lower().startswith(v.lower())
        return ok, f"expected to start with '{v}'"
    elif t == "matches_regex":
        ok = bool(re.search(v, response))
        return ok, f"expected to match regex '{v}'"
    elif t == "db_row_exists":
        ok = check_db_assertion(assertion["query"])
        return ok, f"DB query returned no rows: {assertion['query']}"
    return False, f"unknown assertion type '{t}'"


# ── Main runner ───────────────────────────────────────────────────────────

def run_tests(cases_path: str, filter_id: str = None, filter_mode: str = None):
    with open(cases_path) as f:
        cases = json.load(f)

    results = []
    passed = failed = errors = 0

    for case in cases:
        if filter_id and case["id"] != filter_id:
            continue
        mode = case.get("mode", "both")
        if filter_mode and filter_mode != "both" and mode not in (filter_mode, "both"):
            continue

        print(f"\n▶ {case['id']} — {case['description']}")

        # Setup
        for hook in case.get("setup", []):
            try:
                run_setup_hook(hook, case["user_id"])
            except Exception as e:
                print(f"  ⚠ setup hook '{hook}' failed: {e}")

        # Dispatch
        start = time.monotonic()
        try:
            response = asyncio.run(dispatch(case["input"], case["user_id"]))
            duration_ms = int((time.monotonic() - start) * 1000)
        except Exception as e:
            print(f"  ✗ ERROR dispatching: {e}")
            results.append({"id": case["id"], "status": "error", "input": case["input"],
                            "response": str(e), "failed_assertions": [], "duration_ms": 0})
            errors += 1
            continue

        print(f"  Response: {response!r} ({duration_ms}ms)")

        # Check assertions
        failed_assertions = []
        for assertion in case.get("assertions", []):
            ok, msg = check_assertion(assertion, response)
            if not ok:
                failed_assertions.append(msg)
                print(f"  ✗ FAIL: {msg}")
            else:
                print(f"  ✓ {msg.replace('expected to', 'OK:')}")

        status = "pass" if not failed_assertions else "fail"
        if status == "pass":
            passed += 1
            print(f"  → PASS")
        else:
            failed += 1
            print(f"  → FAIL")

        results.append({
            "id": case["id"],
            "status": status,
            "input": case["input"],
            "response": response,
            "failed_assertions": failed_assertions,
            "duration_ms": duration_ms
        })

    # Summary
    total = passed + failed + errors
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed, {errors} errors")
    print(f"{'='*50}")

    # Save results
    out_path = Path(cases_path).parent / "results_mock.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results saved to {out_path}")

    return 0 if failed == 0 and errors == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run mock Telegram bot tests")
    parser.add_argument("--cases", default="tests/cases.json")
    parser.add_argument("--id", dest="filter_id", help="Run only this test id")
    parser.add_argument("--mode", dest="filter_mode", choices=["mock", "live", "both"],
                        default="mock")
    args = parser.parse_args()
    sys.exit(run_tests(args.cases, args.filter_id, args.filter_mode))
