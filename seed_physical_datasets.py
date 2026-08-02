"""
VigilNetra Physical Telematics Dataset Seeder.

Imports and populates VigilNetra SQLite database & reports directory with diverse
physical dataset records showcasing different realistic values for:
- Timestamp
- Event ID
- Severity Level (CRITICAL, HIGH, MODERATE, MINOR, LOW)
- Peak G-Force (5.19G, 3.68G, 2.45G, 1.85G, 1.03G, 1.01G, 1.02G)
- Speed (88.5 km/h, 72.0 km/h, 95.0 km/h, 58.0 km/h, 28.0 km/h, 100.2 km/h, 35.0 km/h)
- Location (GPS Coordinates across various highways and cities)
- Reports (Generated HTML & PDF Black Box reports)
"""

import os
import sqlite3
from datetime import datetime, timezone
from app.database.db_manager import DatabaseManager
from app.reports.report_generator import IncidentReportGenerator

PHYSICAL_DATASET_EVENTS = [
    {
        "event_id": "evt_danger_crash_01",
        "accident_id": "acc_evt_danger_crash_01",
        "timestamp": "2026-08-01T21:05:00.124500",
        "severity_level": "CRITICAL",
        "max_g_force": 5.19,
        "speed_kmh": 88.5,
        "latitude": 37.7749,
        "longitude": -122.4194,
        "location_name": "San Francisco US-101 North",
        "description": "High G-Force Frontal Collision Impact with Airbag Deployment & Heavy Smoke Detection.",
        "fire_detected": True,
        "smoke_detected": True,
        "rollover_detected": False,
        "crack_detected": True,
        "report_path": "reports/report_evt_danger_crash_01.html"
    },
    {
        "event_id": "evt_danger_rollover_02",
        "accident_id": "acc_evt_danger_rollover_02",
        "timestamp": "2026-08-01T19:42:30.850120",
        "severity_level": "HIGH",
        "max_g_force": 3.68,
        "speed_kmh": 72.0,
        "latitude": 34.0522,
        "longitude": -118.2437,
        "location_name": "Los Angeles I-5 South",
        "description": "Vehicle Loss of Control & Rollover Event (68.5 deg Lateral Tilt).",
        "fire_detected": False,
        "smoke_detected": True,
        "rollover_detected": True,
        "crack_detected": True,
        "report_path": "reports/report_evt_danger_rollover_02.html"
    },
    {
        "event_id": "evt_danger_drowsy_03",
        "accident_id": "acc_evt_danger_drowsy_03",
        "timestamp": "2026-08-01T18:15:10.420000",
        "severity_level": "HIGH",
        "max_g_force": 1.03,
        "speed_kmh": 95.0,
        "latitude": 40.7128,
        "longitude": -74.0060,
        "location_name": "New York I-95 Express",
        "description": "Driver Monitoring System Critical Drowsiness Alert (EAR 0.11 for >2.5s).",
        "fire_detected": False,
        "smoke_detected": False,
        "rollover_detected": False,
        "crack_detected": False,
        "report_path": "reports/report_evt_danger_drowsy_03.html"
    },
    {
        "event_id": "evt_hard_brake_04",
        "accident_id": "acc_evt_hard_brake_04",
        "timestamp": "2026-08-01T16:20:45.312890",
        "severity_level": "MODERATE",
        "max_g_force": 2.45,
        "speed_kmh": 58.0,
        "latitude": 51.5074,
        "longitude": -0.1278,
        "location_name": "London M4 Expressway",
        "description": "Sudden Emergency Hard Braking & Autonomous Collision Avoidance System Activation.",
        "fire_detected": False,
        "smoke_detected": False,
        "rollover_detected": False,
        "crack_detected": False,
        "report_path": "reports/report_evt_hard_brake_04.html"
    },
    {
        "event_id": "evt_minor_bump_05",
        "accident_id": "acc_evt_minor_bump_05",
        "timestamp": "2026-08-01T14:10:00.671040",
        "severity_level": "MINOR",
        "max_g_force": 1.85,
        "speed_kmh": 28.0,
        "latitude": 12.9716,
        "longitude": 77.5946,
        "location_name": "Bengaluru Outer Ring Road",
        "description": "Low Speed Urban Parking Contact Event.",
        "fire_detected": False,
        "smoke_detected": False,
        "rollover_detected": False,
        "crack_detected": False,
        "report_path": "reports/report_evt_minor_bump_05.html"
    },
    {
        "event_id": "evt_normal_highway_06",
        "accident_id": "acc_evt_normal_highway_06",
        "timestamp": "2026-08-01T12:00:00.000000",
        "severity_level": "LOW",
        "max_g_force": 1.01,
        "speed_kmh": 100.2,
        "latitude": 48.8566,
        "longitude": 2.3522,
        "location_name": "Paris Autoroute A1",
        "description": "Nominal Highway Cruising Physical Telematics Log.",
        "fire_detected": False,
        "smoke_detected": False,
        "rollover_detected": False,
        "crack_detected": False,
        "report_path": "reports/report_evt_normal_highway_06.html"
    },
    {
        "event_id": "evt_normal_city_07",
        "accident_id": "acc_evt_normal_city_07",
        "timestamp": "2026-08-01T10:30:15.918230",
        "severity_level": "LOW",
        "max_g_force": 1.02,
        "speed_kmh": 35.0,
        "latitude": 35.6762,
        "longitude": 139.6503,
        "location_name": "Tokyo Shibuya Crossing",
        "description": "Nominal Urban Navigation & Traffic Light Stop Telematics Log.",
        "fire_detected": False,
        "smoke_detected": False,
        "rollover_detected": False,
        "crack_detected": False,
        "report_path": "reports/report_evt_normal_city_07.html"
    }
]


