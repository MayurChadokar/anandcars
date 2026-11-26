# Anand Cars Enquiry Form

A brand-led enquiry application built with FastAPI, Jinja2 and SQLite. The first screen asks the visitor to choose MG, JSW or Audi. The chosen brand then opens a dedicated enquiry page styled from the supplied Anand Cars A4 brand references.

## Features

- Logo-card brand chooser for MG, JSW and Audi
- Brand-specific header and dealership information
- Model dropdown populated from the admin master for the chosen brand
- Fuel choices: Petrol, Diesel and EV
- Customer name, mobile, email, address and enquiry date
- Purchase timeline: Immediately, 1 week, 1 month or Not Sure
- Sales person dropdown populated from the admin master
- Session-based arithmetic captcha
- Server-side validation for every master selection
- Database-enforced rule preventing the same mobile number from submitting twice on the same date
- Responsive layout for desktop, tablet and mobile
- Admin page for model and salesperson creation, visibility control and recent enquiry viewing

## Tech stack

- Python 3.11+
- FastAPI
- Jinja2 templates
- SQLAlchemy 2
- SQLite
- Vanilla CSS and JavaScript

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:

- Enquiry site: http://127.0.0.1:8000
- Admin master: http://127.0.0.1:8000/admin
- API documentation: http://127.0.0.1:8000/docs

The SQLite file `anand_cars.db` is created automatically on first launch. Initial MG, JSW and Audi models plus two placeholder sales people are seeded automatically. Update these from the admin page before production use.

## Configuration

Set these environment variables in production:

```powershell
$env:SECRET_KEY = "a-long-random-secret"
$env:HTTPS_ONLY = "true"
```

`SECRET_KEY` signs the captcha session cookie. `HTTPS_ONLY=true` makes that cookie HTTPS-only.

## Form flow

1. Visitor chooses a brand on `/`.
2. The app opens `/enquiry/{brand}` with that brand's design.
3. Only active models belonging to that brand are shown.
4. The visitor completes the form and captcha.
5. The server verifies the model, salesperson, mobile, options and captcha.
6. A unique database constraint on `(mobile, submission_date)` rejects a second submission from that number on the same day.
7. A confirmation page is displayed after successful storage.

## Admin master

Open `/admin` to:

- Add a model under a brand
- Click a model chip to show or hide it
- Add a sales person
- Click a salesperson chip to show or hide them
- Review the latest 100 enquiries

The current admin screen is intentionally simple and has no login. Before publishing to the internet, put `/admin` behind your organisation's authentication or reverse-proxy access control.

## Project structure

```text
app/
  main.py             Routes, validation, captcha and seed data
  database.py         SQLite/SQLAlchemy setup
  models.py           Master and enquiry database models
  templates/          Jinja2 pages
  static/             CSS and JavaScript
tests/
  test_app.py         Basic route smoke tests
requirements.txt
README.md
```

## Production notes

- Replace the default `SECRET_KEY`; the app warns through this README because the development fallback is not production-safe.
- Add authentication/authorisation to `/admin`.
- Use PostgreSQL instead of SQLite for a multi-server deployment. The unique mobile/date rule should remain as a database unique constraint.
- Brand logos are represented with lightweight CSS marks so the project runs without external image assets. Replace these with licensed official SVG/PNG assets if supplied by the brands.
- The date rule uses the application server's local date. Configure the server timezone to `Asia/Kolkata` for Indian operations.

## Tests

Install the test dependency and run:

```powershell
pip install pytest httpx
pytest -q
```
