"""Landing page, dashboard and client feedback."""
from flask import Blueprint, g, render_template

from .helpers import all_categories
from .models import Project, Proposal, Review, User, db
from .security import login_required

bp = Blueprint("main", __name__)


def _count(model, *where):
    return db.session.scalar(db.select(db.func.count()).select_from(model).where(*where))


def _activity_bars(categories):
    """Freelancers plus open projects per category, scaled for the landing chart."""
    counts = {category.id: 0 for category in categories}
    for user in db.session.scalars(db.select(User).where(User.user_type == "freelancer")):
        for category in user.categories:
            counts[category.id] += 1
    for category_id in db.session.scalars(
        db.select(Project.category_id).where(Project.status == "open")
    ):
        counts[category_id] += 1
    top = max(counts.values(), default=0) or 1
    return [
        {"name": c.category_name, "count": counts[c.id],
         "height": max(4, round(100 * counts[c.id] / top))}
        for c in categories
    ]


def _pipeline():
    """Share of all projects that reached each stage."""
    total = _count(Project) or 1
    stages = (
        ("Open", _count(Project, Project.status == "open")),
        ("Hired", _count(Project, Project.status == "in_progress")),
        ("Completed", _count(Project, Project.status == "completed")),
        ("Reviewed", _count(Review)),
    )
    return [(label, round(100 * value / total)) for label, value in stages]


@bp.route("/")
def home():
    categories = all_categories()
    rating = db.session.scalar(db.select(db.func.avg(Review.rating)))
    return render_template(
        "home.html",
        categories=categories,
        bars=_activity_bars(categories),
        pipeline=_pipeline(),
        stats={
            "freelancers": _count(User, User.user_type == "freelancer"),
            "open": _count(Project, Project.status == "open"),
            "completed": _count(Project, Project.status == "completed"),
            "rating": round(float(rating), 1) if rating else None,
        },
    )


@bp.route("/reviews")
def reviews():
    items = db.session.scalars(db.select(Review).order_by(Review.id.desc()).limit(60)).all()
    average, total = db.session.execute(
        db.select(db.func.avg(Review.rating), db.func.count(Review.id))
    ).one()
    by_stars = dict(db.session.execute(
        db.select(Review.rating, db.func.count()).group_by(Review.rating)
    ).all())
    return render_template(
        "reviews.html", reviews=items, total=total,
        average=round(float(average), 1) if average else None, by_stars=by_stars,
    )


@bp.route("/dashboard")
@login_required
def dashboard():
    user = g.user
    completeness, missing = user.completeness
    context = {"completeness": completeness, "missing": missing}

    if user.is_freelancer:
        proposals = db.session.scalars(
            db.select(Proposal).where(Proposal.freelancer_id == user.id).order_by(Proposal.id.desc())
        ).all()
        jobs = db.session.scalars(
            db.select(Project).where(Project.freelancer_id == user.id).order_by(Project.id.desc())
        ).all()
        matching = []
        if user.categories:
            applied = {p.project_id for p in proposals}
            matching = [
                p for p in db.session.scalars(
                    db.select(Project)
                    .where(Project.status == "open",
                           Project.category_id.in_([c.id for c in user.categories]))
                    .order_by(Project.id.desc()).limit(20)
                ) if p.id not in applied
            ][:4]
        context.update(
            proposals=proposals, jobs=jobs, matching=matching,
            stats=[
                ("Pending proposals", sum(p.status == "pending" for p in proposals)),
                ("Active jobs", sum(j.status == "in_progress" for j in jobs)),
                ("Completed", sum(j.status == "completed" for j in jobs)),
                ("Rating", user.rating or "—"),
            ],
        )
    else:
        projects = db.session.scalars(
            db.select(Project).where(Project.client_id == user.id).order_by(Project.id.desc())
        ).all()
        context.update(
            projects=projects, saved=user.saved,
            stats=[
                ("Open projects", sum(p.status == "open" for p in projects)),
                ("In progress", sum(p.status == "in_progress" for p in projects)),
                ("Completed", sum(p.status == "completed" for p in projects)),
                ("Proposals to review", sum(
                    pr.status == "pending" for p in projects if p.status == "open" for pr in p.proposals
                )),
            ],
        )
    return render_template("dashboard.html", **context)
