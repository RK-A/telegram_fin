#!/usr/bin/env python3
"""
PostToolUse hook (async) — auto-formats Python files with ruff after Write/Edit.
Runs in background, doesn't block Claude.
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

    tool = event.get("tool_name", "")
    if tool not in ("Write", "Edit", "MultiEdit"):
        sys.exit(0)

    # Get the file path that was written/edited
    tool_input = event.get("tool_input", {})
    file_path = tool_input.get("file_path") or tool_input.get("path", "")

    if not file_path or not file_path.endswith(".py"):
        sys.exit(0)

    if not os.path.isfile(file_path):
        sys.exit(0)

    # Try ruff first, fall back to autopep8
    formatters = [
        ["ruff", "format", file_path],
        ["ruff", "check", "--fix", file_path],
        ["autopep8", "--in-place", file_path],
    ]

    for cmd in formatters:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✨ Formatted: {file_path} ({cmd[0]})")
            break
        elif "command not found" not in result.stderr.lower():
            # Tool exists but failed — log it
            print(f"⚠ {cmd[0]} failed on {file_path}: {result.stderr[:100]}")

    sys.exit(0)


if __name__ == "__main__":
    main()
