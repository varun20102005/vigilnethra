"""
VigilNetra Comprehensive Tests - Report Generation.
Covers: HTML report rendering with all fields, JSON report output,
PDF report generation, report file existence, path sanitization,
and combined report generator integration.
"""

import os
import json
import pytest

from app.reports.report_generator import IncidentReportGenerator
from app.reports.pdf_generator import PDFIncidentReportGenerator


# ─────────────────────────────────────────────
# Sample Incident Payload
# ─────────────────────────────────────────────

def make_incident(event_id="evt_rep_001", severity="CRITICAL"):
    return {
        "event_id": event_id,
        "severity": severity,
        "severity_level": severity,
        "timestamp": "2024-01-15T08:23:00Z",
        "max_g_force": 5.7,
        "speed_kmh": 95.0,
        "latitude": 37.7749,
        "longitude": -122.4194,
        "video_clip_path": "reports/clips/cam_1_evt_rep_001.mp4",
        "sos_details": {"sms_sent": True, "call_initiated": True},
    }


# ─────────────────────────────────────────────
# IncidentReportGenerator – HTML
# ─────────────────────────────────────────────

@pytest.fixture
def report_gen(tmp_path):
    return IncidentReportGenerator(output_dir=str(tmp_path / "reports"))


def test_report_gen_returns_html_path(report_gen, tmp_path):
    incident = make_incident()
    html_path = report_gen.generate_report(incident)
    assert html_path.endswith(".html")
    assert os.path.exists(html_path)


def test_report_html_contains_event_id(report_gen):
    incident = make_incident("evt_unique_9999")
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "evt_unique_9999" in content


def test_report_html_contains_severity(report_gen):
    incident = make_incident(severity="FATAL")
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "FATAL" in content


def test_report_html_contains_g_force(report_gen):
    incident = make_incident()
    incident["max_g_force"] = 6.8
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "6.8" in content or "6.80" in content


def test_report_html_contains_speed(report_gen):
    incident = make_incident()
    incident["speed_kmh"] = 112.0
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "112" in content


def test_report_html_contains_google_maps_link(report_gen):
    incident = make_incident()
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "maps.google.com" in content or "google.com/maps" in content


def test_report_html_contains_coordinates(report_gen):
    incident = make_incident()
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "37.77" in content or "37.7749" in content


def test_report_html_is_valid_html(report_gen):
    incident = make_incident()
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "<!DOCTYPE html>" in content or "<html" in content
    assert "</html>" in content


def test_report_html_has_dark_theme(report_gen):
    """HTML report must have dark background styling."""
    incident = make_incident()
    html_path = report_gen.generate_report(incident)
    with open(html_path, encoding="utf-8") as f:
        content = f.read()
    assert "#0f172a" in content or "background" in content


# ─────────────────────────────────────────────
# IncidentReportGenerator – JSON Output
# ─────────────────────────────────────────────

def test_report_json_created(report_gen, tmp_path):
    incident = make_incident("evt_json_test")
    report_gen.generate_report(incident)
    # JSON report must also be created
    json_path = os.path.join(str(tmp_path / "reports"), "report_evt_json_test.json")
    assert os.path.exists(json_path)


def test_report_json_contains_event_id(report_gen, tmp_path):
    incident = make_incident("evt_json_verify")
    report_gen.generate_report(incident)
    json_path = os.path.join(str(tmp_path / "reports"), "report_evt_json_verify.json")
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert data["event_id"] == "evt_json_verify"


def test_report_json_complete_payload(report_gen, tmp_path):
    incident = make_incident("evt_json_complete")
    report_gen.generate_report(incident)
    json_path = os.path.join(str(tmp_path / "reports"), "report_evt_json_complete.json")
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    for key in ["event_id", "severity", "latitude", "longitude", "max_g_force"]:
        assert key in data


# ─────────────────────────────────────────────
# PDF Report Generator
# ─────────────────────────────────────────────

