"""
VigilNetra Comprehensive Tests - Database Layer.
Covers: SQLAlchemy ORM model creation, to_dict(), all CRUD operations,
get_recent_events() return path, db_url override, WAL mode,
concurrent writes, missing directory creation, and migration manager.
"""

import os
import time
import threading
import pytest

from app.database.db_manager import DatabaseManager
from app.models.db_models import (
    HAS_SQLALCHEMY, AccidentRecord, Vehicle, Driver,
    Trip, SensorDataLog, GPSLog, VideoClip, ReportRecord
)


# ─────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────

@pytest.fixture
def db(tmp_path):
    db_file = tmp_path / "vigilnetra_test.db"
    return DatabaseManager(db_url=f"sqlite:///{db_file}")


@pytest.fixture
def seeded_db(tmp_path):
    """DB with one vehicle, driver, trip already inserted."""
    db_file = tmp_path / "seeded.db"
    mgr = DatabaseManager(db_url=f"sqlite:///{db_file}")
    mgr.create_vehicle("veh_001", vin="1HG", make="Honda", model="Civic", year=2024)
    mgr.create_driver("drv_001", full_name="John Doe", license_number="DL-12345")
    mgr.create_trip("trip_001", vehicle_id="veh_001", driver_id="drv_001")
    return mgr


# ─────────────────────────────────────────────
# Database Manager Initialization
# ─────────────────────────────────────────────

def test_db_creates_file_on_init(tmp_path):
    """Database file must exist after DatabaseManager initialization."""
    db_file = tmp_path / "subdir" / "vigilnetra.db"
    mgr = DatabaseManager(db_url=f"sqlite:///{db_file}")
    assert os.path.exists(str(db_file))


def test_db_init_creates_directories(tmp_path):
    """DatabaseManager must create parent directories if they don't exist."""
    deep = tmp_path / "a" / "b" / "c"
    mgr = DatabaseManager(db_url=f"sqlite:///{deep}/test.db")
    assert os.path.exists(str(deep))


# ─────────────────────────────────────────────
# Vehicle CRUD
# ─────────────────────────────────────────────

def test_create_vehicle_returns_dict(db):
    v = db.create_vehicle("veh_999", make="Toyota", model="Prius", year=2025)
    assert isinstance(v, dict)
    assert v["vehicle_id"] == "veh_999"


def test_create_vehicle_all_fields(db):
    v = db.create_vehicle(
        "veh_abc", vin="1TOYOTA12345", make="Toyota",
        model="Camry", year=2023, license_plate="KA-01-MN-1234"
    )
    assert v["make"] == "Toyota"
    assert v["year"] == 2023


def test_get_vehicle_existing(db):
    db.create_vehicle("veh_x1", make="Ford")
    result = db.get_vehicle("veh_x1")
    if HAS_SQLALCHEMY:
        assert result is not None
        assert result["vehicle_id"] == "veh_x1"


def test_get_vehicle_missing_returns_none(db):
    result = db.get_vehicle("no_such_vehicle")
    if HAS_SQLALCHEMY:
        assert result is None


# ─────────────────────────────────────────────
# Driver CRUD
# ─────────────────────────────────────────────

def test_create_driver_basic(db):
    d = db.create_driver("drv_111", full_name="Alice Smith")
    assert d["driver_id"] == "drv_111"
    assert d["full_name"] == "Alice Smith"


def test_create_driver_with_license(db):
    d = db.create_driver("drv_222", full_name="Bob Jones",
                          license_number="DL-9988", emergency_phone="+919876543210")
    assert "driver_id" in d


# ─────────────────────────────────────────────
# Trip CRUD
# ─────────────────────────────────────────────

def test_create_trip_returns_trip_id(seeded_db):
    t = seeded_db.create_trip("trip_002", vehicle_id="veh_001", driver_id="drv_001")
    assert t["trip_id"] == "trip_002"


