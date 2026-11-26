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


def test_invalid_brand_returns_404():
    with TestClient(app) as client:
        assert client.get("/enquiry/not-a-brand").status_code == 404

