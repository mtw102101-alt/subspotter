# SubSpotter

Upload a bank statement and see every subscription and bill in it, what each one costs a year, which have gone up in price, and what's due in the next 30 days.

There is nothing to type in and no bank login. The statement is read in memory and never saved.

## Run it

Needs Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m subspotter
```

Open http://127.0.0.1:5050 and choose **Try it with a made-up statement**, or upload your own CSV.

There is a command-line version too:

```bash
python -m subspotter statement.csv --days 60
```

## How it finds recurring payments

1. **Reads the file.** It works out which columns hold the date, description and amount, including banks that use separate "paid out" and "paid in" columns. Dates are read day first.
2. **Cleans the names.** Reference numbers and phrases like "card payment to" are removed, so the same company matches each time.
3. **Looks for a rhythm.** The gaps between payments must fit weekly, fortnightly, monthly, quarterly or yearly, with some slack for weekends and short months.
4. **Checks the amounts.** Small changes are allowed, so price rises and energy bills still count. If a company takes both a membership and one-off purchases, each exact amount is checked separately.

## Limits

- Most payments must appear at least three times (weekly and fortnightly four times, yearly twice).
- A price jump of more than 35% in one go can hide a subscription.
- A habit that is regular enough, such as the same purchase every week, will look like a subscription.
- Amounts are shown in pounds.
- It is meant to be run on your own computer. Add sign-in and HTTPS before putting it on the internet.

## Tests

```bash
pip install pytest
python -m pytest
```

## Layout

```text
subspotter/statement.py   reads bank CSVs
subspotter/detect.py      finds recurring payments and forecasts them
subspotter/web.py         web app
subspotter/__main__.py    command line
scripts/make_sample.py    generates the fictional sample statement
tests/                    tests
```

Built with Claude as an AI coding assistant.
