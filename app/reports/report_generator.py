"""
VigilNetra Incident Report Generator.
Generates HTML, JSON, and PDF Black Box investigation reports.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any
from app.reports.pdf_generator import PDFIncidentReportGenerator

logger = logging.getLogger("VigilNetra.Reports")


class IncidentReportGenerator:
    """Generates complete HTML, JSON, and PDF Black Box investigation reports."""

    def __init__(self, output_dir: str = "reports"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.pdf_gen = PDFIncidentReportGenerator(output_dir=os.path.join(self.output_dir, "pdf"))

    def generate_report(self, incident_data: Dict[str, Any]) -> str:
        """
        Generates HTML, JSON, and PDF reports for specified incident event data.
        Returns the primary HTML report file path.
        """
        event_id = incident_data.get("event_id", "evt_unknown")

        # 1. Generate JSON Report
        json_path = os.path.join(self.output_dir, f"report_{event_id}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(incident_data, f, indent=2)

        # 2. Generate PDF Report
        try:
            self.pdf_gen.generate_pdf_report(incident_data)
        except Exception as e:
            logger.error(f"Error generating PDF report: {e}")

        # 3. Generate Primary HTML Report
        html_path = os.path.join(self.output_dir, f"report_{event_id}.html")
        html_content = self._render_html_report(incident_data)

        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        logger.info(f"Generated Black Box incident reports: {html_path}")
        return html_path

    def _render_html_report(self, data: Dict[str, Any]) -> str:
        event_id = data.get("event_id", "N/A")
        severity = data.get("severity", data.get("severity_level", "HIGH"))
        lat = data.get("latitude", 37.7749)
        lon = data.get("longitude", -122.4194)
        maps_url = f"https://www.google.com/maps?q={lat},{lon}"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>VigilNetra Investigation Report - {event_id}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }}
        .card {{ background: #1e293b; border-radius: 12px; padding: 24px; box-shadow: 0 10px 30px rgba(0,0,0,0.5); border: 1px solid #334155; }}
        h1 {{ color: #38bdf8; margin-top: 0; }}
        .badge {{ background: #ef4444; color: white; padding: 6px 12px; border-radius: 6px; font-weight: bold; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
        td, th {{ border: 1px solid #334155; padding: 12px; font-size: 14px; }}
        th {{ background: #0f172a; color: #94a3b8; text-align: left; }}
        a {{ color: #38bdf8; text-decoration: none; }}
    </style>
</head>
<body>
    <div class="card">
        <h1>🛡️ VigilNetra Automotive Black Box Report</h1>
        <p style="color: #94a3b8;">Event ID: <code>{event_id}</code> | Time: {data.get('timestamp', datetime.now(timezone.utc).isoformat())}</p>
        
        <table>
            <tr><th>Severity Level</th><td><span class="badge">{severity}</span></td><th>Peak G-Force</th><td><strong style="color:#ef4444;">{data.get('max_g_force', 1.0):.2f} G</strong></td></tr>
            <tr><th>Speed</th><td>{data.get('speed_kmh', 0.0):.1f} km/h</td><th>GPS Coordinates</th><td>{lat:.4f}, {lon:.4f}</td></tr>
            <tr><th>Google Maps</th><td colspan="3"><a href="{maps_url}" target="_blank">{maps_url}</a></td></tr>
            <tr><th>Video Recording Clip</th><td colspan="3"><code>{data.get('video_clip_path', 'reports/clips/cam_1.mp4')}</code></td></tr>
        </table>
    </div>
</body>
</html>
"""
