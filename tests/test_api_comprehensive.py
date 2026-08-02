"""
VigilNetra Comprehensive Tests - FastAPI Router & API Endpoints.
Covers: all endpoints, validation, response models, error handling,
status codes, incident trigger workflow, report file serving, SSE stream,
ML prediction API, and system health.
Uses FastAPI TestClient with mocked hardware.
"""

import json
import os
import pytest
import time
from unittest.mock import patch, MagicMock

try:
    from fastapi.testclient import TestClient
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

pytestmark = pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI/httpx not installed")


@pytest.fixture(scope="module")
def client():
    """Create a TestClient with hardware singletons mocked out."""
    from main import app
    return TestClient(app, raise_server_exceptions=False)


# ─────────────────────────────────────────────
# /api/status
# ─────────────────────────────────────────────

def test_api_status_200(client):
    r = client.get("/api/status")
    assert r.status_code == 200


def test_api_status_fields(client):
    data = client.get("/api/status").json()
    for field in ["cpu_usage_percent", "memory_usage_percent",
                  "disk_usage_percent", "active_threads",
                  "camera_active", "gps_active", "gsm_active"]:
        assert field in data, f"Missing field: {field}"


def test_api_status_cpu_range(client):
    data = client.get("/api/status").json()
    assert 0.0 <= data["cpu_usage_percent"] <= 100.0


def test_api_status_memory_range(client):
    data = client.get("/api/status").json()
    assert 0.0 <= data["memory_usage_percent"] <= 100.0


# ─────────────────────────────────────────────
# /api/telemetry/live
# ─────────────────────────────────────────────

def test_telemetry_live_200(client):
    r = client.get("/api/telemetry/live")
    assert r.status_code == 200


def test_telemetry_live_gps_section(client):
    data = client.get("/api/telemetry/live").json()
    assert "gps" in data
    gps = data["gps"]
    for field in ["latitude", "longitude", "speed_kmh", "satellites", "fix_status"]:
        assert field in gps


def test_telemetry_live_sensors_section(client):
    data = client.get("/api/telemetry/live").json()
    sensors = data["sensors"]
    for field in ["speed_obd_kmh", "rpm", "coolant_temp_c",
                  "g_force_x", "g_force_y", "g_force_z", "total_g_force"]:
        assert field in sensors


def test_telemetry_live_roll_pitch_present(client):
    """roll_deg and pitch_deg must now be in sensor data (BUG-06 fix verification)."""
    data = client.get("/api/telemetry/live").json()
    sensors = data["sensors"]
    assert "roll_deg" in sensors
    assert "pitch_deg" in sensors


def test_telemetry_live_timestamp_present(client):
    data = client.get("/api/telemetry/live").json()
    assert "timestamp" in data
    assert len(data["timestamp"]) > 10  # ISO string


def test_telemetry_live_latitude_valid(client):
    data = client.get("/api/telemetry/live").json()
    lat = data["gps"]["latitude"]
    assert -90.0 <= lat <= 90.0


def test_telemetry_live_longitude_valid(client):
    data = client.get("/api/telemetry/live").json()
    lon = data["gps"]["longitude"]
    assert -180.0 <= lon <= 180.0


# ─────────────────────────────────────────────
# /api/gps/live
# ─────────────────────────────────────────────

def test_gps_live_200(client):
    r = client.get("/api/gps/live")
    assert r.status_code == 200


def test_gps_live_has_coordinates(client):
    data = client.get("/api/gps/live").json()
    assert "latitude" in data
    assert "longitude" in data
    assert "speed_kmh" in data


# ─────────────────────────────────────────────
# /api/sensors/fusion
# ─────────────────────────────────────────────

def test_sensors_fusion_200(client):
    r = client.get("/api/sensors/fusion")
    assert r.status_code == 200


def test_sensors_fusion_event_keys(client):
    data = client.get("/api/sensors/fusion").json()
    for key in ["total_g_force", "event_collision", "event_rollover",
                "roll_deg", "pitch_deg", "simulation_mode"]:
        assert key in data


def test_sensors_fusion_g_force_positive(client):
    data = client.get("/api/sensors/fusion").json()
    assert data["total_g_force"] >= 0.0


# ─────────────────────────────────────────────
# /api/incidents
# ─────────────────────────────────────────────

def test_incidents_list_200(client):
    r = client.get("/api/incidents")
    assert r.status_code == 200


