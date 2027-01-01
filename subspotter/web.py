"""Web interface. Statements are processed in memory and never saved."""
from __future__ import annotations

from pathlib import Path

from flask import Flask, render_template, request

from .detect import find_recurring, upcoming
from .statement import StatementError, read_payments

SAMPLE = Path(__file__).resolve().parent / "sample_statement.csv"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024


@app.template_filter("money")
def money(pence: int) -> str:
    return f"£{pence / 100:,.2f}"


@app.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _report(text: str, label: str):
    payments = read_payments(text)
    items = find_recurring(payments)
    active = [i for i in items if i.active]
    due = upcoming(items)
    return render_template(
        "report.html", label=label, count=len(payments), first=payments[0].day,
        last=payments[-1].day, active=active, stopped=[i for i in items if not i.active],
        rises=[i for i in active if i.price_rise], due=due,
        yearly=sum(i.yearly_pence for i in active),
        due_total=sum(i.expected_pence for _, i in due))


@app.get("/")
def home():
    return render_template("home.html")


@app.get("/sample")
def sample():
    return _report(SAMPLE.read_text(encoding="utf-8"), "Sample statement")


@app.post("/report")
def report():
    upload = request.files.get("statement")
    if not upload or not upload.filename:
        return render_template("home.html", error="Choose a CSV file first."), 400
    raw = upload.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    try:
        return _report(text, upload.filename)
    except StatementError as exc:
        return render_template("home.html", error=str(exc)), 400


@app.errorhandler(413)
def too_large(_):
    return render_template("home.html", error="That file is over the 2 MB limit."), 413
