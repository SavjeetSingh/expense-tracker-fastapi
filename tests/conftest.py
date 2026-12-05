"""Shared test setup. Tests use an in-memory database, never expenses.db."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from expense_tracker.database import Base, get_db
from expense_tracker.main import app


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def make_client(db):
    """Return a new browser-like client; pass an email to get a logged-in one."""

    def override_get_db():
        with Session(db.get_bind()) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    def make(email=None):
        client = TestClient(app)
        if email:
            details = {"email": email, "password": "secret123"}
            client.post("/signup", data=details)
            client.post("/login", data=details)
        return client

    yield make
    app.dependency_overrides.clear()


@pytest.fixture
def alice(make_client):
    return make_client("alice@example.com")


@pytest.fixture
def bob(make_client):
    return make_client("bob@example.com")
