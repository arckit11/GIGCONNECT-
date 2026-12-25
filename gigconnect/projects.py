"""Projects, proposals and reviews.

Lifecycle: open -> in_progress (client accepts a proposal) -> completed (client
confirms, then may review). A client can cancel while open or in progress.
"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)
from sqlalchemy.exc import IntegrityError

from .helpers import all_categories, field, int_field, like
from .models import Project, Proposal, Review, db
from .people import render_listing
from .security import login_required, role_required

bp = Blueprint("projects", __name__, url_prefix="/projects")

PER_PAGE = 8
SORTS = {"newest": "Newest", "budget_high": "Budget: high to low", "budget_low": "Budget: low to high"}


@bp.route("")
def browse():
    args = request.args
    filters = {
        "q": args.get("q", "").strip()[:80],
        "category": args.get("category", type=int),
        "min_budget": args.get("min_budget", type=int),
        "sort": args.get("sort") if args.get("sort") in SORTS else "newest",
    }
    query = db.select(Project).where(Project.status == "open")
    for word in filters["q"].split()[:6]:
        term = like(word)
        query = query.where(db.or_(
            Project.title.ilike(term, escape="!"), Project.description.ilike(term, escape="!")
        ))
    if filters["category"]:
        query = query.where(Project.category_id == filters["category"])
    if filters["min_budget"]:
        query = query.where(Project.budget >= filters["min_budget"])
    order = {
        "newest": (Project.id.desc(),),
        "budget_high": (Project.budget.desc(), Project.id.desc()),
        "budget_low": (Project.budget, Project.id.desc()),
    }[filters["sort"]]
    page = db.paginate(query.order_by(*order), per_page=PER_PAGE, error_out=False)
    return render_listing(
        "projects.html", "_project_results.html",
        page=page, filters=filters, sorts=SORTS, categories=all_categories(),
    )


def _read_form():
    categories = all_categories()
    values = {
        "title": field("title", 120),
        "description": field("description", 5000),
        "budget": int_field("budget", 10, 10_000_000),
        "category_id": int_field("category_id", 1, 10**9),
    }
    errors = {}
    if len(values["title"]) < 8:
        errors["title"] = "Use at least 8 characters."
    if len(values["description"]) < 30:
        errors["description"] = "Describe the work in at least 30 characters."
    if values["budget"] is None:
        errors["budget"] = "Enter a whole number between 10 and 10,000,000."
    if values["category_id"] not in {c.id for c in categories}:
        errors["category_id"] = "Choose a category."
    return values, errors


@bp.route("/new", methods=["GET", "POST"])
@role_required("client")
def new():
    errors = {}
    if request.method == "POST":
        values, errors = _read_form()
        if not errors:
            project = Project(client_id=g.user.id, **values)
            db.session.add(project)
            db.session.commit()
            flash("Your project is live. Proposals will show up here.", "success")
            return redirect(url_for(".detail", project_id=project.id))
    return render_template(
        "project_form.html", project=None, errors=errors, categories=all_categories()
    ), (422 if errors else 200)


def _get(project_id):
    return db.session.get(Project, project_id) or abort(404)


def _owned(project_id, *statuses):
    project = _get(project_id)
    if project.client_id != g.user.id:
        abort(403)
    if statuses and project.status not in statuses:
        abort(400)
    return project


def _back(project):
    return redirect(url_for(".detail", project_id=project.id))


@bp.route("/<int:project_id>/edit", methods=["GET", "POST"])
@role_required("client")
def edit(project_id):
    project = _owned(project_id, "open")
    errors = {}
    if request.method == "POST":
        values, errors = _read_form()
        if not errors:
            for key, value in values.items():
                setattr(project, key, value)
            db.session.commit()
            flash("Project updated.", "success")
            return _back(project)
    return render_template(
        "project_form.html", project=project, errors=errors, categories=all_categories()
    ), (422 if errors else 200)


@bp.route("/<int:project_id>")
def detail(project_id):
    project = _get(project_id)
    user = g.user
    mine = None
    if user and user.is_freelancer:
        mine = next((p for p in project.proposals if p.freelancer_id == user.id), None)
    owner = bool(user and user.id == project.client_id)
    # Once a project leaves the marketplace only the people involved can see it.
    if project.status != "open" and not (owner or mine):
        abort(404)
    return render_template("project.html", project=project, owner=owner, mine=mine)


@bp.post("/<int:project_id>/proposals")
@role_required("freelancer")
def propose(project_id):
    project = _get(project_id)
    if project.status != "open":
        abort(400)
    bid = int_field("bid", 10, 10_000_000)
    letter = field("cover_letter", 3000)
    if bid is None or len(letter) < 30:
        flash("Add a bid of at least $10 and a cover letter of at least 30 characters.", "error")
        return _back(project)

    proposal = next((p for p in project.proposals if p.freelancer_id == g.user.id), None)
    if proposal and proposal.status != "withdrawn":
        flash("You've already sent a proposal for this project.", "error")
        return _back(project)
    if not proposal:
        proposal = Proposal(freelancer_id=g.user.id)
        project.proposals.append(proposal)
    proposal.bid, proposal.cover_letter, proposal.status = bid, letter, "pending"
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("You've already sent a proposal for this project.", "error")
    else:
        flash("Proposal sent. Good luck!", "success")
    return redirect(url_for(".detail", project_id=project_id))


def _proposal(proposal_id):
    return db.session.get(Proposal, proposal_id) or abort(404)


@bp.post("/proposals/<int:proposal_id>/withdraw")
@role_required("freelancer")
def withdraw(proposal_id):
    proposal = _proposal(proposal_id)
    if proposal.freelancer_id != g.user.id:
        abort(403)
    if proposal.status != "pending":
        abort(400)
    proposal.status = "withdrawn"
    db.session.commit()
    flash("Proposal withdrawn.", "info")
    return redirect(url_for("main.dashboard"))


@bp.post("/proposals/<int:proposal_id>/decline")
@role_required("client")
def decline(proposal_id):
    proposal = _proposal(proposal_id)
    project = _owned(proposal.project_id, "open")
    if proposal.status != "pending":
        abort(400)
    proposal.status = "declined"
    db.session.commit()
    flash("Proposal declined.", "info")
    return _back(project)


@bp.post("/proposals/<int:proposal_id>/accept")
@role_required("client")
def accept(proposal_id):
    proposal = _proposal(proposal_id)
    project = _owned(proposal.project_id, "open")
    if proposal.status != "pending":
        abort(400)
    # Conditional update so two simultaneous accepts can't both win.
    claimed = db.session.execute(
        db.update(Project)
        .where(Project.id == project.id, Project.status == "open")
        .values(status="in_progress", freelancer_id=proposal.freelancer_id)
    ).rowcount
    if not claimed:
        db.session.rollback()
        abort(400)
    for other in project.proposals:
        if other.status == "pending":
            other.status = "declined"
    proposal.status = "accepted"
    db.session.commit()
    flash(f"You hired {proposal.freelancer.name}. Send them a message to get started.", "success")
    return _back(project)


@bp.post("/<int:project_id>/complete")
@role_required("client")
def complete(project_id):
    project = _owned(project_id, "in_progress")
    project.status = "completed"
    db.session.commit()
    flash("Marked as completed. Leave a review to help other clients.", "success")
    return _back(project)


@bp.post("/<int:project_id>/cancel")
@role_required("client")
def cancel(project_id):
    project = _owned(project_id, "open", "in_progress")
    project.status = "cancelled"
    for proposal in project.proposals:
        if proposal.status == "pending":
            proposal.status = "declined"
    db.session.commit()
    flash("Project cancelled.", "info")
    return redirect(url_for("main.dashboard"))


@bp.post("/<int:project_id>/review")
@login_required
def review(project_id):
    project = _owned(project_id, "completed")
    if project.review or not project.freelancer_id:
        abort(400)
    rating = int_field("rating", 1, 5)
    comment = field("comment", 1000)
    if rating is None or len(comment) < 10:
        flash("Pick a star rating and write at least 10 characters.", "error")
        return _back(project)
    project.review = Review(
        reviewer_id=g.user.id, freelancer_id=project.freelancer_id,
        rating=rating, comment=comment,
    )
    db.session.commit()
    flash("Thanks! Your review is published.", "success")
    return _back(project)
