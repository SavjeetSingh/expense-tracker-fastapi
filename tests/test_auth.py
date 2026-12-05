from sqlalchemy import select

from expense_tracker.models import User

DETAILS = {"email": "a@example.com", "password": "secret123"}


def test_signup_stores_a_hash_not_the_password(make_client, db):
    make_client().post("/signup", data=DETAILS)
    user = db.scalar(select(User))
    assert user.password_hash.startswith("$argon2id$")


def test_signup_refuses_a_used_email_in_any_case(make_client):
    client = make_client()
    client.post("/signup", data=DETAILS)
    response = client.post("/signup", data={**DETAILS, "email": "A@Example.com"})
    assert response.status_code == 409


def test_signup_refuses_a_short_password(make_client):
    response = make_client().post("/signup", data={**DETAILS, "password": "short"})
    assert response.status_code == 422


def test_wrong_password_is_refused(make_client):
    client = make_client()
    client.post("/signup", data=DETAILS)
    response = client.post("/login", data={**DETAILS, "password": "wrong-one"})
    assert response.status_code == 401


def test_account_without_a_real_hash_cannot_log_in(make_client, db):
    db.add(User(email="demo@example.com", password_hash="not-set"))
    db.commit()
    details = {"email": "demo@example.com", "password": "not-set"}
    assert make_client().post("/login", data=details).status_code == 401


def test_logout_ends_the_session(alice):
    alice.post("/logout")
    response = alice.get("/expenses", follow_redirects=False)
    assert response.headers["location"] == "/login"


def test_pages_require_login(make_client):
    client = make_client()
    for method, url in [
        ("get", "/expenses"),
        ("post", "/expenses"),
        ("get", "/expenses/1/edit"),
        ("post", "/expenses/1/edit"),
        ("post", "/expenses/1/delete"),
        ("post", "/categories"),
        ("get", "/summary"),
    ]:
        data = {"amount": "5", "spent_on": "2026-12-05", "name": "x"}
        kwargs = {"data": data} if method == "post" else {}
        response = getattr(client, method)(url, follow_redirects=False, **kwargs)
        assert (response.status_code, response.headers["location"]) == (303, "/login"), url
