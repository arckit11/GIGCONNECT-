"""Direct messages with lightweight polling for new ones."""
from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, url_for)

from .helpers import unread_count
from .models import Message, Project, Proposal, User, db, utcnow
from .security import login_required, rate_limit

bp = Blueprint("messages", __name__)

MAX_LENGTH = 2000


def _between(a, b):
    return db.or_(
        db.and_(Message.sender_id == a, Message.recipient_id == b),
        db.and_(Message.sender_id == b, Message.recipient_id == a),
    )


def can_message(sender, other):
    """Anyone may contact a freelancer. Clients can only be contacted by
    someone they've already talked to or who applied to their project."""
    if sender.id == other.id:
        return False
    if other.is_freelancer:
        return True
    if db.session.scalar(db.select(Message.id).where(_between(sender.id, other.id)).limit(1)):
        return True
    return bool(db.session.scalar(
        db.select(Proposal.id).join(Project)
        .where(Proposal.freelancer_id == sender.id, Project.client_id == other.id).limit(1)
    ))


def _partner(username):
    other = db.session.scalar(db.select(User).where(User.username == username.lower())) or abort(404)
    if not can_message(g.user, other):
        abort(403)
    return other


def conversations(user):
    """Latest message and unread count for each partner, newest first."""
    partner = db.case((Message.sender_id == user.id, Message.recipient_id), else_=Message.sender_id)
    rows = db.session.execute(
        db.select(
            partner.label("partner"),
            db.func.max(Message.id).label("last_id"),
            db.func.sum(db.case(
                (db.and_(Message.recipient_id == user.id, Message.read_at.is_(None)), 1), else_=0
            )).label("unread"),
        )
        .where(db.or_(Message.sender_id == user.id, Message.recipient_id == user.id))
        .group_by(partner)
        .order_by(db.func.max(Message.id).desc())
    ).all()
    return [
        {"user": db.session.get(User, r.partner),
         "last": db.session.get(Message, r.last_id),
         "unread": int(r.unread)}
        for r in rows
    ]


def _mark_read(other):
    db.session.execute(
        db.update(Message)
        .where(Message.sender_id == other.id, Message.recipient_id == g.user.id,
               Message.read_at.is_(None))
        .values(read_at=utcnow())
    )
    db.session.commit()


def _serialize(message):
    return {
        "id": message.id,
        "mine": message.sender_id == g.user.id,
        "body": message.body,
        "at": message.created_at.isoformat() + "Z",
    }


@bp.route("/messages")
@login_required
def inbox():
    return render_template("messages.html", threads=conversations(g.user), partner=None, history=[])


@bp.route("/messages/<username>")
@login_required
def thread(username):
    other = _partner(username)
    _mark_read(other)
    history = db.session.scalars(
        db.select(Message).where(_between(g.user.id, other.id))
        .order_by(Message.id.desc()).limit(200)
    ).all()[::-1]
    threads = conversations(g.user)
    if not history:  # show the conversation being started
        threads.insert(0, {"user": other, "last": None, "unread": 0})
    return render_template("messages.html", threads=threads, partner=other, history=history)


def _send(other, body):
    """Store a message. Returns (message, error)."""
    body = body.strip()
    if not body:
        return None, "Write a message first."
    if len(body) > MAX_LENGTH:
        return None, f"Keep messages under {MAX_LENGTH} characters."
    if not rate_limit(current_app, f"send:{g.user.id}", 30, 60):
        return None, "You're sending messages too quickly."
    message = Message(sender_id=g.user.id, recipient_id=other.id, body=body)
    db.session.add(message)
    db.session.commit()
    return message, None


@bp.post("/messages/<username>")
@login_required
def send_form(username):
    """Non-JavaScript fallback."""
    other = _partner(username)
    _, error = _send(other, request.form.get("body", ""))
    if error:
        flash(error, "error")
    return redirect(url_for(".thread", username=other.username))


@bp.route("/api/messages/<username>", methods=["GET", "POST"])
@login_required
def api_thread(username):
    other = _partner(username)
    if request.method == "POST":
        data = request.get_json(silent=True)
        body = data.get("body") if isinstance(data, dict) else None
        message, error = _send(other, body if isinstance(body, str) else "")
        return ({"error": error}, 400) if error else (_serialize(message), 201)

    after = request.args.get("after", 0, type=int)
    new = db.session.scalars(
        db.select(Message).where(_between(g.user.id, other.id), Message.id > after)
        .order_by(Message.id).limit(200)
    ).all()
    if any(m.sender_id == other.id for m in new):
        _mark_read(other)
    return {"messages": [_serialize(m) for m in new]}


@bp.route("/api/unread")
@login_required
def api_unread():
    return {"unread": unread_count(g.user)}
