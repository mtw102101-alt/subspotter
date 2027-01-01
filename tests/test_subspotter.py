import io
from datetime import date, timedelta

import pytest

from subspotter.detect import clean_name, find_recurring, upcoming
from subspotter.statement import Payment, StatementError, parse_date, parse_pence, read_payments
from subspotter.web import SAMPLE, app


def monthly(name, amounts, day=5, year=2026):
    return [Payment(date(year, m, day), name, p) for m, p in enumerate(amounts, start=1)]


@pytest.mark.parametrize("text,expected", [
    ("£1,234.50", 123450), ("-9.99", -999), ("(9.99)", -999), ("", None), ("abc", None), ("NaN", None)])
def test_parse_pence(text, expected):
    assert parse_pence(text) == expected


def test_dates_are_read_day_first():
    assert parse_date("03/04/2026") == date(2026, 4, 3)
    assert parse_date("2026-04-03 10:15:00") == date(2026, 4, 3)
    assert parse_date("3 Apr 2026") == date(2026, 4, 3)
    assert parse_date("soon") is None


def test_signed_amount_column_ignores_income():
    got = read_payments("Date,Description,Amount\n01/01/2026,Shop,-5.00\n02/01/2026,Salary,2000\n")
    assert [(p.description, p.pence) for p in got] == [("Shop", 500)]


def test_paid_out_column_below_account_details():
    text = ("Account,Current\nSort code,00-00-00\nDate,Transaction description,Paid out,Paid in\n"
            "01 Jan 2026,Shop,£5.00,\n02 Jan 2026,Salary,,\"£2,000.00\"\n")
    assert [p.pence for p in read_payments(text)] == [500]


@pytest.mark.parametrize("text", ["", "a,b\n1,2\n", "Date,Description,Amount\n"])
def test_unreadable_files_give_a_clear_error(text):
    with pytest.raises(StatementError):
        read_payments(text)


def test_references_do_not_split_a_merchant():
    assert clean_name("CARD PAYMENT TO NETFLIX.COM 8841") == clean_name("Netflix.com 9127 GB")


def test_monthly_price_rise():
    [item] = find_recurring(monthly("Streamly", [999, 999, 999, 1299]))
    assert item.rhythm.name == "monthly"
    assert item.price_rise == (999, 1299)
    assert item.yearly_pence == 1299 * 12


def test_usage_bill_varies_and_is_not_a_price_rise():
    [item] = find_recurring(monthly("Power Co", [8000, 7400, 7900, 8300, 8800]))
    assert item.varies and item.price_rise is None
    assert item.expected_pence == 8000


def test_irregular_shopping_is_ignored():
    days = [2, 5, 19, 24, 51, 53, 80]
    shop = [Payment(date(2026, 1, 1) + timedelta(days=d), "Grocer", 900 + d * 37) for d in days]
    assert find_recurring(shop) == []


def test_membership_is_separated_from_shopping_at_the_same_company():
    other = [Payment(date(2026, 1, 9), "Megashop", 4210), Payment(date(2026, 2, 20), "Megashop", 1575)]
    [item] = find_recurring(monthly("Megashop", [899, 899, 899, 899]) + other)
    assert item.latest_pence == 899 and len(item.payments) == 4


def test_payment_that_ended_is_not_active_or_forecast():
    items = find_recurring(monthly("Old Gym", [2500, 2500, 2500])
                           + monthly("Phone", [1000] * 8, day=12))
    assert {i.name: i.active for i in items} == {"old gym": False, "phone": True}
    assert {i.name for _, i in upcoming(items, days=35)} == {"phone"}


def test_month_end_dates_are_clamped_then_recover():
    days = [date(2025, 10, 31), date(2025, 11, 30), date(2025, 12, 31), date(2026, 1, 31)]
    [item] = find_recurring([Payment(d, "Rent", 90000) for d in days])
    assert item.next_dates(3) == [date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_weekend_shift_does_not_move_the_forecast():
    days = [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1), date(2026, 3, 31)]
    [item] = find_recurring([Payment(d, "Insurer", 3000) for d in days])
    assert item.next_dates(1) == [date(2026, 5, 1)]


def test_weekly_forecast_lists_every_payment():
    pays = [Payment(date(2026, 1, 1) + timedelta(days=7 * i), "Veg Box", 1200) for i in range(5)]
    assert len(upcoming(find_recurring(pays), days=28)) == 4


@pytest.fixture
def client():
    return app.test_client()


def test_sample_report(client):
    page = client.get("/sample")
    assert page.status_code == 200 and b"Price rises" in page.data
    assert page.headers["Cache-Control"] == "no-store"


def test_upload_and_errors(client):
    def send(data, name="s.csv"):
        return client.post("/report", data={"statement": (io.BytesIO(data), name)})
    assert send(SAMPLE.read_bytes()).status_code == 200
    assert send(b"nonsense").status_code == 400
    assert client.post("/report").status_code == 400
    assert send(b"x" * (3 * 1024 * 1024)).status_code == 413


def test_descriptions_are_escaped(client):
    rows = "".join(f"2026-0{m}-05,<script>alert</script>,-5.00\n" for m in range(1, 5))
    data = ("Date,Description,Amount\n" + rows).encode()
    page = client.post("/report", data={"statement": (io.BytesIO(data), "<b>x.csv")})
    assert page.status_code == 200
    assert b"<script>" not in page.data.lower() and b"<b>x" not in page.data