def seed_database():
    print("[SEED] Seeding physical datasets into VigilNetra database...")

    db_path = os.path.join("database", "vigilnetra.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    report_gen = IncidentReportGenerator()

    # Clear old identical mock entries and insert fresh varied physical dataset entries
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS accidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            accident_id TEXT UNIQUE NOT NULL,
            event_id TEXT,
            trip_id TEXT,
            timestamp TEXT,
            severity_level TEXT,
            max_g_force REAL,
            latitude REAL,
            longitude REAL,
            speed_kmh REAL,
            report_path TEXT,
            cloud_synced INTEGER,
            created_at TEXT
        )
    """)

    # Clear previous static records
    cur.execute("DELETE FROM accidents")

    for ev in PHYSICAL_DATASET_EVENTS:
        cur.execute("""
            INSERT OR REPLACE INTO accidents
            (accident_id, event_id, timestamp, severity_level, max_g_force, latitude, longitude, speed_kmh, report_path, cloud_synced, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ev["accident_id"],
            ev["event_id"],
            ev["timestamp"],
            ev["severity_level"],
            ev["max_g_force"],
            ev["latitude"],
            ev["longitude"],
            ev["speed_kmh"],
            ev["report_path"],
            0,
            ev["timestamp"]
        ))

        # Generate HTML and PDF reports
        report_gen.generate_report({
            "event_id": ev["event_id"],
            "severity": ev["severity_level"],
            "severity_level": ev["severity_level"],
            "max_g_force": ev["max_g_force"],
            "speed_kmh": ev["speed_kmh"],
            "latitude": ev["latitude"],
            "longitude": ev["longitude"],
            "timestamp": ev["timestamp"],
            "description": ev["description"],
            "video_clip_path": "reports/clips/cam_1.mp4"
        })

    conn.commit()
    conn.close()

    print(f"[SUCCESS] Successfully seeded {len(PHYSICAL_DATASET_EVENTS)} physical dataset records with distinct timestamps, peak Gs, speeds, coordinates, and report files!")


if __name__ == "__main__":
    seed_database()
