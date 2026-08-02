"""
VigilNetra Unit Tests - Cloud Synchronization Engine.
Tests Firebase and AWS S3 providers, video/image/sensor/GPS/report uploads,
offline queue persistence, automatic retries, deduplication, batching, and status API.
"""

import os
from app.cloud.cloud_sync_manager import (
    CloudSyncManager, OfflineQueueManager, CloudUploadJob,
    FirebaseCloudProvider, AWSS3Provider,
    _sha256_file, _sha256_dict,
)


def test_offline_queue_manager(tmp_path):
    q_dir = tmp_path / "test_queue"
    queue = OfflineQueueManager(queue_dir=str(q_dir))

    job1 = CloudUploadJob(file_type="video", file_path="test_clip.mp4")
    job2 = CloudUploadJob(file_type="sensor_log", payload_data={"rpm": 3000, "g_force": 3.2})

    queue.add_job(job1)
    queue.add_job(job2)

    assert len(queue.jobs) == 2
    next_j = queue.pop_next_pending_job()
    assert next_j.job_id == job1.job_id

    queue.mark_completed(job1.job_id)
    assert len(queue.jobs) == 1
    assert queue.jobs[0].job_id == job2.job_id


def test_queue_sha256_deduplication(tmp_path):
    q_dir = tmp_path / "dedup_queue"
    queue = OfflineQueueManager(queue_dir=str(q_dir))

    shared_hash = "a" * 64
    job_a = CloudUploadJob(file_type="video", file_path="clip.mp4", content_hash=shared_hash)
    job_b = CloudUploadJob(file_type="video", file_path="clip.mp4", content_hash=shared_hash)

    added_a = queue.add_job(job_a)
    added_b = queue.add_job(job_b)

    assert added_a is True
    assert added_b is False
    assert len(queue.jobs) == 1


def test_mark_uploading(tmp_path):
    q_dir = tmp_path / "uploading_queue"
    queue = OfflineQueueManager(queue_dir=str(q_dir))

    job = CloudUploadJob(file_type="report", file_path="report.pdf")
    queue.add_job(job)
    queue.mark_uploading(job.job_id)

    # UPLOADING jobs should not be returned by pop_next_pending_job
    next_j = queue.pop_next_pending_job()
    assert next_j is None

    target = next((j for j in queue.jobs if j.job_id == job.job_id), None)
    assert target is not None
    assert target.status == "UPLOADING"


def test_mark_failed_retry_exhaustion(tmp_path):
    q_dir = tmp_path / "retry_queue"
    queue = OfflineQueueManager(queue_dir=str(q_dir))

    job = CloudUploadJob(file_type="sensor_log", payload_data={"x": 1}, max_retries=3)
    queue.add_job(job)

    for _ in range(3):
        j = queue.pop_next_pending_job()
        if j:
            queue.mark_failed_attempt(j.job_id)

    failed_job = next((j for j in queue.jobs if j.job_id == job.job_id), None)
    assert failed_job is not None
    assert failed_job.status == "FAILED"
    assert queue.pop_next_pending_job() is None


def test_atomic_queue_persistence_across_reload(tmp_path):
    q_dir = tmp_path / "persist_queue"
    queue1 = OfflineQueueManager(queue_dir=str(q_dir))

    job = CloudUploadJob(file_type="video", file_path="persist_test.mp4")
    queue1.add_job(job)
    queue1.save_queue(force=True)

    queue2 = OfflineQueueManager(queue_dir=str(q_dir))
    assert len(queue2.jobs) == 1
    assert queue2.jobs[0].job_id == job.job_id
    assert queue2.jobs[0].file_type == "video"


def test_sha256_utilities(tmp_path):
    dummy = tmp_path / "sample.bin"
    dummy.write_bytes(b"vigilnetra-test-payload")

    file_hash = _sha256_file(str(dummy))
    assert file_hash is not None
    assert len(file_hash) == 64

    dict_hash = _sha256_dict({"key": "value", "n": 42})
    assert len(dict_hash) == 64

    dict_hash2 = _sha256_dict({"n": 42, "key": "value"})
    assert dict_hash == dict_hash2


def test_batch_buffer_sensor_coalescing(tmp_path):
    manager = CloudSyncManager()
    manager.offline_queue = OfflineQueueManager(queue_dir=str(tmp_path / "batch_queue"))

    for i in range(5):
        manager.enqueue_sensor_log_upload({"rpm": 3000 + i, "speed": 60.0 + i})

    initial_count = len(manager.offline_queue.jobs)
    manager._flush_batch_buffers()
    after_flush = len(manager.offline_queue.jobs)

    assert after_flush == initial_count + 1

    batch_job = manager.offline_queue.jobs[-1]
    assert batch_job.file_type == "sensor_log"
    assert "batch" in batch_job.payload_data
    assert batch_job.payload_data["count"] == 5


def test_get_queue_status(tmp_path):
    manager = CloudSyncManager()
    manager.offline_queue = OfflineQueueManager(queue_dir=str(tmp_path / "status_queue"))

    dummy_vid = tmp_path / "v.mp4"
    dummy_vid.write_text("x", encoding="utf-8")
    dummy_img = tmp_path / "i.jpg"
    dummy_img.write_text("y", encoding="utf-8")

    manager.enqueue_video_upload(str(dummy_vid))
    manager.enqueue_image_upload(str(dummy_img))

    status = manager.get_queue_status()
    assert status["total"] >= 2
    assert status["pending"] >= 2
    assert "network_available" in status


def test_firebase_and_aws_providers(tmp_path):
    dummy_file = tmp_path / "incident_report.html"
    dummy_file.write_text("<h1>VigilNetra Black Box Report</h1>", encoding="utf-8")

    fb = FirebaseCloudProvider()
    fb_url = fb.upload_file(str(dummy_file), "reports")
    assert "reports/incident_report.html" in fb_url

    aws = AWSS3Provider()
    aws_url = aws.upload_file(str(dummy_file), "reports")
    assert "reports/incident_report.html" in aws_url


def test_cloud_sync_manager_all_asset_types(tmp_path):
    dummy_img = tmp_path / "snap.jpg"
    dummy_img.write_text("image_data", encoding="utf-8")

    dummy_vid = tmp_path / "clip.mp4"
    dummy_vid.write_text("video_data", encoding="utf-8")

    dummy_rep = tmp_path / "report.html"
    dummy_rep.write_text("report_data", encoding="utf-8")

    q_dir = tmp_path / "test_isolated_queue"
    manager = CloudSyncManager()
    manager.offline_queue = OfflineQueueManager(queue_dir=str(q_dir))

    # File-based uploads go directly into queue
    manager.enqueue_video_upload(str(dummy_vid))
    manager.enqueue_image_upload(str(dummy_img))
    manager.enqueue_report_upload(str(dummy_rep))

    # Sensor/GPS logs go into batch buffer; flush to create queue jobs
    manager.enqueue_sensor_log_upload({"accel_z": 1.2, "speed": 65.0})
    manager.enqueue_gps_log_upload({"lat": 37.77, "lon": -122.41})
    manager._flush_batch_buffers()

    assert len(manager.offline_queue.jobs) == 5

    j_next = manager.offline_queue.pop_next_pending_job()
    assert j_next is not None
    success = manager._execute_upload_job(j_next)
    assert success is True