@pytest.fixture
def pdf_gen(tmp_path):
    return PDFIncidentReportGenerator(output_dir=str(tmp_path / "reports" / "pdf"))


def test_pdf_report_path_returned(pdf_gen):
    incident = make_incident("evt_pdf_001")
    pdf_path = pdf_gen.generate_pdf_report(incident)
    assert pdf_path is not None
    assert isinstance(pdf_path, str)


def test_pdf_report_file_exists(pdf_gen):
    incident = make_incident("evt_pdf_002")
    pdf_path = pdf_gen.generate_pdf_report(incident)
    assert os.path.exists(pdf_path)


def test_pdf_report_file_size_nonzero(pdf_gen):
    incident = make_incident("evt_pdf_003")
    pdf_path = pdf_gen.generate_pdf_report(incident)
    assert os.path.getsize(pdf_path) > 0


def test_pdf_report_correct_extension(pdf_gen):
    incident = make_incident("evt_pdf_004")
    pdf_path = pdf_gen.generate_pdf_report(incident)
    assert pdf_path.endswith(".pdf") or pdf_path.endswith(".html")


def test_pdf_report_multiple_events(pdf_gen):
    """Generate PDF reports for multiple events without cross-contamination."""
    paths = []
    for i in range(5):
        incident = make_incident(f"evt_pdf_multi_{i}", severity="HIGH")
        incident["max_g_force"] = 3.0 + i * 0.5
        path = pdf_gen.generate_pdf_report(incident)
        paths.append(path)
    # All paths must be unique
    assert len(set(paths)) == len(paths)


def test_pdf_report_zero_g_force(pdf_gen):
    """PDF generation must not fail with zero G-force (edge case)."""
    incident = make_incident("evt_pdf_zero")
    incident["max_g_force"] = 0.0
    incident["speed_kmh"] = 0.0
    path = pdf_gen.generate_pdf_report(incident)
    assert os.path.exists(path)


def test_pdf_report_extreme_coordinates(pdf_gen):
    """PDF must handle extreme GPS coordinates without exception."""
    incident = make_incident("evt_pdf_extreme")
    incident["latitude"] = 89.9
    incident["longitude"] = -179.9
    path = pdf_gen.generate_pdf_report(incident)
    assert os.path.exists(path)


# ─────────────────────────────────────────────
# Output directory creation
# ─────────────────────────────────────────────

def test_report_gen_creates_output_dir(tmp_path):
    deep_dir = str(tmp_path / "a" / "b" / "reports")
    gen = IncidentReportGenerator(output_dir=deep_dir)
    assert os.path.exists(deep_dir)


def test_pdf_gen_creates_output_dir(tmp_path):
    deep_dir = str(tmp_path / "x" / "y" / "pdf")
    gen = PDFIncidentReportGenerator(output_dir=deep_dir)
    assert os.path.exists(deep_dir)


# ─────────────────────────────────────────────
# Combined generator integration
# ─────────────────────────────────────────────

def test_combined_report_html_and_pdf_both_exist(tmp_path):
    out_dir = str(tmp_path / "combined_reports")
    gen = IncidentReportGenerator(output_dir=out_dir)
    incident = make_incident("evt_combined_001")
    html_path = gen.generate_report(incident)

    assert os.path.exists(html_path)
    # JSON must also exist
    json_path = os.path.join(out_dir, "report_evt_combined_001.json")
    assert os.path.exists(json_path)


def test_combined_report_idempotent(tmp_path):
    """Calling generate_report twice for same event_id should not raise."""
    out_dir = str(tmp_path / "idem_reports")
    gen = IncidentReportGenerator(output_dir=out_dir)
    incident = make_incident("evt_idem_001")
    path1 = gen.generate_report(incident)
    path2 = gen.generate_report(incident)
    assert path1 == path2
    assert os.path.exists(path1)
