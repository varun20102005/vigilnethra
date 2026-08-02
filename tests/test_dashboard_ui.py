"""
VigilNetra Unit Tests - Modern Telematics Dashboard & Static Asset Serving.
Tests rendering of root '/' index.html page and static asset serving (/static/css/styles.css, /static/js/app.js).
"""

import pytest

try:
    from fastapi.testclient import TestClient
    from main import app
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False


@pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI or TestClient not available")
def test_dashboard_index_route():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "VigilNetra" in response.text
    assert "Live GPS Tracking" in response.text


@pytest.mark.skipif(not HAS_FASTAPI, reason="FastAPI or TestClient not available")
def test_static_css_and_js_assets():
    client = TestClient(app)
    css_res = client.get("/static/css/styles.css")
    assert css_res.status_code == 200
    assert "card-glass" in css_res.text

    js_res = client.get("/static/js/app.js")
    assert js_res.status_code == 200
    assert "initLeafletMap" in js_res.text
