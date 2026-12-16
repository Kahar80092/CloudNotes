import re
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app


@pytest.fixture
def app(tmp_path, monkeypatch):
    # Developer settings must never affect the isolated test application.
    monkeypatch.setattr("config.load_dotenv", lambda *args: None)
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "0")
    monkeypatch.setenv("MAX_UPLOAD_MB", "20")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "UPLOAD_DIRECTORY": tmp_path / "uploads",
        "STORAGE_PROVIDER": "local",
        "AWS_S3_BUCKET": "test-bucket",
        "SESSION_COOKIE_SECURE": False,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def token(client, page):
    response = client.get(page)
    assert response.status_code == 200
    return re.search(r'name="csrf_token" value="([^"]+)"', response.text)[1]


def register(client, email="student@example.edu"):
    return client.post("/register", data={
        "csrf_token": token(client, "/register"),
        "full_name": "Priya Shah", "email": email, "password": "correct horse",
        "branch": "CSE", "semester": 5,
    })


def sign_in(client, email="student@example.edu"):
    return client.post("/login", data={
        "csrf_token": token(client, "/login"), "email": email, "password": "correct horse",
    })


@pytest.fixture
def student(client):
    assert register(client).status_code == 302
    assert sign_in(client).status_code == 302
    return client
