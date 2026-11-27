from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    slug: Mapped[str] = mapped_column(String(30), unique=True)
    dealership_name: Mapped[str] = mapped_column(String(100))
    company_name: Mapped[str] = mapped_column(String(120))
    cin: Mapped[str] = mapped_column(String(30), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    models: Mapped[list["CarModel"]] = relationship(back_populates="brand", cascade="all, delete-orphan")


class CarModel(Base):
    __tablename__ = "car_models"
    __table_args__ = (UniqueConstraint("brand_id", "name", name="uq_brand_model"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"))
    name: Mapped[str] = mapped_column(String(80))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    brand: Mapped[Brand] = relationship(back_populates="models")


class SalesPerson(Base):
    __tablename__ = "sales_people"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    mobile: Mapped[str] = mapped_column(String(10), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Enquiry(Base):
    __tablename__ = "enquiries"
    __table_args__ = (UniqueConstraint("mobile", "submission_date", name="uq_mobile_submission_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"))
    model_id: Mapped[int] = mapped_column(ForeignKey("car_models.id"))
    fuel_type: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(100))
    mobile: Mapped[str] = mapped_column(String(10))
    email: Mapped[str] = mapped_column(String(150))
    address: Mapped[str] = mapped_column(Text)
    enquired_on: Mapped[date] = mapped_column(Date)
    purchase_timeline: Mapped[str] = mapped_column(String(30))
    sales_person_id: Mapped[int] = mapped_column(ForeignKey("sales_people.id"))
    submission_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    brand: Mapped[Brand] = relationship()
    model: Mapped[CarModel] = relationship()
    sales_person: Mapped[SalesPerson] = relationship()

