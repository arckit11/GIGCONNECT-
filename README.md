# GigConnect

A web application that connects freelancers with clients, built with Flask,
SQLAlchemy and plain HTML, CSS and JavaScript (no build step).

**Live site:** <https://gigconnect-7y6k.onrender.com>

It runs on Render's free plan, so the first visit after a quiet spell can take about a
minute to load.

## Features

- **Accounts:** client or freelancer sign-up, sign-in, password change and reset.
- **Profiles:** headline, skills, categories, hourly rate, availability and portfolio.
- **Directories:** live search and filtering of freelancers and open projects.
- **Projects:** post, apply, accept or decline, complete, cancel.
- **Messaging:** direct chat with unread counts.
- **Reviews:** only the client of a completed project can review the freelancer.
- **Interface:** a dark, glass-style design with a scroll-driven WebGL Earth on the
  landing page. Responsive, and respects reduced-motion settings.

## Run it

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app seed               # optional demo data, empty database only
python app.py                      # http://127.0.0.1:5000
```

After seeding, sign in as `nova` (client) or `asha` (freelancer) with the password
`demo12345`. These accounts are for local development only.

## Configuration

| Variable        | Default                          | Purpose                                  |
| --------------- | -------------------------------- | ---------------------------------------- |
| `SECRET_KEY`    | generated into `instance/`       | Signs sessions and reset links           |
| `DATABASE_URL`  | SQLite at `instance/gigconnect.db` | `postgresql://…` or `mysql+pymysql://…`  |
| `COOKIE_SECURE` | off                              | Set to `1` when served over HTTPS        |
| `PORT`          | `5000`                           | Port for `python app.py`                 |
| `FLASK_DEBUG`   | off                              | Set to `1` for local debugging only      |

For MySQL, also install the driver: `pip install "PyMySQL[rsa]"`. Tables are created
on start-up; [database/GCdata.sql](database/GCdata.sql) holds the same schema.
Start-up does not alter existing tables, so a database made from an older version
of that file has to be recreated.

## Deploy to Render

[render.yaml](render.yaml) describes a web service and a PostgreSQL database.

1. Push this repository to GitHub.
2. In the Render dashboard choose **New → Blueprint** and select the repository.
3. Review the two resources and apply. Render installs, starts and gives you the URL.

Later pushes to the connected branch redeploy the site.

On Render's free plan:

- The web service sleeps after 15 minutes without traffic, and the next visit takes
  about a minute.
- The database **expires 30 days after it is created**. You have 14 more days to
  upgrade it before Render deletes it and its data.
- A workspace can have only one free database.

To keep data without upgrading, point `DATABASE_URL` at a PostgreSQL database hosted
elsewhere and remove the `databases` section from `render.yaml`.

The deployed site starts empty. Do not load the demo data on a public site: its
passwords are published in this file. See [Render's free-plan
limits](https://render.com/docs/free).

## Test

```bash
pip install -r requirements-dev.txt
pytest
```

Set `TEST_DATABASE_URL` to run the tests against MySQL. **The tests wipe every table
in that database.**

## Layout

```
app.py               entry point
gigconnect/          application package
  auth.py people.py projects.py messages.py main.py    routes
  models.py security.py helpers.py seed.py
  templates/  static/
tests/
database/GCdata.sql  MySQL schema
render.yaml          Render deployment
```

## Before going live

- Run it behind a production WSGI server and HTTPS, not `python app.py`.
- No mail server is configured: password reset links are written to the server log.
- Rate limits are kept in memory, so they apply per process.
- The landing page loads code and assets from third parties: three.js and Lenis from
  unpkg, the Draco decoder from gstatic, fonts from Google, and the three planet
  files from a `getlayers.ai` storage bucket. Confirm you may use those planet files,
  and consider hosting copies yourself.

## License

MIT
