from calendar import monthrange
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BeforeValidator, EmailStr
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from expense_tracker.database import get_db
from expense_tracker.display import (
    category_tones,
    recent_months,
    ring_segments,
    rupees,
    short_rupees,
)
from expense_tracker.models import Category, Expense, User
from expense_tracker.security import hash_password, load_secret_key, verify_password

MAX_AMOUNT = 100_000_000  # rupees

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=load_secret_key())
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.filters["rupees"] = rupees
templates.env.filters["short_rupees"] = short_rupees
templates.env.globals["max_amount"] = MAX_AMOUNT


def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Return the logged-in user, or send the visitor to the login page."""
    user_id = request.session.get("user_id")
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def empty_to_none(value):
    """A filter left blank arrives as "", which means "not filtering"."""
    return None if value == "" else value


def user_categories(db: Session, user: User):
    query = select(Category).where(Category.user_id == user.id).order_by(Category.name)
    return db.scalars(query).all()


def monthly_totals(db: Session, user: User) -> dict:
    """Totals for each month ("2026-12"), newest first, split by category."""
    tones = category_tones(user_categories(db, user))
    month = func.strftime("%Y-%m", Expense.spent_on)
    query = (
        select(month, Category.id, Category.name, func.sum(Expense.amount_paise))
        .outerjoin(Category, Expense.category_id == Category.id)
        .where(Expense.user_id == user.id)
        .group_by(month, Category.id)
        .order_by(month.desc(), func.sum(Expense.amount_paise).desc())
    )
    months = {}
    for key, category_id, name, paise in db.execute(query):
        label = date.fromisoformat(f"{key}-01").strftime("%B %Y")
        entry = months.setdefault(key, {"label": label, "categories": [], "total": 0})
        tone = tones.get(category_id, "cx")
        item = {"id": category_id, "name": name or "No category", "paise": paise, "tone": tone}
        entry["categories"].append(item)
        entry["total"] += paise
    return months


def check_category(db: Session, user: User, category_id: int | None):
    """Refuse a category that doesn't exist or belongs to someone else."""
    if category_id is None:
        return
    category = db.get(Category, category_id)
    if category is None or category.user_id != user.id:
        raise HTTPException(status_code=404, detail="Category not found")


@app.get("/")
async def read_root():
    return {"message": "Expense Tracker"}


@app.get("/health")
async def health_check():
    return {"status": "OK!"}


@app.get("/expenses")
def list_expenses(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    category_id: Annotated[int | None, BeforeValidator(empty_to_none)] = None,
    date_from: Annotated[date | None, BeforeValidator(empty_to_none)] = None,
    date_to: Annotated[date | None, BeforeValidator(empty_to_none)] = None,
    duplicate_category: bool = False,
):
    query = select(Expense).where(Expense.user_id == user.id)
    if category_id is not None:
        query = query.where(Expense.category_id == category_id)
    if date_from is not None:
        query = query.where(Expense.spent_on >= date_from)
    if date_to is not None:
        query = query.where(Expense.spent_on <= date_to)
    expenses = db.scalars(query.order_by(Expense.spent_on.desc(), Expense.id.desc())).all()
    categories = user_categories(db, user)
    today = date.today()
    months = monthly_totals(db, user)
    empty_month = {"categories": [], "total": 0}
    this_month = months.get(today.strftime("%Y-%m"), empty_month)
    trend = recent_months(months, today)
    context = {
        "segments": ring_segments(this_month["categories"], this_month["total"]),
        "trend": trend,
        "previous": trend[-2],
        "month_start": today.replace(day=1),
        "month_end": today.replace(day=monthrange(today.year, today.month)[1]),
        "page": "expenses",
        "expenses": expenses,
        "categories": categories,
        "tones": category_tones(categories),
        "month_name": today.strftime("%B %Y"),
        "this_month": this_month,
        "category_id": category_id,
        "date_from": date_from,
        "date_to": date_to,
        "duplicate_category": duplicate_category,
    }
    return templates.TemplateResponse(request, "expenses.html", context)


