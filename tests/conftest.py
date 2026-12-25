import os
import re

import pytest

from gigconnect import create_app
from gigconnect.models import Category, User, db


@pytest.fixture
def app(tmp_path):
    # TEST_DATABASE_URL points the suite at another server; its tables are WIPED.
    url = os.environ.get("TEST_DATABASE_URL")
    config = {
        "TESTING": True,
        "SECRET_KEY": "test",
        "SQLALCHEMY_DATABASE_URI": url or f"sqlite:///{tmp_path / 'test.db'}",
    }
    app = create_app(config)
    if url:
        with app.app_context():
            db.drop_all()
        app = create_app(config)
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


class Browser:
    """Test client that carries the CSRF token like the real forms do."""

    def __init__(self, app):
        self.client = app.test_client()

    def token(self):
        html = self.client.get("/login", follow_redirects=True).get_data(as_text=True)
        return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)

    def get(self, *args, **kwargs):
        return self.client.get(*args, **kwargs)

    def post(self, url, data=None, **kwargs):
        if "json" in kwargs:
            kwargs.setdefault("headers", {})["X-CSRF-Token"] = self.token()
        else:
            data = {**(data or {}), "csrf_token": self.token()}
        return self.client.post(url, data=data, **kwargs)

    def register(self, username, role="client", password="password123"):
        return self.post("/register", {
            "role": role, "name": username.title(), "email": f"{username}@example.com",
            "username": username, "password": password,
        })


@pytest.fixture
def browser(app):
    return lambda: Browser(app)


@pytest.fixture
def person(app, browser):
    """Register a user and return their signed-in browser."""
    def make(username, role="client"):
        b = browser()
        assert b.register(username, role).status_code == 302
        return b
    return make


@pytest.fixture
def lookup(app):
    def find(username):
        with app.app_context():
            return db.session.scalar(db.select(User.id).where(User.username == username))
    return find


@pytest.fixture
def category_id(app):
    with app.app_context():
        return db.session.scalar(db.select(Category.id).order_by(Category.id))
