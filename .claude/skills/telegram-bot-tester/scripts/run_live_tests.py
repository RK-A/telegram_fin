"""
Live test runner — sends real messages to a test Telegram bot and reads replies.

Requirements:
    pip install python-telegram-bot --break-system-packages

Env vars (required):
    TEST_BOT_TOKEN  — token for your TEST bot (never use production!)
    TEST_CHAT_ID    — your Telegram user ID (get from @userinfobot)

Usage:
    python scripts/run_live_tests.py --cases tests/cases.json
    python scripts/run_live_tests.py --cases tests/cases.json --id tc_003
"""
import argparse
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BOT_TOKEN = os.getenv("TEST_BOT_TOKEN")
CHAT_ID = os.getenv("TEST_CHAT_ID")
REPLY_TIMEOUT = int(os.getenv("TEST_REPLY_TIMEOUT", "8"))  # seconds to wait for reply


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
        print(f"  ⚠ db_row_exists assertions are skipped in live mode")
        return True, "db_row_exists skipped (live mode)"
    return False, f"unknown assertion type '{t}'"


async def send_and_receive(bot, text: str) -> str:
    """Send a message and wait for the bot's reply."""
    try:
        from telegram import Update  # noqa: F401
        from telegram.ext import Application, MessageHandler, filters
    except ImportError:
        print("ERROR: python-telegram-bot not installed.")
        print("Run: pip install python-telegram-bot --break-system-packages")
        sys.exit(1)

    reply_event = asyncio.Event()
    reply_text = {"value": ""}
    send_time = time.time()

    app = Application.builder().token(BOT_TOKEN).build()

    async def capture(update: Update, context):
        if update.message and update.message.date.timestamp() > send_time - 1:
            reply_text["value"] = update.message.text or ""
            reply_event.set()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, capture))

    await app.initialize()
    await app.start()

    await app.bot.send_message(chat_id=CHAT_ID, text=text)

    try:
        await asyncio.wait_for(reply_event.wait(), timeout=REPLY_TIMEOUT)
    except asyncio.TimeoutError:
        reply_text["value"] = "[timeout — no reply received]"

    await app.stop()
    await app.shutdown()

    return reply_text["value"]


async def run_live_tests(cases_path: str, filter_id: str = None):
    if not BOT_TOKEN:
        print("ERROR: TEST_BOT_TOKEN env var not set.")
        print("Create a test bot via @BotFather and export TEST_BOT_TOKEN=<token>")
        sys.exit(1)
    if not CHAT_ID:
        print("ERROR: TEST_CHAT_ID env var not set.")
        print("Get your chat ID from @userinfobot and export TEST_CHAT_ID=<id>")
        sys.exit(1)

    with open(cases_path) as f:
        cases = json.load(f)

    results = []
    passed = failed = errors = 0

    for case in cases:
        if filter_id and case["id"] != filter_id:
            continue
        mode = case.get("mode", "both")
        if mode == "mock":
            print(f"\n⊘ {case['id']} — skipped (mock-only)")
            continue

        print(f"\n▶ {case['id']} — {case['description']}")

        start = time.monotonic()
        try:
            response = await send_and_receive(None, case["input"])
            duration_ms = int((time.monotonic() - start) * 1000)
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            results.append({"id": case["id"], "status": "error", "input": case["input"],
                            "response": str(e), "failed_assertions": [], "duration_ms": 0})
            errors += 1
            continue

        print(f"  Response: {response!r} ({duration_ms}ms)")

        failed_assertions = []
        for assertion in case.get("assertions", []):
            ok, msg = check_assertion(assertion, response)
            if not ok:
                failed_assertions.append(msg)
                print(f"  ✗ FAIL: {msg}")
            else:
                print(f"  ✓ OK")

        status = "pass" if not failed_assertions else "fail"
        if status == "pass":
            passed += 1
        else:
            failed += 1
        print(f"  → {status.upper()}")

        results.append({
            "id": case["id"], "status": status, "input": case["input"],
            "response": response, "failed_assertions": failed_assertions,
            "duration_ms": duration_ms
        })

        # Pause between messages to avoid rate limits
        await asyncio.sleep(1.5)

    total = passed + failed + errors
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed, {errors} errors")
    print(f"{'='*50}")

    out_path = Path(cases_path).parent / "results_live.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results saved to {out_path}")

    return 0 if failed == 0 and errors == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default="tests/cases.json")
    parser.add_argument("--id", dest="filter_id")
    args = parser.parse_args()
    sys.exit(asyncio.run(run_live_tests(args.cases, args.filter_id)))
