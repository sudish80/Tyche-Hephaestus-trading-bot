#!/usr/bin/env python
"""Quick test of the new settings broker selection endpoint."""

import os
import sys

os.environ.setdefault("JWT_SECRET", "test-secret-key")
os.environ.setdefault("BROKER", "paper")
os.environ.setdefault("SKIP_DB_INIT", "1")

from fastapi.testclient import TestClient
from fastapi.security import HTTPAuthorizationCredentials
from backend.main import app, get_current_user, security

# Override auth for testing
app.dependency_overrides[security] = lambda: HTTPAuthorizationCredentials(scheme="Bearer", credentials="test")
app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "role": "user", "email": "test@example.com"}

client = TestClient(app)

# Test 1: Get settings with broker info
print("=" * 60)
print("[TEST 1] GET /settings - Should return current broker and available brokers")
print("=" * 60)
response = client.get("/settings")
assert response.status_code == 200, f"Expected 200, got {response.status_code}"
data = response.json()
print(f"Status: {response.status_code}")
print(f"Broker: {data.get('current_broker')}")
print(f"Mode: {data.get('mode')}")
print(f"Available: {data.get('available_brokers')}")
assert "current_broker" in data, "Missing current_broker"
assert "available_brokers" in data, "Missing available_brokers"
assert "mode" in data, "Missing mode"
print("✅ PASS\n")

# Test 2: POST settings with broker change request
print("=" * 60)
print("[TEST 2] POST /settings - Request broker change to alpaca")
print("=" * 60)
response = client.post(
    "/settings",
    json={
        "broker": "alpaca",
        "auto_rebalance": True,
        "notification_email": "test@example.com",
        "risk_limit": 0.1,
        "trade_size": 1000
    }
)
assert response.status_code == 200, f"Expected 200, got {response.status_code}"
data = response.json()
print(f"Status: {response.status_code}")
print(f"Requested Broker: {data.get('requested_broker')}")
print(f"Mode: {data.get('mode')}")
print(f"Warnings: {data.get('warnings', [])}")
assert data["requested_broker"] == "alpaca", "Broker not set correctly"
print("✅ PASS\n")

# Test 3: Verify paper mode returns no warnings
print("=" * 60)
print("[TEST 3] POST /settings - Paper mode should have no warnings")
print("=" * 60)
response = client.post(
    "/settings",
    json={
        "broker": "paper",
        "auto_rebalance": False,
        "notification_email": "user@example.com",
        "risk_limit": 0.2,
        "trade_size": 2000
    }
)
assert response.status_code == 200
data = response.json()
print(f"Status: {response.status_code}")
print(f"Requested Broker: {data.get('requested_broker')}")
print(f"Warnings: {data.get('warnings', [])}")
assert data["requested_broker"] == "paper"
assert len(data.get("warnings", [])) == 0, "Paper mode should have no warnings"
print("✅ PASS\n")

# Test 4: Invalid broker should fail
print("=" * 60)
print("[TEST 4] POST /settings - Invalid broker should return 400")
print("=" * 60)
response = client.post(
    "/settings",
    json={
        "broker": "invalid_broker",
        "auto_rebalance": True,
        "notification_email": "test@example.com",
        "risk_limit": 0.1,
        "trade_size": 1000
    }
)
assert response.status_code == 400, f"Expected 400, got {response.status_code}"
print(f"Status: {response.status_code}")
print(f"Detail: {response.json().get('detail')}")
print("✅ PASS\n")

print("\n" + "=" * 60)
print("ALL TESTS PASSED ✅")
print("=" * 60)
print("""
Summary:
- Settings endpoint now returns current broker and available brokers
- Users can request broker changes via POST /settings
- Paper mode can be selected without warnings
- Real brokers show warnings if API keys not configured
- Invalid brokers are rejected with 400 error
""")
