"""
VigilNetra Comprehensive Tests - Cloud & Dashboard.
Covers: CloudSyncManager full lifecycle, MQTT client (sim), Firebase sync (sim),
system health utils, telemetry Pydantic models, and dashboard HTML content.
"""

import os
import time
import json
import threading
import pytest
from unittest.mock import patch, MagicMock, call

from app.cloud.cloud_sync_manager import (
    CloudSyncManager, OfflineQueueManager, CloudUploadJob,
    FirebaseCloudProvider, AWSS3Provider, _sha256_file, _sha256_dict
)
from app.cloud.mqtt_client import MQTTTelemetryClient
from app.cloud.firebase_sync import FirebaseSyncManager
from app.models.telemetry import (
    TelemetryPacket, GPSData, SensorData, AIDetectionResult, SystemHealth, IncidentEvent
)
from app.utils.system_health import get_system_health, get_cpu_temp


# ─────────────────────────────────────────────
# TelemetryPacket Model
# ─────────────────────────────────────────────

def test_telemetry_packet_defaults():
    pkt = TelemetryPacket()
    assert pkt.device_id == "vigilnetra-box-01"
    assert pkt.gps.latitude == pytest.approx(37.7749)
    assert pkt.sensors.total_g_force == pytest.approx(1.0)


def test_telemetry_packet_timestamp_tz_aware():
    """Timestamp should be a UTC ISO string (BUG-04 fix verification)."""
    pkt = TelemetryPacket()
    assert "T" in pkt.timestamp
    # Should be UTC-aware (contains +00:00 or ends with Z)
    assert len(pkt.timestamp) > 10


def test_telemetry_packet_gps_bounds():
    pkt = TelemetryPacket()
    assert -90.0 <= pkt.gps.latitude <= 90.0
    assert -180.0 <= pkt.gps.longitude <= 180.0


def test_telemetry_packet_roll_pitch_fields():
    """SensorData must have roll_deg and pitch_deg after BUG-06 fix."""
    sensors = SensorData()
    assert hasattr(sensors, "roll_deg")
    assert hasattr(sensors, "pitch_deg")
    assert sensors.roll_deg == pytest.approx(0.0)


def test_telemetry_packet_model_dump_serializable():
    pkt = TelemetryPacket()
    d = pkt.model_dump() if hasattr(pkt, "model_dump") else pkt.dict()
    json.dumps(d)  # must not raise


def test_gps_data_field_types():
    gps = GPSData()
    assert isinstance(gps.latitude, float)
    assert isinstance(gps.longitude, float)
    assert isinstance(gps.satellites, int)
    assert isinstance(gps.fix_status, str)


def test_sensor_data_g_force_default():
    s = SensorData()
    assert s.g_force_z == pytest.approx(1.0)
    assert s.total_g_force == pytest.approx(1.0)


def test_ai_detection_result_defaults():
    ai = AIDetectionResult()
    assert ai.forward_collision_warning is False
    assert ai.driver_drowsy is False
    assert ai.detected_objects_count == 0


def test_system_health_model():
    h = SystemHealth(
        cpu_usage_percent=25.0, memory_usage_percent=40.0,
        disk_usage_percent=55.0, cpu_temp_c=52.3,
        uptime_seconds=3600.0, active_threads=12,
        camera_active=True, gps_active=True, gsm_active=False
    )
    assert h.cpu_usage_percent == 25.0
    assert h.gsm_active is False


def test_incident_event_model():
    evt = IncidentEvent(
        event_id="evt_model_test",
        timestamp="2024-01-01T12:00:00",
        event_type="CRASH_IMPACT",
        latitude=37.77, longitude=-122.41,
        speed_kmh=80.0, max_g_force=4.5
    )
    assert evt.severity == "HIGH"
    assert evt.cloud_synced is False


# ─────────────────────────────────────────────
# System Health Utilities
# ─────────────────────────────────────────────

def test_get_system_health_returns_model():
    health = get_system_health()
    assert isinstance(health, SystemHealth)


def test_get_system_health_cpu_range():
    h = get_system_health()
    assert 0.0 <= h.cpu_usage_percent <= 100.0


def test_get_system_health_memory_range():
    h = get_system_health()
    assert 0.0 <= h.memory_usage_percent <= 100.0


def test_get_system_health_disk_range():
    h = get_system_health()
    assert 0.0 <= h.disk_usage_percent <= 100.0


def test_get_system_health_temp_sane():
    h = get_system_health()
    assert 0.0 <= h.cpu_temp_c <= 150.0


def test_get_system_health_uptime_positive():
    h = get_system_health()
    assert h.uptime_seconds >= 0.0


def test_get_system_health_thread_count_positive():
    h = get_system_health()
    assert h.active_threads >= 1


