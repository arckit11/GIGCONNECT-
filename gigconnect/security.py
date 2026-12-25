"""CSRF protection, login guards, rate limiting and security headers."""
import hmac
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from .models import User, db


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def login_user(user, remember=False):
    session.clear()
    session["user_id"] = user.id
    session["auth"] = password_fingerprint(user)
    session.permanent = remember


def password_fingerprint(user):
    """Changes with the password, so a password change ends other sessions."""
    return user.password_hash[-16:]


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return {"error": "Please sign in first."}, 401
            flash("Please sign in to continue.", "info")
            target = request.full_path.rstrip("?") if request.method == "GET" else None
            return redirect(url_for("auth.login", next=target))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user.user_type != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def safe_next(target):
    """Only follow same-site relative redirects."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parts = urlsplit(target)
    return None if parts.scheme or parts.netloc else target


def content_security_policy():
    policy = {
        "default-src": "'self'",
        "img-src": "'self' data:",
        "script-src": "'self'",
        "style-src": "'self' https://fonts.googleapis.com",
        "style-src-attr": "'unsafe-inline'",  # per-element reveal delays and bar sizes
        "font-src": "https://fonts.gstatic.com",
        "frame-ancestors": "'none'",
        "base-uri": "'self'",
        "form-action": "'self'",
    }
    if request.endpoint == "main.home":
        assets = "https://api.getlayers.ai"
        policy.update({
            "img-src": f"'self' data: blob: {assets}",
            "script-src": f"'self' 'nonce-{g.get('csp_nonce', '')}' https://unpkg.com 'wasm-unsafe-eval'",
            "connect-src": f"'self' blob: data: {assets} https://www.gstatic.com",
            "worker-src": "blob:",
        })
    return "; ".join(f"{key} {value}" for key, value in policy.items())


class RateLimiter:
    """Small in-memory sliding window. Per process; use a shared store if scaled out."""

    def __init__(self):
        self.hits = defaultdict(deque)

    def allow(self, key, limit, window):
        now = time.monotonic()
        queue = self.hits[key]
        while queue and queue[0] <= now - window:
            queue.popleft()
        if len(queue) >= limit:
            return False
        queue.append(now)
        return True


def client_ip():
    """The visitor's address. Behind Render's proxy, remote_addr is the proxy's."""
    if current_app.config["BEHIND_PROXY"]:
        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        return request.headers.get("CF-Connecting-IP") or forwarded or request.remote_addr
    return request.remote_addr


def rate_limit(app, name, limit, window, key=None):
    """True if this client (or `key`, when given) may perform `name` again."""
    limiter = app.extensions["rate_limiter"]
    return limiter.allow((name, key or client_ip()), limit, window)


def init_security(app):
    app.extensions["rate_limiter"] = RateLimiter()

    @app.before_request
    def load_user():
        g.user = None
        if request.endpoint == "static":
            return
        user_id = session.get("user_id")
        if user_id is not None:
            user = db.session.get(User, user_id)
            if user and session.get("auth") == password_fingerprint(user):
                g.user = user
            else:
                session.clear()

    @app.before_request
    def check_csrf():
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return
        sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
            abort(400)

    @app.before_request
    def nonce():
        g.csp_nonce = secrets.token_urlsafe(16)

    @app.after_request
    def headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy", content_security_policy())
        return response

    app.jinja_env.globals["csrf_token"] = csrf_token
