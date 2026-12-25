"""GigConnect application factory."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, render_template, request

from .models import Category, db
from .security import init_security

CATEGORIES = [
    "Web Development",
    "App Development",
    "Game Development",
    "Graphic Design",
    "Content Writing",
    "UI/UX Design",
]


def _secret_key(instance_path):
    """Use SECRET_KEY if set, otherwise generate one and keep it in instance/."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = Path(instance_path) / "secret_key"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text()
    key = secrets.token_hex(32)
    with os.fdopen(fd, "w") as handle:
        handle.write(key)
    return key


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL")
        or f"sqlite:///{Path(app.instance_path) / 'gigconnect.db'}",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        MAX_CONTENT_LENGTH=256 * 1024,
    )
    app.config.update(config or {})
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _secret_key(app.instance_path)

    db.init_app(app)
    init_security(app)

    from . import auth, main, messages, people, projects
    for module in (main, auth, people, projects, messages):
        app.register_blueprint(module.bp)

    from .helpers import init_helpers
    from .seed import register_commands
    init_helpers(app)
    register_commands(app)

    for code, title, text in (
        (400, "That didn't go through", "Your session may have expired. Reload the page and try again."),
        (403, "Not allowed", "You don't have access to this page."),
        (404, "Page not found", "The page you're looking for doesn't exist or has moved."),
        (413, "Too much data", "That submission is too large."),
        (500, "Something broke", "An unexpected error happened on our side."),
    ):
        def handler(error, code=code, title=title, text=text):
            if code == 500:
                db.session.rollback()
            if request.path.startswith("/api/"):
                return {"error": title}, code
            return render_template("error.html", code=code, title=title, text=text), code
        app.register_error_handler(code, handler)

    with app.app_context():
        db.create_all()
        existing = set(db.session.scalars(db.select(Category.category_name)))
        db.session.add_all(Category(category_name=n) for n in CATEGORIES if n not in existing)
        db.session.commit()

    return app
