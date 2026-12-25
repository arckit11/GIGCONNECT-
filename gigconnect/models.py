"""Database models. Table and column names follow the original GCdata.sql."""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    # Stored naive-UTC so SQLite and MySQL behave the same.
    return datetime.now(timezone.utc).replace(tzinfo=None)


user_categories = db.Table(
    "user_categories",
    db.Column("user_id", db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    db.Column("category_id", db.ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)

saved_freelancers = db.Table(
    "saved_freelancers",
    db.Column("client_id", db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    db.Column("freelancer_id", db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(255), nullable=False, unique=True)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    username = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column("password", db.String(255), nullable=False)
    home = db.Column(db.String(255))  # personal website
    user_type = db.Column(db.Enum("client", "freelancer", name="user_type"), nullable=False, default="client")
    headline = db.Column(db.String(120), nullable=False, default="")
    bio = db.Column(db.Text, nullable=False, default="")
    location = db.Column(db.String(80), nullable=False, default="")
    skills = db.Column(db.String(400), nullable=False, default="")  # comma separated
    hourly_rate = db.Column(db.Integer)
    available = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    categories = db.relationship(Category, secondary=user_categories, lazy="selectin")
    portfolio = db.relationship(
        "PortfolioItem", cascade="all, delete-orphan", order_by="PortfolioItem.id.desc()"
    )
    reviews = db.relationship(
        "Review",
        foreign_keys="Review.freelancer_id",
        back_populates="freelancer",
        order_by="Review.id.desc()",
        lazy="selectin",
    )
    saved = db.relationship(
        "User",
        secondary=saved_freelancers,
        primaryjoin=id == saved_freelancers.c.client_id,
        secondaryjoin=id == saved_freelancers.c.freelancer_id,
    )

    @validates("email", "username")
    def _lowercase(self, _key, value):
        return value.strip().lower()

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_freelancer(self):
        return self.user_type == "freelancer"

    @property
    def skill_list(self):
        return [s for s in self.skills.split(",") if s]

    @property
    def rating(self):
        if not self.reviews:
            return None
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def completeness(self):
        """Profile completion percentage plus the fields still missing."""
        checks = {
            "headline": bool(self.headline),
            "bio": bool(self.bio),
            "location": bool(self.location),
        }
        if self.is_freelancer:
            checks.update({
                "skills": bool(self.skills),
                "hourly rate": self.hourly_rate is not None,
                "category": bool(self.categories),
                "portfolio item": bool(self.portfolio),
            })
        missing = [name for name, done in checks.items() if not done]
        return round(100 * (len(checks) - len(missing)) / len(checks)), missing


class PortfolioItem(db.Model):
    __tablename__ = "portfolio_items"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=False, default="")
    url = db.Column(db.String(255), nullable=False, default="")


class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    freelancer_id = db.Column(db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    category_id = db.Column(db.ForeignKey("categories.id"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    budget = db.Column(db.Integer, nullable=False)
    status = db.Column(
        db.Enum("open", "in_progress", "completed", "cancelled", name="project_status"),
        nullable=False, default="open", index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    client = db.relationship(User, foreign_keys=[client_id])
    freelancer = db.relationship(User, foreign_keys=[freelancer_id])
    category = db.relationship(Category, lazy="joined")
    proposals = db.relationship(
        "Proposal", back_populates="project", cascade="all, delete-orphan",
        order_by="Proposal.id",
    )
    review = db.relationship("Review", uselist=False, cascade="all, delete-orphan")


class Proposal(db.Model):
    __tablename__ = "proposals"
    __table_args__ = (db.UniqueConstraint("project_id", "freelancer_id"),)
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    freelancer_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    cover_letter = db.Column(db.Text, nullable=False)
    bid = db.Column(db.Integer, nullable=False)
    status = db.Column(
        db.Enum("pending", "accepted", "declined", "withdrawn", name="proposal_status"),
        nullable=False, default="pending"
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    project = db.relationship(Project, back_populates="proposals")
    freelancer = db.relationship(User)


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    read_at = db.Column(db.DateTime)


class Review(db.Model):
    """One review per completed project, written by the client who posted it."""
    __tablename__ = "reviews"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    reviewer_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    freelancer_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(1000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    reviewer = db.relationship(User, foreign_keys=[reviewer_id])
    freelancer = db.relationship(User, foreign_keys=[freelancer_id], back_populates="reviews")
    project = db.relationship(Project, overlaps="review")
