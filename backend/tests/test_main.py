import pytest
from fastapi.testclient import TestClient
from fastapi.security import HTTPAuthorizationCredentials
import os

os.environ.setdefault("JWT_SECRET", "test-secret-with-sufficient-length-123456")
os.environ.setdefault("BROKER", "paper")
os.environ.setdefault("SKIP_DB_INIT", "1")

from backend.main import app, get_current_user, security

# Override the security dependency to return a mock credential
app.dependency_overrides[security] = lambda: HTTPAuthorizationCredentials(
    scheme="Bearer",
    credentials="dummy-token"
)

# Override get_current_user to return test user (this will still be called after security)
app.dependency_overrides[get_current_user] = lambda: {
    "user_id": 1,
    "role": "user",
    "email": "test@example.com",
}

client = TestClient(app)
CSRF_HEADERS = {
    "x-csrf-token": "abcdefghijklmnopqrstuvwxyzABCDEF12"
}

def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()

def test_login():
    response = client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "userpass"},
        headers=CSRF_HEADERS,
    )
    assert response.status_code == 200
    assert "token" in response.json()

def test_portfolio():
    response = client.get("/portfolio")
    assert response.status_code == 200

def test_readiness_endpoint_shape():
    response = client.get("/health/readiness")
    assert response.status_code in (200, 503)
    payload = response.json()
    assert "broker_mode" in payload
    assert "checks" in payload

def test_account_details():
    response = client.get("/account")
    assert response.status_code == 200
    data = response.json()
    assert "paper" in data
