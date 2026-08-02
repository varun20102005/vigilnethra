"""
VigilNetra Unit Tests - Automated PDF Accident Report Generator.
Tests PDF generation for crash incident records including vehicle profile, driver details,
GPS location, timestamp, sensor telemetry, video clip links, and SIM800L SOS status.
"""

import os
from app.reports.pdf_generator import PDFIncidentReportGenerator
from app.reports.report_generator import IncidentReportGenerator


def test_pdf_report_generation(tmp_path):
    pdf_dir = tmp_path / "pdf_reports"
    generator = PDFIncidentReportGenerator(output_dir=str(pdf_dir))

    incident_data = {
        "event_id": "evt_test_pdf_77",
        "severity": "CRITICAL",
        "timestamp": "2026-07-28 23:45:00 UTC",
        "max_g_force": 6.8,
        "speed_kmh": 115.0,
        "latitude": 37.7749,
        "longitude": -122.4194,
        "video_clip_path": "reports/clips/2026-07-28/incident_77/cam_1.mp4",
        "vehicle": {"make": "Toyota", "model": "RAV4", "year": 2024, "vin": "1HGCR2F83HA00000", "plate": "CA-9X88"},
        "driver": {"full_name": "Alice Smith", "license": "DL-998877", "phone": "+1 555-0192"},
        "sos_details": {"sms_status": "DISPATCHED", "call_status": "COMPLETED", "battery": "4.18V (95%)"}
    }

    pdf_file = generator.generate_pdf_report(incident_data)
    assert os.path.exists(pdf_file)
    assert pdf_file.endswith(".pdf")


def test_combined_incident_report_generator(tmp_path):
    rep_dir = tmp_path / "reports_all"
    gen = IncidentReportGenerator(output_dir=str(rep_dir))

    incident_data = {
        "event_id": "evt_full_88",
        "severity": "HIGH",
        "max_g_force": 4.2,
        "speed_kmh": 75.0,
        "latitude": 37.7749,
        "longitude": -122.4194
    }

    html_file = gen.generate_report(incident_data)
    assert os.path.exists(html_file)
    assert os.path.exists(os.path.join(str(rep_dir), "report_evt_full_88.json"))
    assert os.path.exists(os.path.join(str(rep_dir), "pdf", "report_evt_full_88.pdf"))
