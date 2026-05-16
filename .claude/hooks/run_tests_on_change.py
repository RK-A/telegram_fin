#!/usr/bin/env python3
"""
PostToolUse hook (async) — runs mock tests when bot/handlers/* or bot/services/* change.
Runs in background, prints summary but doesn't block Claude.
"""
import json
import os
import subprocess
import sys


WATCHED_DIRS = ("bot/handlers", "bot/services", "bot/usecases")
TEST_CASES = "tests/cases.json"
MOCK_RUNNER = "scripts/run_mock_tests.py"


def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(0)

    tool = event.get("tool_name", "")
    if tool not in ("Write", "Edit", "MultiEdit"):
        sys.exit(0)

    tool_input = event.get("tool_input", {})
    file_path = tool_input.get("file_path") or tool_input.get("path", "")

    # Only trigger for handler/service files
    if not any(d in file_path for d in WATCHED_DIRS):
        sys.exit(0)

    cwd = event.get("cwd", os.getcwd())

    # Check test runner and cases exist
    runner = os.path.join(cwd, MOCK_RUNNER)
    cases = os.path.join(cwd, TEST_CASES)

    if not os.path.isfile(runner) or not os.path.isfile(cases):
        # Tests not set up yet — skip silently
        sys.exit(0)

    print(f"🧪 Running mock tests (triggered by change in {file_path})...")

    result = subprocess.run(
        [sys.executable, runner, "--cases", cases, "--mode", "mock"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60
    )

    # Print summary lines only
    for line in result.stdout.splitlines():
        if any(kw in line for kw in ("Results:", "PASS", "FAIL", "ERROR", "=====")):
            print(line)

    if result.returncode != 0:
        print(f"⚠ Some tests failed. Run: python {MOCK_RUNNER} --cases {TEST_CASES}")

    sys.exit(0)


if __name__ == "__main__":
    main()
