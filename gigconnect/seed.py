"""`flask --app app seed` — fictional demo data for local development."""
from datetime import timedelta

import click

from .models import (Category, Message, PortfolioItem, Project, Proposal,
                     Review, User, db, utcnow)

DEMO_PASSWORD = "demo12345"

FREELANCERS = [
    ("Demo Asha", "asha", "Full-stack web developer", "Remote", 45,
     ["Web Development"], "Python,Flask,JavaScript,PostgreSQL",
     "I build fast, accessible web apps and like turning vague ideas into shippable plans."),
    ("Demo Ravi", "ravi", "Mobile engineer for iOS and Android", "Pune", 55,
     ["App Development"], "Flutter,Kotlin,Swift,Firebase",
     "Cross-platform apps from prototype to store listing, with sensible offline support."),
    ("Demo Mira", "mira", "Product designer who prototypes early", "Bengaluru", 40,
     ["UI/UX Design", "Graphic Design"], "Figma,User research,Design systems",
     "Research, wireframes and polished interfaces that developers can actually build."),
    ("Demo Kabir", "kabir", "Indie game developer", "Delhi", 35,
     ["Game Development"], "Unity,C#,Godot,Level design",
     "2D and 3D gameplay, tools and performance tuning for small studios."),
    ("Demo Lena", "lena", "Technical content writer", "Remote", 30,
     ["Content Writing"], "Documentation,SEO,Editing",
     "Clear docs, tutorials and product copy for developer-focused companies."),
    ("Demo Theo", "theo", "Brand and illustration designer", "Mumbai", 38,
     ["Graphic Design"], "Illustrator,Branding,Motion",
     "Identities, illustration sets and launch graphics with a consistent voice."),
]

# title, category, budget, status, client, description
PROJECTS = [
    ("Redesign our bakery ordering website", "Web Development", 1200, "open", "nova",
     "We need a mobile-friendly ordering flow with pickup time slots and a simple admin page."),
    ("Flutter app for a community library", "App Development", 2500, "open", "nova",
     "Members should be able to search the catalogue, reserve books and get due-date reminders."),
    ("Logo and packaging for a tea brand", "Graphic Design", 600, "open", "orbit",
     "Looking for a warm, modern identity plus label designs for four blends."),
    ("Onboarding guide for our API", "Content Writing", 450, "open", "orbit",
     "Turn our rough notes into a friendly quickstart with working examples."),
    ("Puzzle game prototype in Godot", "Game Development", 1800, "open", "orbit",
     "A small vertical slice with ten levels to test the core mechanic with players."),
    ("Dashboard UX review and refresh", "UI/UX Design", 900, "completed", "nova",
     "Audit our analytics dashboard and propose a cleaner information hierarchy."),
    ("Booking page for a yoga studio", "Web Development", 700, "completed", "orbit",
     "A single booking page with class schedule, sign-up form and email confirmation."),
    ("Launch announcement blog series", "Content Writing", 350, "completed", "nova",
     "Three posts announcing our new product, written for a non-technical audience."),
]

# project index -> (freelancer, rating, comment)
REVIEWS = {
    5: ("mira", 5, "Sharp observations and a prototype we could build from straight away."),
    6: ("asha", 5, "Delivered early, explained every decision and the page works beautifully."),
    7: ("lena", 4, "Friendly, clear writing. One round of edits and it was ready to publish."),
}


def seed_demo_data():
    categories = {c.category_name: c for c in db.session.scalars(db.select(Category))}

    def make_user(name, username, role, **extra):
        user = User(name=name, username=username, email=f"{username}@example.com",
                    user_type=role, **extra)
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)
        return user

    users = {}
    for name, username, headline, location, rate, cats, skills, bio in FREELANCERS:
        users[username] = make_user(
            name, username, "freelancer", headline=headline, location=location,
            hourly_rate=rate, skills=skills, bio=bio,
            categories=[categories[c] for c in cats],
        )
        users[username].portfolio.append(PortfolioItem(
            title=f"Sample {cats[0].lower()} project",
            description="A placeholder portfolio entry that shows how work is presented.",
            url="https://example.com",
        ))
    users["nova"] = make_user("Demo Nova Bakery", "nova", "client", location="Pune",
                              headline="Neighbourhood bakery")
    users["orbit"] = make_user("Demo Orbit Labs", "orbit", "client", location="Remote",
                               headline="Small product studio")
    db.session.flush()

    now = utcnow()
    projects = []
    for index, (title, category, budget, status, client, description) in enumerate(PROJECTS):
        project = Project(
            title=title, category_id=categories[category].id, budget=budget, status=status,
            client_id=users[client].id, description=description,
            created_at=now - timedelta(days=len(PROJECTS) - index),
        )
        if index in REVIEWS:
            username, rating, comment = REVIEWS[index]
            project.freelancer_id = users[username].id
            project.proposals.append(Proposal(
                freelancer_id=users[username].id, bid=budget, status="accepted",
                cover_letter="I've done similar work and can start this week.",
            ))
            project.review = Review(reviewer_id=users[client].id, freelancer_id=users[username].id,
                                    rating=rating, comment=comment)
        db.session.add(project)
        projects.append(project)

    projects[0].proposals.append(Proposal(
        freelancer_id=users["asha"].id, bid=1100,
        cover_letter="I can ship the ordering flow in two weeks, with time slots and an admin view.",
    ))
    users["nova"].saved.append(users["mira"])
    db.session.add(Message(
        sender_id=users["asha"].id, recipient_id=users["nova"].id,
        body="Hi! I sent a proposal for your ordering site. Happy to answer questions.",
    ))
    db.session.commit()


def register_commands(app):
    @app.cli.command("seed")
    def seed():
        """Load demo data into an empty database."""
        if db.session.scalar(db.select(User.id).limit(1)):
            raise click.ClickException("The database already has users; nothing was added.")
        seed_demo_data()
        click.echo(f"Demo data loaded. Try 'nova' (client) or 'asha' (freelancer), "
                   f"password: {DEMO_PASSWORD}")
