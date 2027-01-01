"""Regenerate the made-up sample statement. Every company in it is fictional."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(7)
rows = []


def add(day, text, pounds):
    rows.append((day, text, f"{pounds:.2f}"))


for i in range(12):
    month = date(2026, i + 1, 1)
    add(month, "STANDING ORDER TO OAKFIELD LETTINGS", -875)
    add(month.replace(day=3), f"CARD PAYMENT TO REELBOX.COM {rng.randint(1000, 9999)}", -9.99 if i < 7 else -12.99)
    add(month.replace(day=8), "DIRECT DEBIT TO NORTHWIND ENERGY", -round(rng.uniform(78, 96), 2))
    add(month.replace(day=14), f"TUNEDECK {rng.randint(1000, 9999)} GB", -10.99 if i < 4 else -11.99)
    add(month.replace(day=20), "DIRECT DEBIT TO PEBBLE MOBILE LTD", -15)
    add(month.replace(day=17), f"PARCELWAY {rng.randint(1000, 9999)}", -7.99)
    add(month.replace(day=27), "SALARY", 2350)
    if i < 6:
        add(month.replace(day=11), "DIRECT DEBIT TO IRONWORKS GYM", -29.50)
    if i % 2:
        add(month.replace(day=rng.randint(1, 28)), f"PARCELWAY {rng.randint(1000, 9999)}", -round(rng.uniform(12, 70), 2))
for i in range(90):
    add(date(2026, 1, 1) + timedelta(days=rng.randint(0, 364)),
        rng.choice(["CORNER GROCER", "BEAN & LEAF CAFE", "CITY BUSES", "HILLTOP PHARMACY"]),
        -round(rng.uniform(2, 60), 2))

out = Path(__file__).resolve().parents[1] / "subspotter" / "sample_statement.csv"
with out.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.writer(handle)
    writer.writerow(["Date", "Description", "Amount"])
    writer.writerows((d.strftime("%d/%m/%Y"), t, a) for d, t, a in sorted(rows))
