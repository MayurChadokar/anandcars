# Anand Cars Enquiry Form

A brand-led enquiry application built with FastAPI, Jinja2 and SQLite. The first screen asks the visitor to choose MG, JSW or Audi. The chosen brand then opens a dedicated enquiry page styled from the supplied Anand Cars A4 brand references.

## Features

- Logo-card brand chooser for MG, JSW and Audi
- Brand-specific header and dealership information
- Model dropdown populated from the admin master for the chosen brand
- Customer name, mobile, email, address and enquiry date
- Purchase timeline: Immediately, 1 week, 1 month or Not Sure
- Sales person dropdown populated from the admin master
- Session-based arithmetic captcha
- Server-side validation for every master selection
- Database-enforced rule preventing the same mobile number from submitting twice on the same date
- Responsive layout for desktop, tablet and mobile
- CRM dashboard with persistent enquiry storage, search, brand filtering and CSV export
- Car model creation, rename, visibility control and safe deletion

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
$env:ADMIN_USERNAME = "your-admin-username"
$env:ADMIN_PASSWORD = "a-strong-password"
$env:OTP_WEBHOOK_URL = "https://your-sms-provider.example/send"
$env:OTP_WEBHOOK_TOKEN = "your-provider-token"
$env:OTP_DEBUG = "false"
```

`SECRET_KEY` signs the captcha and admin login session cookie. `HTTPS_ONLY=true` makes that cookie HTTPS-only. Local development defaults to username `admin` and password `admin123`; override both before deployment.

Sales Reference verification sends JSON (`mobile`, `otp`, `message`) to `OTP_WEBHOOK_URL`. Local development defaults to `OTP_DEBUG=true` and displays the test OTP on the form; set it to `false` when a real SMS webhook is configured.

## Form flow

1. Visitor chooses a brand on `/`.
2. The app opens `/enquiry/{brand}` with that brand's design.
3. Only active models belonging to that brand are shown.
4. The visitor completes the form and captcha.
5. The server verifies the model, salesperson, mobile, options and captcha.
6. A unique database constraint on `(mobile, submission_date)` rejects a second submission from that number on the same day.
7. A confirmation page is displayed after successful storage.

## CRM dashboard

Open `/admin` to:

- Search responses by customer name, mobile or email
- Filter responses by brand and export the filtered list to CSV
- View customer contact details, address, model, timeline and assigned salesperson
- Add, rename, show, hide or delete a car model
- Add a sales person
- Click a salesperson chip to show or hide them
- Review up to 500 recent enquiries on screen (CSV export includes all matching records)

Models already referenced by an enquiry are hidden instead of permanently deleted so historical CRM records remain intact.

The CRM requires an admin login. For internet deployment, use strong environment credentials and keep the panel behind HTTPS or your organisation's access control.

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
