#!/usr/bin/env python3
"""
PreToolUse hook — blocks destructive shell commands.
Exits 2 to block, 0 to allow.
"""
import json
import re
import sys

BLOCKED = [
    (r"rm\s+-rf\s+/",           "rm -rf / is not allowed"),
    (r"rm\s+-rf\s+\.",          "rm -rf on current dir is not allowed"),
    (r"rm\s+-rf\s+\*",          "rm -rf with wildcard is not allowed"),
    (r"DROP\s+TABLE",           "Destructive SQL detected — use migrations"),
    (r"DROP\s+DATABASE",        "DROP DATABASE is not allowed"),
    (r"TRUNCATE\s+TABLE",       "TRUNCATE detected — confirm manually"),
    (r">\s*/dev/sd[a-z]",       "Writing to raw disk device is blocked"),
    (r"mkfs\.",                 "Filesystem formatting is blocked"),
    (r"curl\s+.*\|\s*bash",     "Piping curl to bash is blocked (supply chain risk)"),
    (r"wget\s+.*\|\s*bash",     "Piping wget to bash is blocked (supply chain risk)"),
]

def main():
    raw = sys.stdin.read()
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(0)

    if event.get("tool_name") != "Bash":
        sys.exit(0)

    command = event.get("tool_input", {}).get("command", "")

    for pattern, reason in BLOCKED:
        if re.search(pattern, command, re.IGNORECASE):
            print(
                f"🚫 BLOCKED: {reason}\nCommand: {command[:120]}",
                file=sys.stderr
            )
            sys.exit(2)

    sys.exit(0)

if __name__ == "__main__":
    main()
