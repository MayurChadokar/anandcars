import os
import random
import re
from datetime import date
from typing import Optional
from urllib.parse import quote

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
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

FUEL_TYPES = ("Petrol", "Diesel", "EV")
TIMELINES = ("Immediately", "1 week", "1 month", "Not Sure")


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
        {"brand": brand, "models": models, "people": people, "fuel_types": FUEL_TYPES, "timelines": TIMELINES,
         "today": date.today().isoformat(), "captcha": make_captcha(request), "error": error, "values": values or {}},
    )


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    brands = db.scalars(select(Brand).where(Brand.active.is_(True)).order_by(Brand.id)).all()
    return templates.TemplateResponse(request, "index.html", {"brands": brands})


@app.get("/enquiry/{brand_slug}", response_class=HTMLResponse)
def enquiry_form(brand_slug: str, request: Request, db: Session = Depends(get_db)):
    return render_form(request, db, brand_slug)


@app.post("/enquiry/{brand_slug}", response_class=HTMLResponse)
def submit_enquiry(
    brand_slug: str, request: Request, model_id: int = Form(...), fuel_type: str = Form(...),
    name: str = Form(...), mobile: str = Form(...), email: str = Form(...), address: str = Form(...),
    enquired_on: date = Form(...), purchase_timeline: str = Form(...), sales_person_id: int = Form(...),
    captcha: str = Form(...), db: Session = Depends(get_db),
):
    values = {"model_id": model_id, "fuel_type": fuel_type, "name": name, "mobile": mobile, "email": email,
              "address": address, "enquired_on": enquired_on.isoformat(), "purchase_timeline": purchase_timeline,
              "sales_person_id": sales_person_id}
    brand = db.scalar(select(Brand).where(Brand.slug == brand_slug, Brand.active.is_(True)))
    model = db.scalar(select(CarModel).where(CarModel.id == model_id, CarModel.brand_id == (brand.id if brand else -1), CarModel.active.is_(True)))
    person = db.scalar(select(SalesPerson).where(SalesPerson.id == sales_person_id, SalesPerson.active.is_(True)))
    mobile = re.sub(r"\D", "", mobile)
    error = None
    if captcha.strip() != request.session.pop("captcha_answer", None):
        error = "Captcha answer is incorrect. Please try again."
    elif not brand or not model:
        error = "Please select a valid brand model."
    elif not person:
        error = "Please select a valid sales person."
    elif fuel_type not in FUEL_TYPES or purchase_timeline not in TIMELINES:
        error = "Please select valid form options."
    elif not re.fullmatch(r"[6-9]\d{9}", mobile):
        error = "Enter a valid 10-digit Indian mobile number."
    if error:
        values["mobile"] = mobile
        return render_form(request, db, brand_slug, error, values)

    db.add(Enquiry(brand_id=brand.id, model_id=model.id, fuel_type=fuel_type, name=name.strip(), mobile=mobile,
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


@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request, db: Session = Depends(get_db)):
    brands = db.scalars(select(Brand).order_by(Brand.id)).all()
    people = db.scalars(select(SalesPerson).order_by(SalesPerson.name)).all()
    enquiries = db.scalars(select(Enquiry).order_by(Enquiry.created_at.desc()).limit(100)).all()
    return templates.TemplateResponse(request, "admin/index.html", {"brands": brands, "people": people, "enquiries": enquiries})


@app.post("/admin/models")
def add_model(brand_id: int = Form(...), name: str = Form(...), db: Session = Depends(get_db)):
    if name.strip():
        db.add(CarModel(brand_id=brand_id, name=name.strip()))
        try: db.commit()
        except IntegrityError: db.rollback()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/sales-people")
def add_sales_person(name: str = Form(...), db: Session = Depends(get_db)):
    if name.strip():
        db.add(SalesPerson(name=name.strip()))
        try: db.commit()
        except IntegrityError: db.rollback()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/models/{model_id}/toggle")
def toggle_model(model_id: int, db: Session = Depends(get_db)):
    model = db.get(CarModel, model_id)
    if model:
        model.active = not model.active
        db.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/sales-people/{person_id}/toggle")
def toggle_person(person_id: int, db: Session = Depends(get_db)):
    person = db.get(SalesPerson, person_id)
    if person:
        person.active = not person.active
        db.commit()
    return RedirectResponse("/admin", status_code=303)
