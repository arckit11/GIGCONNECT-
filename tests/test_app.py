import pytest

from gigconnect import _database_url, create_app
from gigconnect.models import Project, Proposal, Review, User, db


def post_project(client, category_id, **extra):
    data = {
        "title": "Build a small website", "budget": "500", "category_id": str(category_id),
        "description": "A description that is comfortably longer than thirty characters.",
        **extra,
    }
    response = client.post("/projects/new", data)
    assert response.status_code == 302, response.get_data(as_text=True)
    return int(response.location.rstrip("/").split("/")[-1])


LETTER = {"bid": "450", "cover_letter": "I have done this kind of work several times before."}


@pytest.mark.parametrize("path", [
    "/", "/freelancers", "/projects", "/reviews", "/login", "/register", "/forgot",
])
def test_public_pages(browser, path):
    assert browser().get(path).status_code == 200


def test_missing_page_and_api_auth(browser):
    b = browser()
    assert b.get("/nope").status_code == 404
    assert b.get("/api/unread").status_code == 401
    response = b.get("/dashboard")
    assert response.status_code == 302 and "next=/dashboard" in response.location


def test_password_is_hashed_and_login_works(app, person, browser):
    person("alice")
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "alice"))
        assert user.password_hash != "password123"
    b = browser()
    assert b.post("/login", {"identifier": "alice@example.com", "password": "nope"}).status_code == 401
    assert b.post("/login", {"identifier": "ALICE", "password": "password123"}).status_code == 302
    assert b.get("/dashboard").status_code == 200


def test_register_validation(person, browser):
    person("alice")
    b = browser()
    assert b.register("alice").status_code == 422
    assert b.register("x").status_code == 422
    assert b.register("shortpw", password="123").status_code == 422


def test_post_without_csrf_token_is_rejected(app):
    client = app.test_client()
    response = client.post("/login", data={"identifier": "a", "password": "b"})
    assert response.status_code == 400


def test_login_is_rate_limited(browser):
    b = browser()
    codes = [b.post("/login", {"identifier": "a", "password": "b"}).status_code for _ in range(11)]
    assert codes[-1] == 429


@pytest.mark.parametrize("target", ["https://evil.example", "//evil.example", "/\\evil.example"])
def test_login_ignores_offsite_redirects(person, browser, target):
    person("alice")
    response = browser().post(
        "/login", {"identifier": "alice", "password": "password123", "next": target}
    )
    assert response.location == "/dashboard"


def test_password_change_ends_other_sessions(person, browser):
    first = person("alice")
    second = browser()
    second.post("/login", {"identifier": "alice", "password": "password123"})
    first.post("/settings/password", {"current_password": "password123", "new_password": "another-one-1"})
    assert first.get("/dashboard").status_code == 200
    assert second.get("/dashboard").status_code == 302


def test_reset_link_works_once(app, person, browser, caplog):
    person("alice")
    b = browser()
    b.post("/forgot", {"email": "alice@example.com"})
    path = "/reset/" + caplog.text.split("/reset/")[1].split()[0]
    assert b.post(path, {"password": "brand-new-pass"}).status_code == 302
    assert "invalid" in b.get(path, follow_redirects=True).get_data(as_text=True)
    assert b.post("/login", {"identifier": "alice", "password": "brand-new-pass"}).status_code == 302


def test_profile_fields_and_search(person, browser, category_id):
    dev = person("dana", "freelancer")
    response = dev.post("/settings", {
        "name": "Dana", "headline": "<script>alert(1)</script>", "skills": "Rust, rust , Go",
        "hourly_rate": "40", "categories": str(category_id), "available": "1",
    })
    assert response.status_code == 302
    page = browser().get("/freelancers/dana").get_data(as_text=True)
    assert "<script>alert(1)" not in page and "&lt;script&gt;" in page
    assert page.count(">Rust</a>") == 1

    b = browser()
    assert "1 freelancer found" in b.get("/freelancers?q=rust").get_data(as_text=True)
    assert "0 freelancers found" in b.get("/freelancers?q=%25").get_data(as_text=True)
    assert "0 freelancers found" in b.get("/freelancers?max_rate=10").get_data(as_text=True)
    partial = b.get("/freelancers?q=rust", headers={"X-Partial": "1"}).get_data(as_text=True)
    assert "<html" not in partial and "Dana" in partial


def test_bad_website_is_refused(person):
    dev = person("dana", "freelancer")
    response = dev.post("/settings", {"name": "Dana", "home": "javascript://alert.1"})
    assert response.status_code == 422


