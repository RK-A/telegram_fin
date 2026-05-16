#!/usr/bin/env python3
"""
PreToolUse hook — blocks Bash commands that would expose or commit secrets.
Fires before any Bash tool call. Exits 2 to block, 0 to allow.
"""
import json
import re
import sys

DANGEROUS_PATTERNS = [
    # Committing .env files
    r"git\s+add\s+.*\.env(?!\b\.example)",
    r"git\s+add\s+-A",          # catches .env in bulk add
    r"git\s+add\s+\.",          # catches .env in bulk add
    # Printing secrets to stdout
    r"cat\s+\.env\b",
    r"echo\s+\$BOT_TOKEN",
    r"echo\s+\$.*TOKEN",
    r"echo\s+\$.*PASSWORD",
    r"echo\s+\$.*SECRET",
    r"echo\s+\$DATABASE_URL",
    # Hardcoding token in source
    r"['\"]([0-9]{8,10}:[A-Za-z0-9_-]{35})['\"]",   # Telegram token pattern
]

def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(0)

    tool = event.get("tool_name", "")
    if tool != "Bash":
        sys.exit(0)

    command = event.get("tool_input", {}).get("command", "")

    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            print(
                f"🔐 BLOCKED: Potential secret exposure detected.\n"
                f"Pattern matched: {pattern}\n"
                f"Command: {command[:120]}\n"
                f"Use .env.example for docs, never commit .env",
                file=sys.stderr
            )
            sys.exit(2)

    sys.exit(0)

if __name__ == "__main__":
    main()
