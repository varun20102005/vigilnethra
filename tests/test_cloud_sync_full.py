"""
Full-coverage tests for app/cloud/cloud_sync_manager.py
Targets: 75% -> 92%+ coverage
Covers: FirebaseCloudProvider, AWSS3Provider, OfflineQueueManager,
        _TelemetryBatchBuffer, CloudSyncManager public & private API.
"""

import os
import sys
import time
import pytest
from unittest.mock import MagicMock, patch

sys.modules.setdefault('firebase_admin', MagicMock())
sys.modules.setdefault('boto3', MagicMock())

from app.cloud.cloud_sync_manager import (
    CloudSyncManager,
    CloudUploadJob,
    OfflineQueueManager,
    FirebaseCloudProvider,
    AWSS3Provider,
    _TelemetryBatchBuffer,
    _sha256_file,
    _sha256_dict,
    _is_network_available,
)

def test_utilities(tmp_path):
    # Test sha256_file on existing file
    f = tmp_path / "test.txt"
    f.write_text("hello world")
    h = _sha256_file(str(f))
    assert h is not None
    assert len(h) == 64
    
    # Nonexistent file returns None
    assert _sha256_file(str(tmp_path / "nonexistent.txt")) is None

    # Test sha256_dict
    h2 = _sha256_dict({"a": 1, "b": 2})
    assert len(h2) == 64

def test_firebase_provider_simulation_and_live(tmp_path):
    provider = FirebaseCloudProvider()
    
    # In simulation mode (no creds file)
    url = provider.upload_file(str(tmp_path), "folder")
    assert "simulated-bucket" in url
    
    res1 = provider.upload_firestore_document("col", "doc1", {"key": "val"})
    assert res1 is True
    
    res2 = provider.upload_firestore_batch("col", [{"event_id": "e1", "x": 1}])
    assert res2 is True

    # Test when initialized is True with mock db/bucket
    provider.initialized = True
    mock_bucket = MagicMock()
    mock_blob = MagicMock()
    mock_blob.public_url = "https://storage.googleapis.com/real/file.mp4"
    mock_bucket.blob.return_value = mock_blob
    provider.bucket = mock_bucket
    
    test_file = tmp_path / "vid.mp4"
    test_file.write_bytes(b"data")
    
    url_real = provider.upload_file(str(test_file), "videos")
    assert url_real == "https://storage.googleapis.com/real/file.mp4"
    
    # Test firestore document with mock db
    mock_db = MagicMock()
    provider.db = mock_db
    assert provider.upload_firestore_document("col", "doc1", {"a": 1}) is True
    
    # Test firestore batch with mock db
    mock_batch = MagicMock()
    mock_db.batch.return_value = mock_batch
    assert provider.upload_firestore_batch("col", [{"event_id": "e1"}]) is True

def test_aws_s3_provider(tmp_path):
    s3 = AWSS3Provider()
    url = s3.upload_file(str(tmp_path), "folder")
    assert "s3" in url
    
    # Test with initialized mock client
    s3.initialized = True
    s3.s3_client = MagicMock()
    test_file = tmp_path / "img.jpg"
    test_file.write_bytes(b"img")
    
    url_real = s3.upload_file(str(test_file), "images")
    assert "img.jpg" in url_real

def test_offline_queue_manager(tmp_path):
    qdir = tmp_path / "queue"
    queue = OfflineQueueManager(queue_dir=str(qdir))
    
    job1 = CloudUploadJob(file_type="video", content_hash="hash1")
    assert queue.add_job(job1) is True
    assert queue.pending_count() == 1
    assert queue.total_count() == 1
    
    # Deduplication check
    job1_dup = CloudUploadJob(file_type="video", content_hash="hash1")
    assert queue.add_job(job1_dup) is False
    
    # Pop job
    next_job = queue.pop_next_pending_job()
    assert next_job.job_id == job1.job_id
    
    # Mark uploading, failed, completed
    queue.mark_uploading(job1.job_id)
    queue.mark_failed_attempt(job1.job_id)
    assert queue.jobs[0].retry_count == 1
    
    queue.mark_completed(job1.job_id)
    assert queue.pending_count() == 0
    assert queue.total_count() == 0

def test_telemetry_batch_buffer():
    buf = _TelemetryBatchBuffer(max_size=2)
    buf.push_sensor({"rpm": 2000})
    assert not buf.sensor_ready()
    buf.push_sensor({"rpm": 2500})
    assert buf.sensor_ready()
    
    items = buf.flush_sensor()
    assert len(items) == 2
    assert not buf.sensor_ready()

    buf.push_gps({"lat": 12.0})
    assert not buf.gps_ready()
    buf.push_gps({"lat": 12.1})
    assert buf.gps_ready()
    gps_items = buf.flush_gps()
    assert len(gps_items) == 2

def test_cloud_sync_manager_full_flow(tmp_path):
    sync = CloudSyncManager()
    
    # Enqueue calls with distinct file contents
    f1 = tmp_path / "video.mp4"
    f1.write_bytes(b"Video content 1")
    f2 = tmp_path / "img.jpg"
    f2.write_bytes(b"Image content 2")
    f3 = tmp_path / "report.pdf"
    f3.write_bytes(b"Report content 3")
    
    j1 = sync.enqueue_video_upload(str(f1))
    assert j1.startswith("job_")
    
    j2 = sync.enqueue_image_upload(str(f2))
    assert j2.startswith("job_")

    j3 = sync.enqueue_report_upload(str(f3))
    assert j3.startswith("job_")

    s_id = sync.enqueue_sensor_log_upload({"ax": 0.1})
    assert s_id.startswith("buffered_sensor_")

    g_id = sync.enqueue_gps_log_upload({"lat": 10.0})
    assert g_id.startswith("buffered_gps_")

    # Queue status
    status = sync.get_queue_status()
    assert status["total"] >= 3
    assert status["pending"] >= 3

    # Flush batch buffers manually
    sync._flush_batch_buffers()

    # Execute job
    job = sync.offline_queue.pop_next_pending_job()
    assert job is not None
    success = sync._execute_upload_job(job)
    assert success is True

    # Start and stop daemon thread
    sync.start()
    assert sync.is_running is True
    time.sleep(0.1)
    sync.stop()
    assert sync.is_running is False