def test_project_lifecycle(app, person, category_id):
    client, one, two = person("carl"), person("dana", "freelancer"), person("eve", "freelancer")
    project = post_project(client, category_id)

    assert one.post(f"/projects/{project}/proposals", LETTER).status_code == 302
    one.post(f"/projects/{project}/proposals", LETTER)  # duplicate is ignored
    two.post(f"/projects/{project}/proposals", LETTER)
    with app.app_context():
        ids = db.session.scalars(db.select(Proposal.id).order_by(Proposal.id)).all()
        assert len(ids) == 2

    # Reviews are only possible once the work is complete.
    review = {"rating": "5", "comment": "Excellent work all round."}
    assert client.post(f"/projects/{project}/review", review).status_code == 400

    assert client.post(f"/projects/proposals/{ids[0]}/accept").status_code == 302
    assert client.post(f"/projects/proposals/{ids[1]}/accept").status_code == 400
    with app.app_context():
        assert db.session.get(Proposal, ids[1]).status == "declined"
        assert db.session.get(Project, project).status == "in_progress"

    assert client.post(f"/projects/{project}/complete").status_code == 302
    assert client.post(f"/projects/{project}/review", review).status_code == 302
    assert client.post(f"/projects/{project}/review", review).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Review.id))) == 1
    assert "5.0" in client.get("/freelancers/dana").get_data(as_text=True)


def test_other_people_cannot_act_on_a_project(app, person, browser, category_id):
    owner, other, dev = person("carl"), person("mallory"), person("dana", "freelancer")
    project = post_project(owner, category_id)
    dev.post(f"/projects/{project}/proposals", LETTER)
    with app.app_context():
        proposal = db.session.scalar(db.select(Proposal.id))

    assert other.post(f"/projects/proposals/{proposal}/accept").status_code == 403
    assert other.post(f"/projects/{project}/cancel").status_code == 403
    assert other.get(f"/projects/{project}/edit").status_code == 403
    assert dev.get("/projects/new").status_code == 403
    assert LETTER["cover_letter"] not in other.get(f"/projects/{project}").get_data(as_text=True)

    owner.post(f"/projects/proposals/{proposal}/accept")
    assert other.get(f"/projects/{project}").status_code == 404
    assert browser().get(f"/projects/{project}").status_code == 404
    assert dev.get(f"/projects/{project}").status_code == 200


def test_messaging_rules(person, lookup):
    client, dev, stranger = person("carl"), person("dana", "freelancer"), person("eve", "freelancer")

    # Freelancers can't cold-message a client.
    assert stranger.post("/api/messages/carl", json={"body": "hi"}).status_code == 403

    sent = client.post("/api/messages/dana", json={"body": "Hello Dana"})
    assert sent.status_code == 201
    assert dev.get("/api/unread").get_json() == {"unread": 1}
    received = dev.get("/api/messages/carl?after=0").get_json()["messages"]
    assert [(m["body"], m["mine"]) for m in received] == [("Hello Dana", False)]
    assert dev.get("/api/unread").get_json() == {"unread": 0}
    assert dev.post("/api/messages/carl", json={"body": "Hi Carl"}).status_code == 201

    # Third parties see nothing from that conversation.
    assert stranger.get("/api/messages/dana?after=0").get_json() == {"messages": []}
    assert client.post("/api/messages/dana", json={"body": "  "}).status_code == 400
    assert client.post("/api/messages/dana", json=["x"]).status_code == 400
    assert client.post("/api/messages/carl", json={"body": "me"}).status_code == 403


def test_save_freelancer(person, lookup):
    client, _ = person("carl"), person("dana", "freelancer")
    url = f"/freelancers/{lookup('dana')}/save"
    headers = {"X-Requested-With": "fetch"}
    assert client.post(url, headers=headers).get_json() == {"saved": True}
    assert "Dana" in client.get("/dashboard").get_data(as_text=True)
    assert client.post(url, headers=headers).get_json() == {"saved": False}


def test_csp_allows_the_cdn_only_on_the_landing_page(browser):
    b = browser()
    assert "unpkg.com" in b.get("/").headers["Content-Security-Policy"]
    assert "unpkg.com" not in b.get("/login").headers["Content-Security-Policy"]


def test_seed_runs_once(app, browser):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["seed"]).exit_code == 0
    assert runner.invoke(args=["seed"]).exit_code != 0
    for path in ("/", "/freelancers", "/projects", "/reviews", "/freelancers/asha"):
        assert browser().get(path).status_code == 200


@pytest.mark.parametrize("url", ["postgres://u:p@host/db", "postgresql://u:p@host/db"])
def test_hosted_postgres_urls_use_the_installed_driver(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    assert _database_url("unused") == "postgresql+psycopg://u:p@host/db"


def test_behind_the_render_proxy(monkeypatch, tmp_path):
    monkeypatch.setenv("RENDER", "true")
    app = create_app({"SECRET_KEY": "test", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'p.db'}"})
    client = app.test_client()
    assert client.get("/healthz").status_code == 200
    cookie = client.get("/login").headers["Set-Cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie
