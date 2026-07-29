"""
Full-coverage tests for app/reports/pdf_generator.py
Targets:
  - _generate_with_reportlab() (lines 56-205)
  - _generate_html_pdf_fallback() (lines 207-261)
  - HAS_REPORTLAB True/False branches
"""
import os
import sys
import pytest
from unittest.mock import MagicMock, patch, call

# ── Inject reportlab mock BEFORE importing pdf_generator ─────────────────────
# Build a realistic mock module tree so HAS_REPORTLAB becomes True inside the module
_mock_colors = MagicMock()
_mock_colors.HexColor = lambda h: MagicMock(hexval=lambda: h)

_mock_letter = (612, 792)
_mock_pagesizes = MagicMock()
_mock_pagesizes.letter = _mock_letter

_mock_styles_mod = MagicMock()
_mock_styles_mod.getSampleStyleSheet.return_value = {
    'Heading1': MagicMock(),
    'Heading2': MagicMock(),
    'Normal': MagicMock(),
}
_mock_styles_mod.ParagraphStyle = MagicMock(return_value=MagicMock())

def _make_mock_doc(filename, *args, **kwargs):
    doc = MagicMock()
    def _build(story):
        os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
        with open(filename, "wb") as f:
            f.write(b"%PDF-1.4 Mock ReportLab Output")
    doc.build.side_effect = _build
    _mock_platypus.SimpleDocTemplate.return_value = doc
    return doc

_mock_platypus = MagicMock()
_mock_platypus.SimpleDocTemplate = MagicMock(side_effect=_make_mock_doc)
_mock_platypus.Paragraph = MagicMock(return_value=MagicMock())
_mock_platypus.Spacer = MagicMock(return_value=MagicMock())
_mock_platypus.Table = MagicMock(return_value=MagicMock())
_mock_platypus.TableStyle = MagicMock(return_value=MagicMock())
_mock_platypus.HRFlowable = MagicMock(return_value=MagicMock())
_mock_platypus.Image = MagicMock(return_value=MagicMock())

_mock_lib = MagicMock()
_mock_lib.colors = _mock_colors
_mock_lib.pagesizes = _mock_pagesizes
_mock_lib.styles = _mock_styles_mod
_mock_lib.units = MagicMock()

_mock_reportlab = MagicMock()
_mock_reportlab.lib = _mock_lib
_mock_reportlab.platypus = _mock_platypus

# Force reportlab to appear importable so HAS_REPORTLAB = True in the module
sys.modules['reportlab'] = _mock_reportlab
sys.modules['reportlab.lib'] = _mock_lib
sys.modules['reportlab.lib.pagesizes'] = _mock_pagesizes
sys.modules['reportlab.lib.colors'] = _mock_colors
sys.modules['reportlab.lib.styles'] = _mock_styles_mod
sys.modules['reportlab.lib.units'] = MagicMock()
sys.modules['reportlab.platypus'] = _mock_platypus

# Now import the module — HAS_REPORTLAB will be True because all imports succeed
import importlib
import app.reports.pdf_generator as _pdf_mod
# Force reload so it picks up our sys.modules mocks (may already be loaded)
_pdf_mod.HAS_REPORTLAB = True
_pdf_mod.SimpleDocTemplate = _mock_platypus.SimpleDocTemplate
_pdf_mod.Paragraph = _mock_platypus.Paragraph
_pdf_mod.Spacer = _mock_platypus.Spacer
_pdf_mod.Table = _mock_platypus.Table
_pdf_mod.TableStyle = _mock_platypus.TableStyle
_pdf_mod.HRFlowable = _mock_platypus.HRFlowable
_pdf_mod.colors = _mock_colors
_pdf_mod.getSampleStyleSheet = _mock_styles_mod.getSampleStyleSheet
_pdf_mod.ParagraphStyle = _mock_styles_mod.ParagraphStyle
_pdf_mod.letter = _mock_letter

from app.reports.pdf_generator import PDFIncidentReportGenerator


# ── Minimal incident_data fixture ────────────────────────────────────────────
MINIMAL_INCIDENT = {
    "event_id": "EVT_TEST_001",
    "severity": "CRITICAL",
    "timestamp": "2026-01-15T08:30:00Z",
    "latitude": 12.9716,
    "longitude": 77.5946,
    "speed_kmh": 87.5,
    "max_g_force": 4.8,
    "video_clip_path": "reports/clips/cam_1.mp4",
}

FULL_INCIDENT = {
    **MINIMAL_INCIDENT,
    "event_id": "EVT_TEST_002",
    "severity": "HIGH",
    "vehicle": {
        "vehicle_id": "KA01AB1234",
        "vin": "1HGCR2F83HA00000",
        "make": "Toyota",
        "model": "RAV4",
        "year": 2024,
        "plate": "KA-01-AB-1234",
    },
    "driver": {
        "full_name": "Rahul Nandhan",
        "license": "DL-123456",
        "phone": "+91-9999999999",
    },
    "sos_details": {
        "sms_status": "DISPATCHED",
        "call_status": "COMPLETED",
        "battery": "4.15V (92%)",
    },
}


class TestPDFIncidentReportGeneratorInit:
    def test_init_creates_output_dir(self, tmp_path):
        out_dir = tmp_path / "pdf_reports"
        gen = PDFIncidentReportGenerator(output_dir=str(out_dir))
        assert out_dir.exists()
        assert gen.output_dir == str(out_dir)

    def test_default_output_dir_created(self, tmp_path):
        custom = str(tmp_path / "custom_reports")
        gen = PDFIncidentReportGenerator(output_dir=custom)
        assert os.path.isdir(custom)