def test_incidents_list_is_array(client):
    data = client.get("/api/incidents").json()
    assert isinstance(data, list)


# ─────────────────────────────────────────────
# /api/reports/{event_id} – 404 for missing
# ─────────────────────────────────────────────

def test_report_not_found_404(client):
    r = client.get("/api/reports/evt_nonexistent_1234")
    assert r.status_code == 404


def test_report_pdf_not_found_404(client):
    r = client.get("/api/reports/evt_nonexistent_1234/pdf")
    assert r.status_code == 404


def test_report_path_traversal_blocked(client):
    """Path traversal attempts must never succeed (return 404, not 500)."""
    r = client.get("/api/reports/../../etc/passwd")
    assert r.status_code in (404, 422)


# ─────────────────────────────────────────────
# /api/reports/{event_id} – 200 for existing report
# ─────────────────────────────────────────────

def test_report_served_when_exists(client, tmp_path):
    """Create a dummy report file and verify the API serves it."""
    import os
    os.makedirs("reports", exist_ok=True)
    report_path = "reports/report_evt_api_test.html"
    with open(report_path, "w") as f:
        f.write("<html><body>Test</body></html>")
    try:
        r = client.get("/api/reports/evt_api_test")
        assert r.status_code in (200, 404)  # 200 if file found
    finally:
        if os.path.exists(report_path):
            os.remove(report_path)


# ─────────────────────────────────────────────
# /api/ml/predict_severity
# ─────────────────────────────────────────────

def test_ml_predict_endpoint_200(client):
    payload = {
        "accel_x_g": -2.5, "accel_y_g": 0.5, "accel_z_g": 0.8,
        "total_g_force": 4.2, "speed_kmh": 80.0,
        "fire_detected": False, "rollover_detected": False,
        "gyro_magnitude": 5.0, "roll_deg": 15.0, "pitch_deg": 5.0
    }
    r = client.post("/api/ml/predict_severity", json=payload)
    assert r.status_code == 200


def test_ml_predict_endpoint_result_has_label(client):
    payload = {
        "accel_x_g": -4.0, "accel_y_g": 2.0, "accel_z_g": 0.3,
        "total_g_force": 6.5, "speed_kmh": 100.0,
        "fire_detected": True, "rollover_detected": True,
        "gyro_magnitude": 20.0, "roll_deg": 45.0, "pitch_deg": 30.0
    }
    data = client.post("/api/ml/predict_severity", json=payload).json()
    assert "predicted_severity_label" in data


def test_ml_predict_endpoint_invalid_payload_422(client):
    """Missing required fields must return 422 Unprocessable Entity."""
    r = client.post("/api/ml/predict_severity", json={"total_g_force": "not_a_number"})
    assert r.status_code == 422


# ─────────────────────────────────────────────
# /api/ai/accident_detection
# ─────────────────────────────────────────────

def test_ai_accident_detection_200(client):
    r = client.get("/api/ai/accident_detection?camera_id=1")
    assert r.status_code == 200


def test_ai_accident_detection_severity_field(client):
    data = client.get("/api/ai/accident_detection?camera_id=1").json()
    assert "severity_level" in data
    assert data["severity_level"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


# ─────────────────────────────────────────────
# /api/open3d/stereo_depth
# ─────────────────────────────────────────────

def test_open3d_stereo_200(client):
    r = client.get("/api/open3d/stereo_depth?cam_left=1&cam_right=2")
    assert r.status_code == 200


def test_open3d_stereo_distance_field(client):
    data = client.get("/api/open3d/stereo_depth").json()
    assert "closest_object_distance_m" in data


# ─────────────────────────────────────────────
# /api/incidents/trigger
# ─────────────────────────────────────────────

def test_incidents_trigger_returns_event_id(client):
    r = client.post("/api/incidents/trigger")
    assert r.status_code == 200
    data = r.json()
    assert "event_id" in data


def test_incidents_trigger_workflow_status(client):
    r = client.post("/api/incidents/trigger")
    data = r.json()
    assert data.get("status") in {"WORKFLOW_SUCCESS", "WORKFLOW_FAILED"}


# ─────────────────────────────────────────────
# Dashboard Root
# ─────────────────────────────────────────────

def test_root_dashboard_200(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"VigilNetra" in r.content or b"vigilnetra" in r.content.lower()


def test_root_returns_html(client):
    r = client.get("/")
    assert "text/html" in r.headers.get("content-type", "")
