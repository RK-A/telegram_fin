"""
Results reporter — prints a human-readable summary from results_mock.json or results_live.json.

Usage:
    python scripts/report.py tests/results_mock.json
    python scripts/report.py tests/results_live.json
"""
import json
import sys
from pathlib import Path


def report(path: str):
    with open(path) as f:
        results = json.load(f)

    passed = [r for r in results if r["status"] == "pass"]
    failed = [r for r in results if r["status"] == "fail"]
    errors = [r for r in results if r["status"] == "error"]
    total = len(results)

    label = Path(path).stem.replace("results_", "").upper()
    print(f"\n{'='*55}")
    print(f" Test Report — {label}")
    print(f"{'='*55}")
    print(f" Total: {total}  ✓ Passed: {len(passed)}  ✗ Failed: {len(failed)}  ⚠ Errors: {len(errors)}")
    print(f"{'='*55}")

    if failed:
        print("\n── FAILURES ──")
        for r in failed:
            print(f"\n  [{r['id']}] Input: {r['input']!r}")
            print(f"  Response: {r['response']!r}")
            for msg in r["failed_assertions"]:
                print(f"    ✗ {msg}")

    if errors:
        print("\n── ERRORS ──")
        for r in errors:
            print(f"\n  [{r['id']}] Input: {r['input']!r}")
            print(f"  Error: {r['response']}")

    if not failed and not errors:
        print("\n  🎉 All tests passed!")

    avg_ms = sum(r["duration_ms"] for r in results) / total if total else 0
    print(f"\n  Avg response time: {avg_ms:.0f}ms")
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/report.py <results.json>")
        sys.exit(1)
    report(sys.argv[1])
