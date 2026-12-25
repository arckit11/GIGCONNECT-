"""Form parsing and template helpers."""
from os.path import getmtime
from urllib.parse import urlsplit

from flask import current_app, g, request, url_for

from .models import Category, Message, db, utcnow


def field(name, maximum=255):
    return request.form.get(name, "").strip()[:maximum]


def int_field(name, low, high):
    """Return an int within range, or None."""
    try:
        value = int(request.form.get(name, "").strip())
    except ValueError:
        return None
    return value if low <= value <= high else None


def clean_url(value):
    """Return a normalised http(s) URL, '' for empty input, or None if invalid."""
    value = value.strip()
    if not value:
        return ""
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or "." not in parts.netloc or " " in value:
        return None
    return value if len(value) <= 255 else None


def all_categories():
    return db.session.scalars(db.select(Category).order_by(Category.id)).all()


def like(term):
    """Escape LIKE wildcards in user input."""
    escaped = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def unread_count(user):
    return db.session.scalar(
        db.select(db.func.count(Message.id)).where(
            Message.recipient_id == user.id, Message.read_at.is_(None)
        )
    )


def timeago(moment):
    seconds = max(0, int((utcnow() - moment).total_seconds()))
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{seconds // 60} min ago"
    if seconds < 86400:
        return f"{seconds // 3600} hr ago"
    days = seconds // 86400
    if days < 30:
        return f"{days} day{'s' if days != 1 else ''} ago"
    return moment.strftime("%d %b %Y")


def static_url(filename):
    """Static URL with an mtime query so browsers pick up changes."""
    path = f"{current_app.static_folder}/{filename}"
    try:
        version = int(getmtime(path))
    except OSError:
        version = 0
    return url_for("static", filename=filename, v=version)


def init_helpers(app):
    app.jinja_env.filters["timeago"] = timeago
    app.jinja_env.filters["money"] = lambda value: f"${value:,}"
    app.jinja_env.globals["static_url"] = static_url

    @app.context_processor
    def inject():
        user = g.get("user")
        return {
            "current_user": user,
            "unread": unread_count(user) if user else 0,
            "now_year": utcnow().year,
        }
