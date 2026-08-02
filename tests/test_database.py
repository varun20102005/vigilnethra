"""
VigilNetra Unit Tests - SQLite Database Manager.
"""

from app.database.db_manager import DatabaseManager


def test_database_save_and_retrieve(tmp_path):
    db_file = tmp_path / "test_vigilnetra.db"
    db = DatabaseManager(f"sqlite:///{db_file}")

    event = db.save_blackbox_event(
        event_id="evt_test_123",
        event_type="CRASH_IMPACT",
        severity="HIGH",
        latitude=37.7749,
        longitude=-122.4194,
        speed_kmh=80.5,
        max_g_force=4.2
    )

    # save_blackbox_event returns a summary dict (not an ORM object)
    assert isinstance(event, dict), "save_blackbox_event must return a dict"
    assert event["event_id"] == "evt_test_123"
    assert event["severity"] == "HIGH"
    assert event["max_g_force"] == 4.2

    # Verify the record was persisted and is retrievable
    recent = db.get_recent_events(limit=5)
    assert len(recent) == 1
    assert recent[0]["event_id"] == "evt_test_123"
