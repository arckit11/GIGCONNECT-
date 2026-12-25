"""Freelancer directory, public profiles and profile editing."""
from flask import (Blueprint, abort, current_app, flash, g, make_response,
                   redirect, render_template, request, url_for)

from .helpers import all_categories, clean_url, field, int_field, like
from .models import Category, PortfolioItem, Review, User, db
from .security import login_required, login_user, rate_limit, role_required

bp = Blueprint("people", __name__)

PER_PAGE = 9
SORTS = {
    "rating": "Top rated",
    "newest": "Newest",
    "rate_low": "Rate: low to high",
    "rate_high": "Rate: high to low",
}


def freelancer_query(q="", category=None, max_rate=None, available=False, sort="rating"):
    query = db.select(User).where(User.user_type == "freelancer")
    for word in q.split()[:6]:
        term = like(word)
        query = query.where(db.or_(*(
            column.ilike(term, escape="!")
            for column in (User.name, User.headline, User.bio, User.skills, User.location)
        )))
    if category:
        query = query.where(User.categories.any(Category.id == category))
    if max_rate:
        query = query.where(User.hourly_rate <= max_rate)
    if available:
        query = query.where(User.available.is_(True))

    if sort == "rate_low":
        return query.order_by(User.hourly_rate.is_(None), User.hourly_rate, User.id)
    if sort == "rate_high":
        return query.order_by(User.hourly_rate.is_(None), User.hourly_rate.desc(), User.id)
    if sort == "newest":
        return query.order_by(User.id.desc())
    ratings = (
        db.select(Review.freelancer_id, db.func.avg(Review.rating).label("avg"),
                  db.func.count().label("n"))
        .group_by(Review.freelancer_id).subquery()
    )
    return query.outerjoin(ratings, ratings.c.freelancer_id == User.id).order_by(
        db.func.coalesce(ratings.c.avg, 0).desc(),
        db.func.coalesce(ratings.c.n, 0).desc(),
        User.id.desc(),
    )


def render_listing(page_template, partial_template, **context):
    """Full page normally; just the results when the live filter asks."""
    partial = request.headers.get("X-Partial") == "1"
    response = make_response(render_template(partial_template if partial else page_template, **context))
    response.headers["Vary"] = "X-Partial"
    if partial:
        response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/freelancers")
def directory():
    args = request.args
    filters = {
        "q": args.get("q", "").strip()[:80],
        "category": args.get("category", type=int),
        "max_rate": args.get("max_rate", type=int),
        "available": args.get("available") == "1",
        "sort": args.get("sort") if args.get("sort") in SORTS else "rating",
    }
    page = db.paginate(freelancer_query(**filters), per_page=PER_PAGE, error_out=False)
    return render_listing(
        "freelancers.html", "_freelancer_results.html",
        page=page, filters=filters, sorts=SORTS, categories=all_categories(),
    )


@bp.route("/freelancers/<username>")
def profile(username):
    user = db.session.scalar(
        db.select(User).where(User.username == username.lower(), User.user_type == "freelancer")
    ) or abort(404)
    return render_template("profile.html", person=user)


@bp.post("/freelancers/<int:user_id>/save")
@role_required("client")
def toggle_save(user_id):
    person = db.session.get(User, user_id)
    if not person or not person.is_freelancer:
        abort(404)
    if person in g.user.saved:
        g.user.saved.remove(person)
        saved = False
    else:
        g.user.saved.append(person)
        saved = True
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"saved": saved}
    return redirect(url_for("people.profile", username=person.username))


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def edit_profile():
    user = g.user
    errors = {}
    if request.method == "POST":
        name = field("name", 80)
        website = clean_url(field("home"))
        rate = int_field("hourly_rate", 1, 10000)
        if len(name) < 2:
            errors["name"] = "Enter your name."
        if website is None:
            errors["home"] = "Enter a valid web address, like example.com."
        if user.is_freelancer and field("hourly_rate") and rate is None:
            errors["hourly_rate"] = "Enter a whole number between 1 and 10,000."

        values = {
            "name": name,
            "headline": field("headline", 120),
            "location": field("location", 80),
            "bio": field("bio", 2000),
        }
        for key, value in values.items():
            setattr(user, key, value)
        user.home = website if website is not None else field("home")
        if user.is_freelancer:
            skills = []
            for skill in field("skills", 1000).split(","):
                skill = " ".join(skill.split())[:30]
                if skill and skill.lower() not in (s.lower() for s in skills):
                    skills.append(skill)
            user.skills = ",".join(skills[:12])
            user.hourly_rate = rate
            user.available = bool(request.form.get("available"))
            chosen = [int(c) for c in request.form.getlist("categories") if c.isdigit()]
            user.categories = [c for c in all_categories() if c.id in chosen]

        if not errors:
            db.session.commit()
            flash("Profile saved.", "success")
            return redirect(url_for("people.edit_profile"))
        # Render the submitted values back without persisting them.
        with db.session.no_autoflush:
            html = render_template("settings.html", errors=errors, categories=all_categories())
        db.session.rollback()
        return html, 422

    return render_template("settings.html", errors=errors, categories=all_categories())


@bp.post("/settings/portfolio")
@role_required("freelancer")
def add_portfolio():
    title = field("title", 100)
    url = clean_url(field("url"))
    if not title:
        flash("Give the portfolio item a title.", "error")
    elif url is None:
        flash("That link isn't a valid web address.", "error")
    elif len(g.user.portfolio) >= 12:
        flash("You can list up to 12 portfolio items.", "error")
    else:
        g.user.portfolio.append(
            PortfolioItem(title=title, url=url, description=field("description", 500))
        )
        db.session.commit()
        flash("Portfolio item added.", "success")
    return redirect(url_for("people.edit_profile") + "#portfolio")


@bp.post("/settings/portfolio/<int:item_id>/delete")
@role_required("freelancer")
def delete_portfolio(item_id):
    item = db.session.get(PortfolioItem, item_id)
    if not item or item.user_id != g.user.id:
        abort(404)
    g.user.portfolio.remove(item)
    db.session.commit()
    flash("Portfolio item removed.", "info")
    return redirect(url_for("people.edit_profile") + "#portfolio")


@bp.post("/settings/password")
@login_required
def change_password():
    from .auth import password_error

    new = request.form.get("new_password", "")
    if not rate_limit(current_app, "password", 8, 300):
        flash("Too many attempts. Please wait a few minutes.", "error")
    elif not g.user.check_password(request.form.get("current_password", "")):
        flash("Your current password is incorrect.", "error")
    elif problem := password_error(new):
        flash(f"New password: {problem}", "error")
    else:
        g.user.set_password(new)
        db.session.commit()
        login_user(g.user)
        flash("Password changed.", "success")
    return redirect(url_for("people.edit_profile") + "#security")


@bp.route("/api/username-available")
def username_available():
    from .auth import USERNAME_RE

    if not rate_limit(current_app, "username", 60, 60):
        return {"error": "Slow down."}, 429
    name = request.args.get("u", "").strip().lower()
    if not USERNAME_RE.match(name):
        return {"available": False, "reason": "3–30 characters: letters, numbers or underscores."}
    taken = db.session.scalar(db.select(User.id).where(User.username == name))
    return {"available": not taken, "reason": "That username is taken." if taken else "Username is available."}
