# Expense tracker

A small web app for recording expenses, built with FastAPI, SQLAlchemy, SQLite and Jinja2.

## Features

- Accounts with hashed passwords
- Add, edit and delete expenses
- Your own categories, with filters by category and date
- Monthly totals by category

## Run it

You need [uv](https://docs.astral.sh/uv/). Run every command from this folder, because
the database path is relative to it.

```powershell
uv sync                      # install dependencies
uv run alembic upgrade head  # create or update the database
uv run fastapi dev src/expense_tracker/main.py
```

Then open http://127.0.0.1:8000/signup to create an account.

## Test it

```powershell
uv run pytest
```

Tests use an in-memory database and never touch `expenses.db`.

## Change the database tables

Edit `src/expense_tracker/models.py`, then:

```powershell
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

## Notes

- Money is stored as whole paise: ₹12.50 is saved as `1250`.
- `expenses.db` (your data) and `.secret_key` (signs login cookies) are not committed.
- This setup is for local use. It has not been hardened for hosting on the internet.
