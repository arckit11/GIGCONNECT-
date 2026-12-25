"""Sign up, sign in, sign out and password reset."""
import re

from flask import (Blueprint, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from .helpers import field
from .models import User, db
from .security import login_user, password_fingerprint, rate_limit, safe_next

bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8
RESET_MAX_AGE = 3600


def password_error(password):
    if len(password) < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters."
    if len(password) > 128:
        return "Use at most 128 characters."
    return None


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("main.dashboard"))
    errors = {}
    role = request.values.get("role")
    form = {"name": "", "email": "", "username": "", "role": role if role == "freelancer" else "client"}

    if request.method == "POST":
        form.update(
            name=field("name", 80),
            email=field("email").lower(),
            username=field("username", 40).lower(),
        )
        password = request.form.get("password", "")
        if not rate_limit(current_app, "register", 10, 600):
            errors["form"] = "Too many sign-up attempts. Please try again in a few minutes."
        if len(form["name"]) < 2:
            errors["name"] = "Enter your name."
        if not EMAIL_RE.match(form["email"]):
            errors["email"] = "Enter a valid email address."
        elif db.session.scalar(db.select(User.id).where(User.email == form["email"])):
            errors["email"] = "An account with this email already exists."
        if not USERNAME_RE.match(form["username"]):
            errors["username"] = "3–30 characters: letters, numbers or underscores."
        elif db.session.scalar(db.select(User.id).where(User.username == form["username"])):
            errors["username"] = "That username is taken."
        if problem := password_error(password):
            errors["password"] = problem

        if not errors:
            user = User(
                name=form["name"], email=form["email"],
                username=form["username"], user_type=form["role"],
            )
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                errors["form"] = "That username or email was just taken. Please try another."
            else:
                login_user(user)
                flash(f"Welcome to GigConnect, {user.name}! Finish your profile to get noticed.", "success")
                return redirect(url_for("people.edit_profile"))

    return render_template("register.html", form=form, errors=errors), (422 if errors else 200)


@bp.route("/login", methods=["GET", "POST"])
def login():
    target = safe_next(request.values.get("next"))
    if g.user:
        return redirect(target or url_for("main.dashboard"))
    error, identifier = None, ""

    if request.method == "POST":
        identifier = field("identifier").lower()
        password = request.form.get("password", "")
        # Per address, and per account so a forged address can't be used to guess forever.
        if not (rate_limit(current_app, "login", 10, 300)
                and rate_limit(current_app, "login-account", 20, 300, key=identifier or "-")):
            error = "Too many attempts. Please wait a few minutes and try again."
            return render_template("login.html", error=error, identifier=identifier, next=target), 429
        user = db.session.scalar(
            db.select(User).where(db.or_(User.username == identifier, User.email == identifier))
        )
        if user and user.check_password(password):
            login_user(user, remember=bool(request.form.get("remember")))
            flash(f"Welcome back, {user.name}.", "success")
            return redirect(target or url_for("main.dashboard"))
        error = "Incorrect username or password."

    return (
        render_template("login.html", error=error, identifier=identifier, next=target),
        401 if error else 200,
    )


@bp.post("/logout")
def logout():
    session.clear()
    flash("You've been signed out.", "info")
    return redirect(url_for("main.home"))


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="password-reset")


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = False
    if request.method == "POST":
        email = field("email").lower()
        user = db.session.scalar(db.select(User).where(User.email == email))
        if user and rate_limit(current_app, "forgot", 5, 600):
            token = _serializer().dumps([user.id, password_fingerprint(user)])
            link = url_for("auth.reset", token=token, _external=True)
            # No mail server is configured, so the operator reads the link from the log.
            current_app.logger.warning("Password reset link for %s: %s", user.username, link)
        sent = True  # Same response either way, so accounts can't be probed.
    return render_template("forgot.html", sent=sent)


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    try:
        user_id, fingerprint = _serializer().loads(token, max_age=RESET_MAX_AGE)
    except (BadSignature, ValueError):
        user_id, fingerprint = None, None
    user = db.session.get(User, user_id) if user_id else None
    if not user or password_fingerprint(user) != fingerprint:
        flash("That reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot"))

    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        error = password_error(password)
        if not error:
            user.set_password(password)
            db.session.commit()
            session.clear()
            flash("Password updated. Sign in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("reset.html", error=error), (422 if error else 200)
