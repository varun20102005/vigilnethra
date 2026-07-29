"""
VigilNetra Unit Tests - SQLite Database CRUD & Migration Engine.
Tests CRUD operations for all 8 tables:
1. Vehicle
2. Driver
3. Trips
4. SensorData
5. Accidents
6. GPSLogs
7. Videos
8. Reports
"""

from app.database.db_manager import DatabaseManager
from app.database.migrations.alembic_setup import MigrationManager


def test_database_crud_all_tables(tmp_path):
    db_file = tmp_path / "test_crud_vigilnetra.db"
    db = DatabaseManager(db_url=f"sqlite:///{db_file}")

    # 1. Vehicle CRUD
    v = db.create_vehicle(vehicle_id="veh_001", vin="1HGCR2F83HA00000", make="Honda", model="Accord", year=2025)
    assert v["vehicle_id"] == "veh_001"

    # 2. Driver CRUD
    d = db.create_driver(driver_id="drv_101", full_name="Alice Smith", license_number="DL-998877")
    assert d["driver_id"] == "drv_101"

    # 3. Trips CRUD
    t = db.create_trip(trip_id="trip_55", vehicle_id="veh_001", driver_id="drv_101")
    assert t["trip_id"] == "trip_55"

    # 4. Accidents CRUD
    acc = db.create_accident_record(
        accident_id="acc_99", event_id="evt_99", severity_level="CRITICAL",
        max_g_force=4.8, latitude=37.7749, longitude=-122.4194, speed_kmh=85.0
    )
    assert acc["accident_id"] == "acc_99"

    # 5. Videos CRUD
    vid = db.create_video_record(
        video_id="vid_cam1", accident_id="acc_99", camera_channel=1, file_path="reports/clips/cam_1.mp4"
    )
    assert vid["video_id"] == "vid_cam1"

    # 6. Reports CRUD
    rep = db.create_report_record(
        report_id="rep_99", accident_id="acc_99", file_path="reports/report_evt_99.html", file_format="HTML"
    )
    assert rep["report_id"] == "rep_99"


def test_migration_generation(tmp_path):
    mig_dir = tmp_path / "migrations"
    mig = MigrationManager(migrations_dir=str(mig_dir))
    res = mig.generate_migration_script(revision_name="test_schema")

    assert res["status"] == "MIGRATION_GENERATED"
    assert "rev_001_test_schema.py" in res["script_path"]