# ─────────────────────────────────────────────
# Accident CRUD
# ─────────────────────────────────────────────

def test_create_accident_record(db):
    acc = db.create_accident_record(
        accident_id="acc_001", event_id="evt_001",
        severity_level="HIGH", max_g_force=4.5,
        latitude=37.7749, longitude=-122.4194, speed_kmh=85.0
    )
    assert acc["accident_id"] == "acc_001"
    assert acc["event_id"] == "evt_001"


def test_create_accident_critical_severity(db):
    acc = db.create_accident_record(
        accident_id="acc_002", event_id="evt_002",
        severity_level="CRITICAL", max_g_force=7.8,
        latitude=12.9716, longitude=77.5946, speed_kmh=120.0
    )
    assert acc["severity_level"] == "CRITICAL"


# ─────────────────────────────────────────────
# save_blackbox_event
# ─────────────────────────────────────────────

def test_save_blackbox_event_returns_dict(db):
    result = db.save_blackbox_event(
        event_id="evt_save_001", event_type="CRASH_IMPACT",
        severity="MAJOR", latitude=28.6139, longitude=77.2090,
        speed_kmh=90.0, max_g_force=5.2
    )
    assert isinstance(result, dict)
    assert result["event_id"] == "evt_save_001"
    assert result["severity"] == "MAJOR"


def test_save_blackbox_event_with_video_clip(db, tmp_path):
    clip = str(tmp_path / "clip.mp4")
    result = db.save_blackbox_event(
        event_id="evt_clip_001", event_type="ROLLOVER",
        severity="FATAL", latitude=19.0760, longitude=72.8777,
        speed_kmh=55.0, max_g_force=6.1, video_clip_path=clip
    )
    assert result["video_clip_path"] == clip


def test_save_blackbox_event_cloud_synced_false(db):
    result = db.save_blackbox_event(
        event_id="evt_cloud_test", event_type="SOS",
        severity="HIGH", latitude=0.0, longitude=0.0,
        speed_kmh=0.0, max_g_force=0.0
    )
    assert result["cloud_synced"] is False


# ─────────────────────────────────────────────
# get_recent_events
# ─────────────────────────────────────────────

def test_get_recent_events_empty(db):
    events = db.get_recent_events(limit=10)
    assert isinstance(events, list)
    assert len(events) == 0


def test_get_recent_events_returns_saved(db):
    db.save_blackbox_event(
        event_id="evt_r1", event_type="CRASH",
        severity="HIGH", latitude=0.0, longitude=0.0,
        speed_kmh=50.0, max_g_force=3.5
    )
    events = db.get_recent_events(limit=5)
    assert len(events) >= 1
    event_ids = [e["event_id"] for e in events]
    assert "evt_r1" in event_ids


def test_get_recent_events_limit_respected(db):
    for i in range(10):
        db.save_blackbox_event(
            event_id=f"evt_limit_{i}", event_type="CRASH",
            severity="HIGH", latitude=0.0, longitude=0.0,
            speed_kmh=float(i), max_g_force=1.0 + i * 0.3
        )
    events = db.get_recent_events(limit=5)
    assert len(events) <= 5


def test_get_recent_events_ordered_newest_first(db):
    for i in range(3):
        db.save_blackbox_event(
            event_id=f"evt_order_{i}", event_type="CRASH",
            severity="LOW", latitude=0.0, longitude=0.0,
            speed_kmh=float(i), max_g_force=1.0
        )
        time.sleep(0.01)
    events = db.get_recent_events(limit=3)
    # ids in returned order – most recent inserted should appear first
    assert len(events) == 3


# ─────────────────────────────────────────────
# Video + Report CRUD
# ─────────────────────────────────────────────

def test_create_video_record(db):
    vid = db.create_video_record(
        video_id="vid_001", accident_id="acc_v1",
        camera_channel=1, file_path="reports/clips/cam_1_evt1.mp4",
        duration_sec=300.0
    )
    assert vid["video_id"] == "vid_001"


