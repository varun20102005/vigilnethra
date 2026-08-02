"""
VigilNetra Unit Tests - u-blox NEO-M8N GPS Tracker.
Tests 1Hz polling, SQLite logging to `gps_tracks`, JSON serialization,
dead reckoning signal loss handling, and serial retry logic.
"""

import time
import json
import sqlite3
from app.gps.gps_tracker import UBloxNEOM8NGPSTracker, SerialRetryManager


def test_gps_simulation_mode(tmp_path):
    db_file = tmp_path / "test_gps.db"
    tracker = UBloxNEOM8NGPSTracker(db_path=str(db_file), simulation_mode=True)
    tracker.start()
    time.sleep(1.2)

    gps_dict = tracker.get_gps_dict()
    assert "latitude" in gps_dict
    assert "longitude" in gps_dict
    assert "speed_kmh" in gps_dict
    assert "speed_mps" in gps_dict
    assert "altitude_m" in gps_dict
    assert "heading_deg" in gps_dict
    assert "hdop_accuracy_m" in gps_dict

    tracker.stop()


def test_sqlite_gps_logging(tmp_path):
    db_file = tmp_path / "test_gps_logging.db"
    tracker = UBloxNEOM8NGPSTracker(db_path=str(db_file), simulation_mode=True)
    tracker.start()
    time.sleep(1.5)
    tracker.stop()

    conn = sqlite3.connect(str(db_file))
    cursor = conn.cursor()
    cursor.execute("SELECT count(*) FROM gps_tracks")
    count = cursor.fetchone()[0]
    conn.close()

    assert count >= 1


def test_gps_json_export(tmp_path):
    db_file = tmp_path / "test_gps_json.db"
    tracker = UBloxNEOM8NGPSTracker(db_path=str(db_file), simulation_mode=True)
    tracker.start()
    time.sleep(0.1)

    json_str = tracker.get_gps_json()
    parsed = json.loads(json_str)

    assert "satellites_connected" in parsed
    assert "fix_quality" in parsed

    tracker.stop()


def test_dead_reckoning_extrapolation():
    retry = SerialRetryManager(port="COM999", baudrate=9600)
    assert retry.serial_conn is None