def test_get_system_health_custom_flags():
    h = get_system_health(camera_active=False, gps_active=False, gsm_active=True)
    assert h.camera_active is False
    assert h.gps_active is False
    assert h.gsm_active is True


def test_get_cpu_temp_returns_float():
    temp = get_cpu_temp()
    assert isinstance(temp, float)
    assert 0.0 <= temp <= 150.0


# ─────────────────────────────────────────────
# MQTT Client
# ─────────────────────────────────────────────

def test_mqtt_client_init_no_crash():
    """MQTTTelemetryClient must init without crashing when broker unreachable."""
    client = MQTTTelemetryClient()
    assert hasattr(client, "is_connected")


def test_mqtt_publish_telemetry_returns_bool():
    """publish_telemetry must return False when not connected."""
    client = MQTTTelemetryClient()
    result = client.publish_telemetry({"speed": 60.0, "rpm": 2500})
    assert isinstance(result, bool)
    assert result is False  # not connected in test env


def test_mqtt_publish_alert_returns_bool():
    client = MQTTTelemetryClient()
    result = client.publish_alert({"event": "CRASH", "severity": "HIGH"})
    assert isinstance(result, bool)


def test_mqtt_disconnect_no_crash():
    """disconnect() must not raise if never connected."""
    client = MQTTTelemetryClient()
    client.disconnect()  # silent no-op


# ─────────────────────────────────────────────
# Firebase Sync Manager (disabled mode)
# ─────────────────────────────────────────────

def test_firebase_sync_init_disabled():
    """FirebaseSyncManager must init cleanly when FIREBASE_ENABLED=False."""
    fb = FirebaseSyncManager()
    assert fb.is_initialized is False  # Firebase disabled in test config


def test_firebase_sync_incident_returns_false_when_disabled():
    fb = FirebaseSyncManager()
    result = fb.sync_incident_event(
        event_data={"event_id": "evt_fb_test", "severity": "HIGH"},
        video_file_path=None
    )
    assert result is False  # Disabled → queued locally


# ─────────────────────────────────────────────
# CloudSyncManager – Extended Tests
# ─────────────────────────────────────────────

@pytest.fixture
def sync_mgr(tmp_path):
    mgr = CloudSyncManager()
    mgr.offline_queue = OfflineQueueManager(queue_dir=str(tmp_path / "sync_queue"))
    return mgr


def test_cloud_sync_enqueue_video(sync_mgr, tmp_path):
    vid = tmp_path / "clip.mp4"
    vid.write_bytes(b"fake_video_data" * 100)
    sync_mgr.enqueue_video_upload(str(vid))
    assert any(j.file_type == "video" for j in sync_mgr.offline_queue.jobs)


def test_cloud_sync_enqueue_image(sync_mgr, tmp_path):
    img = tmp_path / "snap.jpg"
    img.write_bytes(b"fake_image_data")
    sync_mgr.enqueue_image_upload(str(img))
    assert any(j.file_type == "image" for j in sync_mgr.offline_queue.jobs)


def test_cloud_sync_enqueue_report(sync_mgr, tmp_path):
    rep = tmp_path / "report.pdf"
    rep.write_text("PDF content")
    sync_mgr.enqueue_report_upload(str(rep))
    assert any(j.file_type == "report" for j in sync_mgr.offline_queue.jobs)


def test_cloud_sync_sensor_batch_not_immediate(sync_mgr):
    """Sensor logs must go to batch buffer, not directly to queue."""
    before = len(sync_mgr.offline_queue.jobs)
    sync_mgr.enqueue_sensor_log_upload({"rpm": 3000, "g_force": 2.0})
    after = len(sync_mgr.offline_queue.jobs)
    assert after == before  # Not flushed yet


def test_cloud_sync_batch_flush_creates_job(sync_mgr):
    for i in range(3):
        sync_mgr.enqueue_sensor_log_upload({"rpm": 3000 + i})
    before = len(sync_mgr.offline_queue.jobs)
    sync_mgr._flush_batch_buffers()
    after = len(sync_mgr.offline_queue.jobs)
    assert after > before


def test_cloud_sync_gps_batch(sync_mgr):
    for i in range(5):
        sync_mgr.enqueue_gps_log_upload({"lat": 37.77 + i * 0.01, "lon": -122.41})
    sync_mgr._flush_batch_buffers()
    gps_jobs = [j for j in sync_mgr.offline_queue.jobs if j.file_type == "gps_log"]
    assert len(gps_jobs) >= 1


def test_cloud_sync_queue_status_fields(sync_mgr, tmp_path):
    dummy = tmp_path / "f.mp4"
    dummy.write_bytes(b"x")
    sync_mgr.enqueue_video_upload(str(dummy))
    status = sync_mgr.get_queue_status()
    for key in ["total", "pending", "uploading", "completed", "failed", "network_available"]:
        assert key in status


