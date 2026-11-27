import os
import random
import re
import csv
import io
import hmac
import json
import secrets
import time
import urllib.request
from datetime import date
from typing import Optional
from urllib.parse import quote

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, inspect, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from .database import Base, SessionLocal, engine, get_db
from .models import Brand, CarModel, Enquiry, SalesPerson


app = FastAPI(title="Anand Cars Enquiry")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "change-this-secret-in-production"),
    same_site="lax",
    https_only=os.getenv("HTTPS_ONLY", "false").lower() == "true",
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

TIMELINES = ("Immediately", "1 week", "1 month", "Not Sure")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
OTP_WEBHOOK_URL = os.getenv("OTP_WEBHOOK_URL", "")
OTP_WEBHOOK_TOKEN = os.getenv("OTP_WEBHOOK_TOKEN", "")
OTP_DEBUG = os.getenv("OTP_DEBUG", "true").lower() == "true"


def require_admin(request: Request) -> None:
    if not request.session.get("admin_authenticated"):
        raise HTTPException(status_code=303, headers={"Location": "/admin/login"})


def seed_master_data() -> None:
    with SessionLocal() as db:
        if db.scalar(select(Brand.id).limit(1)):
            return
        data = [
            ("MG", "mg", "MG Select Indore", "ANAND PREMIUM CARS Pvt. Ltd.", "U50100MP2013PTC031145", ["Windsor EV", "ZS EV", "Comet EV", "Hector", "Astor", "Gloster"]),
            ("JSW", "jsw", "ANAND JSW MOTORS", "ANAND MOTOR CARS Pvt. Ltd.", "U45100MP2026PTC087602", ["JSW MG Cyberster", "JSW MG M9"]),
            ("Audi", "audi", "Audi Indore", "ANAND CARS Pvt. Ltd.", "U50100MP2011PTC025380", ["A4", "A6", "Q3", "Q5", "Q7", "Q8 e-tron"]),
        ]
        for name, slug, dealer, company, cin, models in data:
            brand = Brand(name=name, slug=slug, dealership_name=dealer, company_name=company, cin=cin)
            brand.models = [CarModel(name=model) for model in models]
            db.add(brand)
        db.add_all([SalesPerson(name="Sales Executive 1"), SalesPerson(name="Sales Executive 2")])
        db.commit()


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    # Lightweight migration for databases created before sales-reference mobiles.
    if "mobile" not in {column["name"] for column in inspect(engine).get_columns("sales_people")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sales_people ADD COLUMN mobile VARCHAR(10) NOT NULL DEFAULT ''"))
    seed_master_data()


def make_captcha(request: Request) -> str:
    left, right = random.randint(1, 9), random.randint(1, 9)
    request.session["captcha_answer"] = str(left + right)
    return f"{left} + {right}"


def render_form(request: Request, db: Session, brand_slug: str, error: Optional[str] = None, values: Optional[dict] = None):
    brand = db.scalar(select(Brand).where(Brand.slug == brand_slug, Brand.active.is_(True)))
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    models = db.scalars(select(CarModel).where(CarModel.brand_id == brand.id, CarModel.active.is_(True)).order_by(CarModel.name)).all()
    people = db.scalars(select(SalesPerson).where(SalesPerson.active.is_(True)).order_by(SalesPerson.name)).all()
    return templates.TemplateResponse(
        request,
        "form.html",
        {"brand": brand, "models": models, "people": people, "timelines": TIMELINES,
         "today": date.today().isoformat(), "error": error, "values": values or {}},
    )


def deliver_sales_otp(mobile: str, otp: str) -> bool:
    if not OTP_WEBHOOK_URL:
        return OTP_DEBUG
    payload = json.dumps({"mobile": mobile, "otp": otp, "message": f"Your Anand Cars verification OTP is {otp}. Valid for 5 minutes."}).encode()
    headers = {"Content-Type": "application/json"}
    if OTP_WEBHOOK_TOKEN:
        headers["Authorization"] = f"Bearer {OTP_WEBHOOK_TOKEN}"
    try:
        request = urllib.request.Request(OTP_WEBHOOK_URL, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except Exception:
        return False


@app.post("/api/sales-reference/send-otp")
def send_sales_reference_otp(request: Request, sales_reference_mobile: str = Form(""), db: Session = Depends(get_db)):
    mobile = re.sub(r"\D", "", sales_reference_mobile)
    if not re.fullmatch(r"[6-9]\d{9}", mobile):
        return JSONResponse({"ok": False, "message": "Enter a valid 10-digit Sales Reference mobile number."}, status_code=400)
    person = db.scalar(select(SalesPerson).where(SalesPerson.mobile == mobile, SalesPerson.active.is_(True)))
    if not person:
        return JSONResponse({"ok": False, "message": "This mobile number is not registered as an active Sales Reference."}, status_code=400)
    now = int(time.time())
    previous = request.session.get("sales_otp", {})
    if previous.get("person_id") == person.id and now - previous.get("sent_at", 0) < 30:
        return JSONResponse({"ok": False, "message": "Please wait 30 seconds before requesting another OTP."}, status_code=429)
    otp = f"{secrets.randbelow(900000) + 100000}"
    if not deliver_sales_otp(person.mobile, otp):
        return JSONResponse({"ok": False, "message": "OTP could not be sent. Please contact the administrator."}, status_code=503)
    request.session["sales_otp"] = {"person_id": person.id, "code": otp, "expires": now + 300, "sent_at": now}
    masked = f"******{person.mobile[-4:]}"
    response = {"ok": True, "message": f"OTP sent to Sales Reference mobile {masked}."}
    if OTP_DEBUG and not OTP_WEBHOOK_URL:
        response["debug_otp"] = otp
    return JSONResponse(response)


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    brands = db.scalars(select(Brand).where(Brand.active.is_(True)).order_by(Brand.id)).all()
    return templates.TemplateResponse(request, "index.html", {"brands": brands})


@app.get("/enquiry/{brand_slug}", response_class=HTMLResponse)
def enquiry_form(brand_slug: str, request: Request, db: Session = Depends(get_db)):
    return render_form(request, db, brand_slug)


@app.post("/enquiry/{brand_slug}", response_class=HTMLResponse)
def submit_enquiry(
    brand_slug: str, request: Request, model_id: int = Form(...),
    name: str = Form(...), mobile: str = Form(...), email: str = Form(...), address: str = Form(...),
    enquired_on: date = Form(...), purchase_timeline: str = Form(...), sales_reference_mobile: str = Form(""),
    sales_otp: str = Form(...), db: Session = Depends(get_db),
):
    values = {"model_id": model_id, "name": name, "mobile": mobile, "email": email,
              "address": address, "enquired_on": enquired_on.isoformat(), "purchase_timeline": purchase_timeline,
              "sales_reference_mobile": sales_reference_mobile}
    brand = db.scalar(select(Brand).where(Brand.slug == brand_slug, Brand.active.is_(True)))
    model = db.scalar(select(CarModel).where(CarModel.id == model_id, CarModel.brand_id == (brand.id if brand else -1), CarModel.active.is_(True)))
    sales_reference_mobile = re.sub(r"\D", "", sales_reference_mobile)
    person = db.scalar(select(SalesPerson).where(SalesPerson.mobile == sales_reference_mobile, SalesPerson.active.is_(True)))
    mobile = re.sub(r"\D", "", mobile)
    error = None
    otp_state = request.session.get("sales_otp", {})
    otp_valid = (person is not None and otp_state.get("person_id") == person.id and otp_state.get("expires", 0) >= int(time.time())
                 and hmac.compare_digest(str(otp_state.get("code", "")), sales_otp.strip()))
    if not otp_valid:
        error = "Please enter the valid OTP sent to the selected Sales Reference."
    elif not brand or not model:
        error = "Please select a valid brand model."
    elif not person:
        error = "Please select a valid sales person."
    elif purchase_timeline not in TIMELINES:
        error = "Please select valid form options."
    elif not re.fullmatch(r"[6-9]\d{9}", mobile):
        error = "Enter a valid 10-digit Indian mobile number."
    if error:
        values["mobile"] = mobile
        return render_form(request, db, brand_slug, error, values)

    request.session.pop("sales_otp", None)

    # Keep an empty value in the legacy column so existing databases remain compatible.
    db.add(Enquiry(brand_id=brand.id, model_id=model.id, fuel_type="", name=name.strip(), mobile=mobile,
                   email=email.strip(), address=address.strip(), enquired_on=enquired_on,
                   purchase_timeline=purchase_timeline, sales_person_id=person.id, submission_date=date.today()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return render_form(request, db, brand_slug, "This mobile number has already submitted an enquiry today.", values)
    return RedirectResponse(f"/success?brand={quote(brand_slug)}", status_code=303)


@app.get("/success", response_class=HTMLResponse)
def success(request: Request, brand: str = ""):
    return templates.TemplateResponse(request, "success.html", {"brand_slug": brand})


def enquiry_query(q: str = "", brand_id: Optional[int] = None):
    statement = select(Enquiry)
    if q.strip():
        term = f"%{q.strip()}%"
        statement = statement.where(or_(Enquiry.name.ilike(term), Enquiry.mobile.ilike(term), Enquiry.email.ilike(term)))
    if brand_id:
        statement = statement.where(Enquiry.brand_id == brand_id)
    return statement.order_by(Enquiry.created_at.desc())


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request):
    if request.session.get("admin_authenticated"):
        return RedirectResponse("/admin", status_code=303)
    return templates.TemplateResponse(request, "admin/login.html", {"error": ""})


@app.post("/admin/login", response_class=HTMLResponse)
def admin_login(request: Request, username: str = Form(...), password: str = Form(...)):
    valid_user = hmac.compare_digest(username.strip(), ADMIN_USERNAME)
    valid_password = hmac.compare_digest(password, ADMIN_PASSWORD)
    if valid_user and valid_password:
        request.session.clear()
        request.session["admin_authenticated"] = True
        request.session["admin_username"] = ADMIN_USERNAME
        return RedirectResponse("/admin", status_code=303)
    return templates.TemplateResponse(request, "admin/login.html", {"error": "Invalid username or password."}, status_code=401)


@app.post("/admin/logout")
def admin_logout(request: Request):
    request.session.clear()
    return RedirectResponse("/admin/login", status_code=303)


@app.get("/admin", response_class=HTMLResponse, dependencies=[Depends(require_admin)])
def admin(request: Request, view: str = "dashboard", q: str = "", brand_id: Optional[int] = None, db: Session = Depends(get_db)):
    if view not in {"dashboard", "enquiries", "models", "sales-team"}:
        view = "dashboard"
    brands = db.scalars(select(Brand).order_by(Brand.id)).all()
    people = db.scalars(select(SalesPerson).order_by(SalesPerson.name)).all()
    enquiries = db.scalars(enquiry_query(q, brand_id).limit(500)).all()
    stats = {
        "total": db.scalar(select(func.count(Enquiry.id))) or 0,
        "today": db.scalar(select(func.count(Enquiry.id)).where(Enquiry.submission_date == date.today())) or 0,
        "models": db.scalar(select(func.count(CarModel.id)).where(CarModel.active.is_(True))) or 0,
        "people": db.scalar(select(func.count(SalesPerson.id)).where(SalesPerson.active.is_(True))) or 0,
    }
    return templates.TemplateResponse(request, "admin/index.html", {
        "brands": brands, "people": people, "enquiries": enquiries,
        "q": q, "selected_brand_id": brand_id, "message": request.query_params.get("message", ""),
        "message_section": request.query_params.get("section", "dashboard"),
        "stats": stats, "admin_username": request.session.get("admin_username", "Admin"), "selected_view": view
    })


@app.get("/admin/enquiries/export", dependencies=[Depends(require_admin)])
def export_enquiries(request: Request, q: str = "", brand_id: Optional[int] = None, db: Session = Depends(get_db)):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Submitted at", "Enquiry date", "Customer", "Mobile", "Email", "Address", "Brand", "Model", "Purchase timeline", "Sales reference", "Sales reference mobile"])
    for item in db.scalars(enquiry_query(q, brand_id)).all():
        writer.writerow([item.created_at.strftime("%Y-%m-%d %H:%M:%S"), item.enquired_on.isoformat(), item.name,
                         item.mobile, item.email, item.address, item.brand.name, item.model.name,
                         item.purchase_timeline, item.sales_person.name, item.sales_person.mobile])
    data = output.getvalue().encode("utf-8-sig")
    headers = {"Content-Disposition": f'attachment; filename="anand-cars-enquiries-{date.today().isoformat()}.csv"'}
    return StreamingResponse(iter([data]), media_type="text/csv; charset=utf-8", headers=headers)


@app.post("/admin/models", dependencies=[Depends(require_admin)])
def add_model(request: Request, brand_id: int = Form(...), name: str = Form(...), db: Session = Depends(get_db)):
    if name.strip():
        db.add(CarModel(brand_id=brand_id, name=name.strip()))
        try: db.commit()
        except IntegrityError: db.rollback()
    return RedirectResponse("/admin?view=models", status_code=303)


@app.post("/admin/sales-people", dependencies=[Depends(require_admin)])
def add_sales_person(request: Request, name: str = Form(...), mobile: str = Form(...), db: Session = Depends(get_db)):
    clean_mobile = re.sub(r"\D", "", mobile)
    if name.strip() and re.fullmatch(r"[6-9]\d{9}", clean_mobile):
        db.add(SalesPerson(name=name.strip(), mobile=clean_mobile))
        try: db.commit()
        except IntegrityError: db.rollback()
    return RedirectResponse("/admin?view=sales-team", status_code=303)


@app.post("/admin/sales-people/{person_id}/update", dependencies=[Depends(require_admin)])
def update_sales_person(person_id: int, request: Request, name: str = Form(...), mobile: str = Form(...), db: Session = Depends(get_db)):
    person = db.get(SalesPerson, person_id)
    clean_mobile = re.sub(r"\D", "", mobile)
    if person and name.strip() and re.fullmatch(r"[6-9]\d{9}", clean_mobile):
        person.name = name.strip()
        person.mobile = clean_mobile
        try:
            db.commit()
            message = "Sales reference updated successfully."
        except IntegrityError:
            db.rollback()
            message = "That sales reference name already exists."
    else:
        message = "Enter a valid name and 10-digit mobile number."
    return RedirectResponse(f"/admin?view=sales-team&message={quote(message)}&section=sales-team", status_code=303)


@app.post("/admin/models/{model_id}/toggle", dependencies=[Depends(require_admin)])
def toggle_model(model_id: int, request: Request, db: Session = Depends(get_db)):
    model = db.get(CarModel, model_id)
    if model:
        model.active = not model.active
        db.commit()
    return RedirectResponse("/admin?view=models", status_code=303)


@app.post("/admin/models/{model_id}/update", dependencies=[Depends(require_admin)])
def update_model(model_id: int, request: Request, name: str = Form(...), db: Session = Depends(get_db)):
    model = db.get(CarModel, model_id)
    clean_name = name.strip()
    if model and clean_name:
        model.name = clean_name
        try:
            db.commit()
            message = "Model updated successfully."
        except IntegrityError:
            db.rollback()
            message = "That model already exists for this brand."
    else:
        message = "Model name cannot be empty."
    return RedirectResponse(f"/admin?view=models&message={quote(message)}&section=models", status_code=303)


@app.post("/admin/models/{model_id}/delete", dependencies=[Depends(require_admin)])
def delete_model(model_id: int, request: Request, db: Session = Depends(get_db)):
    model = db.get(CarModel, model_id)
    if not model:
        message = "Model not found."
    elif db.scalar(select(Enquiry.id).where(Enquiry.model_id == model_id).limit(1)):
        model.active = False
        db.commit()
        message = "Model has enquiry history, so it was hidden instead of deleting it."
    else:
        db.delete(model)
        db.commit()
        message = "Model deleted successfully."
    return RedirectResponse(f"/admin?view=models&message={quote(message)}&section=models", status_code=303)


@app.post("/admin/sales-people/{person_id}/toggle", dependencies=[Depends(require_admin)])
def toggle_person(person_id: int, request: Request, db: Session = Depends(get_db)):
    person = db.get(SalesPerson, person_id)
    if person:
        person.active = not person.active
        db.commit()
    return RedirectResponse("/admin?view=sales-team", status_code=303)