@app.post("/categories")
def add_category(
    name: Annotated[str, Form(max_length=50)],
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    name = name.strip()
    if not name:
        return RedirectResponse("/expenses", status_code=303)
    if any(c.name.lower() == name.lower() for c in user_categories(db, user)):
        return RedirectResponse("/expenses?duplicate_category=true", status_code=303)
    db.add(Category(name=name, user_id=user.id))
    try:
        db.commit()
    except IntegrityError:  # saved by another request since the check above
        db.rollback()
        return RedirectResponse("/expenses?duplicate_category=true", status_code=303)
    return RedirectResponse("/expenses", status_code=303)


@app.post("/expenses")
def add_expense(
    amount: Annotated[Decimal, Form(gt=0, le=MAX_AMOUNT, decimal_places=2)],
    spent_on: Annotated[date, Form()],
    note: Annotated[str, Form(max_length=255)] = "",
    category_id: Annotated[int | None, Form()] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    check_category(db, user, category_id)
    expense = Expense(
        amount_paise=int(amount * 100),
        spent_on=spent_on,
        note=note,
        category_id=category_id,
        user_id=user.id,
    )
    db.add(expense)
    db.commit()
    return RedirectResponse("/expenses", status_code=303)


@app.post("/expenses/{expense_id}/delete")
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    expense = db.get(Expense, expense_id)
    if expense is None or expense.user_id != user.id:
        raise HTTPException(status_code=404, detail="Expense not found")
    db.delete(expense)
    db.commit()
    return RedirectResponse("/expenses", status_code=303)


@app.get("/expenses/{expense_id}/edit")
def edit_page(
    expense_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    expense = db.get(Expense, expense_id)
    if expense is None or expense.user_id != user.id:
        raise HTTPException(status_code=404, detail="Expense not found")
    context = {
        "expense": expense,
        "categories": user_categories(db, user),
        "page": "expenses",
    }
    return templates.TemplateResponse(request, "edit.html", context)


@app.post("/expenses/{expense_id}/edit")
def edit_expense(
    expense_id: int,
    amount: Annotated[Decimal, Form(gt=0, le=MAX_AMOUNT, decimal_places=2)],
    spent_on: Annotated[date, Form()],
    note: Annotated[str, Form(max_length=255)] = "",
    category_id: Annotated[int | None, Form()] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    expense = db.get(Expense, expense_id)
    if expense is None or expense.user_id != user.id:
        raise HTTPException(status_code=404, detail="Expense not found")
    check_category(db, user, category_id)
    expense.category_id = category_id
    expense.amount_paise = int(amount * 100)
    expense.spent_on = spent_on
    expense.note = note
    db.commit()
    return RedirectResponse("/expenses", status_code=303)


@app.get("/signup")
def signup_page(request: Request, created: bool = False):
    return templates.TemplateResponse(request, "signup.html", {"created": created})


@app.post("/signup")
def signup(
    request: Request,
    email: Annotated[EmailStr, Form(max_length=255)],
    password: Annotated[str, Form(min_length=8, max_length=128)],
    db: Session = Depends(get_db),
):
    email = email.lower()
    db.add(User(email=email, password_hash=hash_password(password)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return templates.TemplateResponse(
            request,
            "signup.html",
            {"error": "That email already has an account. Use a different email.", "email": email},
            status_code=409,
        )
    return RedirectResponse("/signup?created=true", status_code=303)


@app.get("/login")
def login_page(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    user = db.get(User, user_id) if user_id else None
    return templates.TemplateResponse(request, "login.html", {"user": user})


@app.post("/login")
def login(
    request: Request,
    email: Annotated[str, Form(max_length=255)],
    password: Annotated[str, Form(max_length=128)],
    db: Session = Depends(get_db),
):
    email = email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Wrong email or password. Try again.", "email": email},
            status_code=401,
        )
    request.session.clear()
    request.session["user_id"] = user.id
    return RedirectResponse("/login", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/summary")
def summary(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    context = {"months": monthly_totals(db, user).values(), "page": "summary"}
    return templates.TemplateResponse(request, "summary.html", context)
