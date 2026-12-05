from sqlalchemy import select

from expense_tracker.models import Category, Expense


def add(client, amount="5", spent_on="2026-12-05", note="", category_id=""):
    data = {"amount": amount, "spent_on": spent_on, "note": note, "category_id": category_id}
    return client.post("/expenses", data=data)


def test_add_stores_paise_and_shows_rupees(alice, db):
    page = add(alice, amount="12.50", note="tea")
    assert db.scalar(select(Expense)).amount_paise == 1250
    assert "₹12.50" in page.text


def test_edit_changes_the_same_row(alice, db):
    add(alice)
    data = {"amount": "7.25", "spent_on": "2026-12-01", "note": "bus"}
    alice.post("/expenses/1/edit", data=data)
    expense = db.scalars(select(Expense)).one()
    assert (expense.amount_paise, expense.note) == (725, "bus")


def test_delete_removes_the_row(alice, db):
    add(alice)
    alice.post("/expenses/1/delete")
    assert db.scalars(select(Expense)).all() == []


def test_bad_values_are_refused(alice, db):
    assert add(alice, amount="-1").status_code == 422
    assert add(alice, amount="1e20").status_code == 422
    assert add(alice, amount="100000000.01").status_code == 422
    assert add(alice, note="x" * 256).status_code == 422
    assert db.scalars(select(Expense)).all() == []


def test_users_cannot_see_or_change_each_others_expenses(alice, bob, db):
    add(alice, note="alice-only")
    assert "alice-only" not in bob.get("/expenses").text
    assert bob.get("/expenses/1/edit").status_code == 404
    assert bob.post("/expenses/1/delete").status_code == 404
    data = {"amount": "1", "spent_on": "2026-12-05"}
    assert bob.post("/expenses/1/edit", data=data).status_code == 404
    assert db.scalar(select(Expense)).amount_paise == 500


def test_duplicate_category_is_refused_in_any_case(alice, db):
    alice.post("/categories", data={"name": " Food "})
    page = alice.post("/categories", data={"name": "food"})
    assert "You already have that category." in page.text
    assert [c.name for c in db.scalars(select(Category))] == ["Food"]


def test_cannot_use_another_users_category(alice, bob):
    alice.post("/categories", data={"name": "Food"})
    assert add(bob, category_id="1").status_code == 404


def test_filter_by_category_and_date(alice):
    alice.post("/categories", data={"name": "Food"})
    add(alice, note="n-lunch", spent_on="2026-12-01", category_id="1")
    add(alice, note="n-bus", spent_on="2026-12-05")

    by_category = alice.get("/expenses?category_id=1&date_from=&date_to=").text
    assert "n-lunch" in by_category and "n-bus" not in by_category

    by_date = alice.get("/expenses?category_id=&date_from=2026-12-02").text
    assert "n-bus" in by_date and "n-lunch" not in by_date


def test_summary_totals_only_my_expenses_by_month(alice, bob):
    add(alice, amount="0.10", spent_on="2026-12-01")
    add(alice, amount="0.20", spent_on="2026-12-31")
    add(alice, amount="50", spent_on="2026-11-30")
    add(bob, amount="999", spent_on="2026-12-02")

    page = alice.get("/summary").text
    assert "December 2026" in page and "November 2026" in page
    assert "₹0.30" in page and "₹50.00" in page
    assert "999" not in page


def test_list_shows_a_total_for_each_month(alice):
    add(alice, amount="100", spent_on="2026-12-01")
    add(alice, amount="25.50", spent_on="2026-12-05")
    add(alice, amount="40", spent_on="2026-11-30")

    page = alice.get("/expenses").text
    assert "December 2026" in page and "₹125.50" in page
    assert "November 2026" in page and "₹40.00" in page
