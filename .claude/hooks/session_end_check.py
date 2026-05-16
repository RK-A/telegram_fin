#!/usr/bin/env python3
"""
Stop hook — fires when Claude finishes a session.
Checks for uncommitted changes to sensitive files and reminds about .env.
Exits 0 always (non-blocking, informational only).
"""
import json
import os
import subprocess
import sys


def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(0)

    cwd = event.get("cwd", os.getcwd())
    warnings = []

    # Check if .env is tracked by git (it shouldn't be)
    result = subprocess.run(
        ["git", "ls-files", ".env"],
        cwd=cwd, capture_output=True, text=True
    )
    if result.stdout.strip():
        warnings.append("⚠ .env is tracked by git! Run: git rm --cached .env")

    # Check for staged .env
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=cwd, capture_output=True, text=True
    )
    if ".env" in result.stdout:
        warnings.append("🚨 .env is staged for commit! Run: git reset HEAD .env")

    # Check for any Python syntax errors in changed files
    result = subprocess.run(
        ["git", "diff", "--name-only"],
        cwd=cwd, capture_output=True, text=True
    )
    changed_py = [f for f in result.stdout.splitlines() if f.endswith(".py")]
    for f in changed_py[:5]:  # Check up to 5 files
        full_path = os.path.join(cwd, f)
        if os.path.isfile(full_path):
            check = subprocess.run(
                [sys.executable, "-m", "py_compile", full_path],
                capture_output=True, text=True
            )
            if check.returncode != 0:
                warnings.append(f"❌ Syntax error in {f}: {check.stderr.strip()[:80]}")

    if warnings:
        print("\n".join(warnings))
    else:
        print("✅ Session end check: all clear")

    sys.exit(0)


if __name__ == "__main__":
    main()