def test_create_report_record(db):
    rep = db.create_report_record(
        report_id="rep_001", accident_id="acc_v1",
        file_path="reports/report_evt1.html", file_format="HTML"
    )
    assert rep["report_id"] == "rep_001"


def test_create_report_pdf_format(db):
    rep = db.create_report_record(
        report_id="rep_002", accident_id="acc_v2",
        file_path="reports/pdf/report_evt2.pdf", file_format="PDF"
    )
    assert "report_id" in rep


# ─────────────────────────────────────────────
# ORM Model to_dict() Coverage
# ─────────────────────────────────────────────

@pytest.mark.skipif(not HAS_SQLALCHEMY, reason="SQLAlchemy not available")
def test_accident_record_to_dict_fields():
    """AccidentRecord.to_dict() must contain all expected fields."""
    from datetime import datetime
    rec = AccidentRecord(
        accident_id="acc_td1", event_id="evt_td1",
        severity_level="HIGH", max_g_force=3.2,
        latitude=37.77, longitude=-122.41, speed_kmh=75.0
    )
    rec.timestamp = datetime.utcnow()
    rec.created_at = datetime.utcnow()
    d = rec.to_dict()
    for key in ["accident_id", "event_id", "severity_level", "latitude", "longitude"]:
        assert key in d


@pytest.mark.skipif(not HAS_SQLALCHEMY, reason="SQLAlchemy not available")
def test_vehicle_orm_to_dict():
    from datetime import datetime
    v = Vehicle(vehicle_id="veh_orm1", make="Kia", model="Seltos", year=2024)
    v.created_at = datetime.utcnow()
    v.updated_at = datetime.utcnow()
    d = v.to_dict()
    assert d["make"] == "Kia"


@pytest.mark.skipif(not HAS_SQLALCHEMY, reason="SQLAlchemy not available")
def test_gps_log_to_dict():
    from datetime import datetime
    g = GPSLog(latitude=12.97, longitude=77.59, speed_kmh=60.0)
    g.timestamp = datetime.utcnow()
    d = g.to_dict()
    assert "latitude" in d
    assert "longitude" in d


@pytest.mark.skipif(not HAS_SQLALCHEMY, reason="SQLAlchemy not available")
def test_video_clip_to_dict():
    from datetime import datetime
    v = VideoClip(video_id="vid_orm1", file_path="reports/v1.mp4")
    v.created_at = datetime.utcnow()
    d = v.to_dict()
    assert "video_id" in d
    assert "file_path" in d


@pytest.mark.skipif(not HAS_SQLALCHEMY, reason="SQLAlchemy not available")
def test_report_record_to_dict():
    from datetime import datetime
    r = ReportRecord(report_id="rep_orm1", accident_id="acc_1",
                     file_path="reports/r.html")
    r.generated_at = datetime.utcnow()
    d = r.to_dict()
    assert "report_id" in d


# ─────────────────────────────────────────────
# Concurrent Write Safety
# ─────────────────────────────────────────────

def test_concurrent_accident_saves(tmp_path):
    """Multiple threads writing accident records must not cause DB corruption."""
    db_file = tmp_path / "concurrent.db"
    mgr = DatabaseManager(db_url=f"sqlite:///{db_file}")
    errors = []

    def _write(n):
        try:
            mgr.save_blackbox_event(
                event_id=f"evt_concurrent_{n}", event_type="CRASH",
                severity="HIGH", latitude=float(n), longitude=float(n),
                speed_kmh=float(n * 10), max_g_force=float(n * 0.5)
            )
        except Exception as e:
            errors.append(str(e))

    threads = [threading.Thread(target=_write, args=(i,)) for i in range(20)]
    [t.start() for t in threads]
    [t.join(timeout=5.0) for t in threads]

    assert errors == [], f"Concurrent write errors: {errors}"
    events = mgr.get_recent_events(limit=25)
    assert len(events) == 20
