"""Read bank-statement CSVs into a common shape.

Banks disagree about column names, date formats and how they show money going
out, so this module works those out from the file. Money is held in whole pence.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

DATE_COLUMNS = ("date", "transaction date", "completed date", "started date", "posting date")
TEXT_COLUMNS = ("description", "transaction description", "counter party", "name", "merchant",
                "details", "narrative", "memo", "reference")
AMOUNT_COLUMNS = ("amount", "amount (gbp)", "value")
OUT_COLUMNS = ("paid out", "money out", "debit amount", "debit", "withdrawals")
# Day comes first, as on UK statements.
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d %b %Y", "%d %b %y", "%d %B %Y")


class StatementError(ValueError):
    """The file could not be understood. The message is safe to show a user."""


@dataclass(frozen=True)
class Payment:
    day: date
    description: str
    pence: int  # always positive: money that left the account


def parse_date(text: str) -> date | None:
    text = text.strip()
    for candidate in (text, text.split(" ")[0], text.split("T")[0]):
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def parse_pence(text: str) -> int | None:
    """'£1,234.50' -> 123450 and '(9.99)' -> -999. Blank or invalid -> None."""
    cleaned = re.sub(r"[£$€,\s]", "", text or "").replace("\u2212", "-")
    negative = cleaned.startswith("(") and cleaned.endswith(")")
    try:
        value = Decimal(cleaned.strip("()"))
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    pence = int((value * 100).to_integral_value())
    return -pence if negative else pence


def _pick(headers: list[str], wanted: tuple[str, ...]) -> int | None:
    for name in wanted:
        if name in headers:
            return headers.index(name)
    return None


def _find_header(rows: list[list[str]]) -> tuple[int, int, int, int, bool]:
    """Locate the header row. Some banks put account details above it."""
    for i, row in enumerate(rows[:15]):
        headers = [cell.strip().lower() for cell in row]
        day, text = _pick(headers, DATE_COLUMNS), _pick(headers, TEXT_COLUMNS)
        out, amount = _pick(headers, OUT_COLUMNS), _pick(headers, AMOUNT_COLUMNS)
        if day is not None and text is not None and (out is not None or amount is not None):
            return i, day, text, out if out is not None else amount, out is not None
    raise StatementError("I couldn't find the columns. The CSV needs a date, a description and "
                         "either an amount or a 'paid out' column.")


def read_payments(text: str) -> list[Payment]:
    """Return every outgoing payment in the statement, oldest first."""
    rows = [r for r in csv.reader(io.StringIO(text.lstrip("\ufeff"))) if any(c.strip() for c in r)]
    if not rows:
        raise StatementError("That file is empty.")
    start, day_col, text_col, money_col, is_out_column = _find_header(rows)

    parsed = []
    for row in rows[start + 1:]:
        if len(row) <= max(day_col, text_col, money_col):
            continue
        day, pence = parse_date(row[day_col]), parse_pence(row[money_col])
        if day and pence:
            parsed.append((day, row[text_col].strip(), pence))

    if not is_out_column and any(p < 0 for _, _, p in parsed):
        # One signed column: negative is money out, positive is money in.
        parsed = [(d, t, p) for d, t, p in parsed if p < 0]
    payments = [Payment(d, t, abs(p)) for d, t, p in parsed]
    if not payments:
        raise StatementError("I found the columns but no outgoing payments in them.")
    return sorted(payments, key=lambda p: p.day)
