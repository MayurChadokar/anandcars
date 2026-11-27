import os
from pathlib import Path

os.environ["SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient
from app.main import app


def test_home_and_brand_form():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "MG Select Indore" in response.text
        response = client.get("/enquiry/audi")
        assert response.status_code == 200
        assert "Audi Indore" in response.text
        assert "Choose a Audi model" in response.text
        assert "Fuel type" not in response.text
        assert 'name="sales_reference"' in response.text
        assert 'name="sales_person_id"' not in response.text
        assert 'id="enquired_on" name="enquired_on"' in response.text
        assert "readonly" in response.text


def test_invalid_brand_returns_404():
    with TestClient(app) as client:
        assert client.get("/enquiry/not-a-brand").status_code == 404


def test_brand_selection_route():
    with TestClient(app) as client:
        response = client.get("/select-brand")
        assert response.status_code == 200
        assert "Choose a brand" in response.text


def test_crm_and_csv_export():
    with TestClient(app) as client:
        protected = client.get("/admin", follow_redirects=False)
        assert protected.status_code == 303
        assert protected.headers["location"] == "/admin/login"
        login = client.post("/admin/login", data={"username": "admin", "password": "admin123"})
        assert login.status_code == 200
        response = client.get("/admin")
        assert response.status_code == 200
        assert "Enquiry dashboard" in response.text
        assert "Export CSV" in response.text
        export = client.get("/admin/enquiries/export")
        assert export.status_code == 200
        assert export.headers["content-type"].startswith("text/csv")
        assert "Customer" in export.content.decode("utf-8-sig")