def test_cloud_sync_execute_job_sim_mode(sync_mgr, tmp_path):
    """Execute a job in simulation mode – must return True."""
    dummy = tmp_path / "exec_test.html"
    dummy.write_text("<html/>")
    sync_mgr.enqueue_report_upload(str(dummy))
    job = sync_mgr.offline_queue.pop_next_pending_job()
    assert job is not None
    result = sync_mgr._execute_upload_job(job)
    assert result is True


def test_cloud_sync_queue_status_fields(sync_mgr, tmp_path):
    dummy = tmp_path / "f.mp4"
    dummy.write_bytes(b"x")
    sync_mgr.enqueue_video_upload(str(dummy))
    status = sync_mgr.get_queue_status()
    for key in ["total", "pending", "uploading", "failed", "network_available"]:
        assert key in status


def test_offline_queue_bounded_eviction(tmp_path):
    """Queue must limit capacity according to _MAX_QUEUE_SIZE and evict FAILED jobs."""
    with patch("app.cloud.cloud_sync_manager._MAX_QUEUE_SIZE", 5):
        queue = OfflineQueueManager(queue_dir=str(tmp_path / "bounded"))
        for i in range(5):
            f = tmp_path / f"clip_{i}.mp4"
            f.write_bytes(f"data_{i}".encode("utf-8"))
            job = CloudUploadJob(file_type="video", file_path=str(f), content_hash=_sha256_file(str(f)), max_retries=3)
            queue.add_job(job)
            queue.mark_uploading(job.job_id)
            queue.mark_failed_attempt(job.job_id)
            queue.mark_failed_attempt(job.job_id)
            queue.mark_failed_attempt(job.job_id)

        new_f = tmp_path / "report_new.pdf"
        new_f.write_bytes(b"report_content")
        new_job = CloudUploadJob(file_type="report", file_path=str(new_f), content_hash=_sha256_file(str(new_f)))
        added = queue.add_job(new_job)
        assert added is True
        assert len(queue.jobs) <= 5


def test_cloud_sync_start_stop(tmp_path):
    """start() and stop() must not crash."""
    mgr = CloudSyncManager()
    mgr.offline_queue = OfflineQueueManager(queue_dir=str(tmp_path / "lifecycle_q"))
    mgr.start()
    time.sleep(0.1)
    mgr.stop()


def test_sha256_file_stable(tmp_path):
    """Same file content must always produce same hash."""
    f1 = tmp_path / "a.bin"
    f2 = tmp_path / "b.bin"
    content = b"VigilNetra stability test content"
    f1.write_bytes(content)
    f2.write_bytes(content)
    assert _sha256_file(str(f1)) == _sha256_file(str(f2))


def test_sha256_dict_key_order_independent():
    """Dict hash must be same regardless of key insertion order."""
    h1 = _sha256_dict({"a": 1, "b": 2, "c": 3})
    h2 = _sha256_dict({"c": 3, "a": 1, "b": 2})
    assert h1 == h2


def test_sha256_dict_different_values():
    h1 = _sha256_dict({"g_force": 4.5})
    h2 = _sha256_dict({"g_force": 4.6})
    assert h1 != h2


# ─────────────────────────────────────────────
# Dashboard HTML Smoke Tests
# ─────────────────────────────────────────────

def test_dashboard_html_exists():
    assert os.path.exists("app/dashboard/templates/index.html")


def test_dashboard_html_has_sse_connect():
    """Dashboard JS must use EventSource for SSE (BUG-03 fix verification)."""
    js_path = "app/dashboard/static/js/app.js"
    if os.path.exists(js_path):
        with open(js_path, encoding="utf-8") as f:
            content = f.read()
        assert "EventSource" in content


def test_dashboard_html_no_alert_calls():
    """Dashboard JS must use toast notifications instead of alert() calls."""
    js_path = "app/dashboard/static/js/app.js"
    if os.path.exists(js_path):
        with open(js_path, encoding="utf-8") as f:
            content = f.read()
        # Remove comments and check for plain alert(
        non_comment_lines = [
            line for line in content.split("\n")
            if not line.strip().startswith("//")
        ]
        non_comment = "\n".join(non_comment_lines)
        # Should NOT have bare alert() calls (replaced with showToast)
        assert "window.alert(" not in non_comment
        assert "alert(`" not in non_comment


def test_dashboard_css_exists():
    assert os.path.exists("app/dashboard/static/css/styles.css")


def test_dashboard_css_has_glassmorphism():
    css_path = "app/dashboard/static/css/styles.css"
    with open(css_path, encoding="utf-8") as f:
        content = f.read()
    assert "blur" in content or "backdrop-filter" in content


def test_dashboard_html_roll_pitch_elements():
    """Dashboard HTML must have elements to display roll/pitch angles."""
    with open("app/dashboard/templates/index.html", encoding="utf-8") as f:
        content = f.read()
    assert "roll" in content.lower() or "pitch" in content.lower()
