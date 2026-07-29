"""
VigilNetra Integration Tests - FastAPI Router Endpoints.
"""

import pytest

try:
    from fastapi.testclient import TestClient
    from main import app
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False


@pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI or TestClient not installed in global env")
def test_status_endpoint():
    client = TestClient(app)
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert "cpu_usage_percent" in data


@pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI or TestClient not installed in global env")
def test_live_telemetry_endpoint():
    client = TestClient(app)
    response = client.get("/api/telemetry/live")
    assert response.status_code == 200
    data = response.json()
    assert "gps" in data
    assert "sensors" in data


@pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI or TestClient not installed in global env")
def test_incidents_endpoint():
    client = TestClient(app)
    response = client.get("/api/incidents")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