class TestGeneratePDFReport:
    def test_generate_pdf_uses_reportlab_when_available(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        # HAS_REPORTLAB is True (we set it above)
        result = gen.generate_pdf_report(MINIMAL_INCIDENT)
        assert "EVT_TEST_001" in result
        assert result.endswith(".pdf")

    def test_generate_pdf_output_path_format(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        result = gen.generate_pdf_report({"event_id": "MYEVENT"})
        assert "MYEVENT" in os.path.basename(result)

    def test_generate_pdf_fallback_when_reportlab_false(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        original = _pdf_mod.HAS_REPORTLAB
        try:
            _pdf_mod.HAS_REPORTLAB = False
            result = gen.generate_pdf_report(MINIMAL_INCIDENT)
            assert os.path.exists(result)
            content = open(result, encoding="utf-8").read()
            assert "EVT_TEST_001" in content
        finally:
            _pdf_mod.HAS_REPORTLAB = original

    def test_generate_pdf_fallback_on_reportlab_exception(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        # Make SimpleDocTemplate.build raise so it falls through to HTML fallback
        _mock_platypus.SimpleDocTemplate.return_value.build.side_effect = Exception("Build error")
        try:
            result = gen.generate_pdf_report(MINIMAL_INCIDENT)
            # Should fall back to HTML
            assert os.path.exists(result)
        finally:
            _mock_platypus.SimpleDocTemplate.return_value.build.side_effect = None


class TestGenerateWithReportlab:
    def test_builds_document(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "test.pdf")
        gen._generate_with_reportlab(MINIMAL_INCIDENT, pdf_path)
        _mock_platypus.SimpleDocTemplate.return_value.build.assert_called()

    def test_critical_severity_color(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "test_critical.pdf")
        data = {**MINIMAL_INCIDENT, "severity": "CRITICAL"}
        gen._generate_with_reportlab(data, pdf_path)
        # Should not raise

    def test_non_critical_severity_color(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "test_major.pdf")
        data = {**MINIMAL_INCIDENT, "severity": "MAJOR"}
        gen._generate_with_reportlab(data, pdf_path)

    def test_full_incident_with_all_fields(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "test_full.pdf")
        gen._generate_with_reportlab(FULL_INCIDENT, pdf_path)
        _mock_platypus.SimpleDocTemplate.return_value.build.assert_called()

    def test_missing_optional_fields_defaults(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "test_minimal.pdf")
        # Minimal data — relies on get() defaults inside the method
        gen._generate_with_reportlab({"event_id": "EVT_MIN"}, pdf_path)

    def test_returns_pdf_path(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "ret_test.pdf")
        result = gen._generate_with_reportlab(MINIMAL_INCIDENT, pdf_path)
        assert result == pdf_path

    def test_sos_details_custom(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "sos.pdf")
        data = {
            **MINIMAL_INCIDENT,
            "sos_details": {"sms_status": "PENDING", "call_status": "FAILED", "battery": "3.7V (40%)"},
        }
        gen._generate_with_reportlab(data, pdf_path)

    def test_vehicle_driver_from_top_level_data(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "veh_drv.pdf")
        # No nested vehicle/driver keys — falls back to internal defaults
        gen._generate_with_reportlab(MINIMAL_INCIDENT, pdf_path)

    def test_video_link_from_report_path(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "video_link.pdf")
        data = {**MINIMAL_INCIDENT, "report_path": "reports/test/report.pdf"}
        del data["video_clip_path"]
        gen._generate_with_reportlab(data, pdf_path)


class TestGenerateHTMLFallback:
    def test_creates_html_file(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback.pdf")
        result = gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        assert result == pdf_path
        assert os.path.exists(pdf_path)

    def test_html_contains_event_id(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback2.pdf")
        gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "EVT_TEST_001" in content

    def test_html_contains_severity(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback3.pdf")
        gen._generate_html_pdf_fallback(FULL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "HIGH" in content

    def test_html_contains_gps_maps_link(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_gps.pdf")
        gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "google.com/maps" in content
        assert "12.9716" in content

    def test_html_fallback_missing_optional_fields(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_min.pdf")
        # Only event_id provided; all else uses defaults
        result = gen._generate_html_pdf_fallback({"event_id": "EVT_MIN_HTML"}, pdf_path)
        content = open(result, encoding="utf-8").read()
        assert "EVT_MIN_HTML" in content

    def test_html_contains_severity_level_key(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_sev.pdf")
        # Uses severity_level key (alternate)
        data = {**MINIMAL_INCIDENT, "severity_level": "LOW"}
        del data["severity"]
        gen._generate_html_pdf_fallback(data, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "LOW" in content

    def test_html_contains_speed(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_speed.pdf")
        gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "87.5" in content

    def test_html_contains_g_force(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_gforce.pdf")
        gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "4.80" in content

    def test_html_video_clip_path(self, tmp_path):
        gen = PDFIncidentReportGenerator(output_dir=str(tmp_path))
        pdf_path = str(tmp_path / "fallback_vid.pdf")
        gen._generate_html_pdf_fallback(MINIMAL_INCIDENT, pdf_path)
        content = open(pdf_path, encoding="utf-8").read()
        assert "cam_1.mp4" in content
