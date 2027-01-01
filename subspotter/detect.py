"""Find payments that repeat on a schedule.

1. Clean each description so 'NETFLIX.COM 8841' and 'NETFLIX.COM 9127' match.
2. Group payments by that cleaned name.
3. Keep groups whose gaps fit a known rhythm and whose amounts stay similar.
4. If a whole group fails, retry each exact amount on its own. This separates a
   membership from ordinary shopping at the same company.
"""
from __future__ import annotations

import calendar
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from .statement import Payment


@dataclass(frozen=True)
class Rhythm:
    name: str
    days: int        # typical gap
    slack: int       # allowed drift, for weekends and short months
    per_year: int
    months: int      # calendar months per step; 0 means count in days
    minimum: int     # payments needed before we call it recurring


RHYTHMS = (
    Rhythm("weekly", 7, 1, 52, 0, 4),
    Rhythm("fortnightly", 14, 2, 26, 0, 4),
    Rhythm("monthly", 30, 5, 12, 1, 3),
    Rhythm("quarterly", 91, 8, 4, 3, 3),
    Rhythm("yearly", 365, 10, 1, 12, 2),
)
MAX_JUMP = 0.35        # largest change between consecutive payments
REGULAR_SHARE = 0.8    # share of gaps that must fit the rhythm

NOISE = re.compile(
    r"\b(card payment( to)?|direct debit( to)?|standing order( to)?|contactless|visa|mastercard|"
    r"dd|so|pos|ref|payment to|gbp|gb|london|ltd|limited|plc)\b", re.I)


def clean_name(description: str) -> str:
    text = re.sub(r"\b(www\.)|\.(com|co\.uk|net|org)\b", " ", description.lower())
    text = re.sub(r"\S*\d\S*", " ", text)          # references, dates, card numbers
    text = NOISE.sub(" ", text)
    text = re.sub(r"[^a-z&+' ]", " ", text)
    return " ".join(text.split()) or description.strip().lower()


@dataclass(frozen=True)
class Recurring:
    name: str
    rhythm: Rhythm
    payments: tuple[Payment, ...]
    last_statement_day: date

    @property
    def latest_pence(self) -> int:
        return self.payments[-1].pence

    @property
    def varies(self) -> bool:
        """True for usage-based bills, where the amount is different most times."""
        return len({p.pence for p in self.payments}) > max(2, len(self.payments) // 2)

    @property
    def expected_pence(self) -> int:
        if self.varies:
            return round(median(p.pence for p in self.payments[-6:]))
        return self.latest_pence

    @property
    def yearly_pence(self) -> int:
        return self.expected_pence * self.rhythm.per_year

    @property
    def price_rise(self) -> tuple[int, int] | None:
        """(old, new) when a fixed price has gone up during the statement."""
        first, latest = self.payments[0].pence, self.latest_pence
        return (first, latest) if not self.varies and latest > first else None

    @property
    def active(self) -> bool:
        return self.next_dates(1)[0] + timedelta(days=self.rhythm.slack) >= self.last_statement_day

    def next_dates(self, count: int) -> list[date]:
        last = self.payments[-1].day
        if not self.rhythm.months:
            return [last + timedelta(days=self.rhythm.days * i) for i in range(1, count + 1)]
        # Anchor to the usual day of the month, so one payment moved by a
        # weekend does not drag every later prediction with it.
        usual = Counter(p.day.day for p in self.payments).most_common(1)[0][0]
        target = last + timedelta(days=self.rhythm.days)
        options = [_month_day(target.year, target.month + shift, usual) for shift in (-1, 0, 1)]
        first = min((d for d in options if d > last), key=lambda d: abs((d - target).days))
        return [_month_day(first.year, first.month + self.rhythm.months * i, usual)
                for i in range(count)]


def _month_day(year: int, month: int, day: int) -> date:
    """Build a date, rolling months over and clamping 31 to shorter months."""
    year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def _match_rhythm(payments: list[Payment]) -> Rhythm | None:
    gaps = [(b.day - a.day).days for a, b in zip(payments, payments[1:])]
    if not gaps:
        return None
    for before, after in zip(payments, payments[1:]):
        if abs(after.pence - before.pence) / before.pence > MAX_JUMP:
            return None
    for rhythm in RHYTHMS:
        fits = sum(abs(g - rhythm.days) <= rhythm.slack for g in gaps)
        if len(payments) >= rhythm.minimum and fits / len(gaps) >= REGULAR_SHARE:
            return rhythm
    return None


def find_recurring(payments: list[Payment]) -> list[Recurring]:
    """Recurring payments, most expensive per year first."""
    if not payments:
        return []
    last_day = max(p.day for p in payments)
    groups: dict[str, list[Payment]] = defaultdict(list)
    for payment in sorted(payments, key=lambda p: p.day):
        groups[clean_name(payment.description)].append(payment)

    found = []
    for name, group in groups.items():
        rhythm = _match_rhythm(group)
        if rhythm:
            found.append(Recurring(name, rhythm, tuple(group), last_day))
            continue
        by_amount: dict[int, list[Payment]] = defaultdict(list)
        for payment in group:
            by_amount[payment.pence].append(payment)
        for same in by_amount.values():
            rhythm = _match_rhythm(same)
            if rhythm:
                found.append(Recurring(name, rhythm, tuple(same), last_day))
    return sorted(found, key=lambda r: r.yearly_pence, reverse=True)


def upcoming(items: list[Recurring], days: int = 30) -> list[tuple[date, Recurring]]:
    """Payments expected in the days after the statement ends."""
    due = []
    for item in (i for i in items if i.active):
        end = item.last_statement_day + timedelta(days=days)
        for day in item.next_dates(days // item.rhythm.days + 2):
            if item.last_statement_day < day <= end:
                due.append((day, item))
    return sorted(due, key=lambda pair: pair[0])
