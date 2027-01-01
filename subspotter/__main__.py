"""Command line: `python -m subspotter statement.csv`, or no file for the web app."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .detect import find_recurring, upcoming
from .statement import StatementError, read_payments


def main() -> int:
    parser = argparse.ArgumentParser(prog="subspotter", description="Find recurring payments.")
    parser.add_argument("statement", nargs="?", type=Path, help="bank statement CSV")
    parser.add_argument("--days", type=int, default=30, help="how far ahead to forecast")
    parser.add_argument("--port", type=int, default=5050, help="port for the web app")
    args = parser.parse_args()

    if args.statement is None:
        from .web import app
        app.run(port=args.port)
        return 0
    try:
        items = find_recurring(read_payments(args.statement.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeDecodeError, StatementError) as exc:
        print(f"Could not read that statement: {exc}", file=sys.stderr)
        return 1

    for item in items:
        note = "" if item.active else "  (looks stopped)"
        if item.active and item.price_rise:
            old, new = item.price_rise
            note = f"  (was £{old / 100:.2f})"
        print(f"{item.name.title():<26}{item.rhythm.name:<13}£{item.expected_pence / 100:>8.2f}"
              f"   £{item.yearly_pence / 100:>9,.2f}/yr{note}")
    print(f"\nDue in the {args.days} days after the statement ends:")
    for day, item in upcoming(items, args.days):
        print(f"  {day:%d %b %Y}  {item.name.title():<26}£{item.expected_pence / 100:>8.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
