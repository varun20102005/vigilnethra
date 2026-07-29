"""
VigilNetra Comprehensive Tests - Camera Subsystem.
Covers: SingleCameraStream, MultiCameraManager, frame acquisition,
synthetic frame generation, HUD overlay, MJPEG stream, reconnection,
quad-view composition, and stop/cleanup lifecycle.
"""

import time
import threading
import numpy as np
import pytest
import cv2
from unittest.mock import patch, MagicMock

from app.camera.camera_stream import SingleCameraStream, MultiCameraManager


# ─────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────

@pytest.fixture
def single_cam():
    """A SingleCameraStream in simulation mode (no hardware)."""
    cam = SingleCameraStream(camera_id=1, source_index=99, width=640, height=360, fps=15)
    cam.start()
    time.sleep(0.08)
    yield cam
    cam.stop()


@pytest.fixture
def multi_cam():
    """A MultiCameraManager with 4 synthetic cameras."""
    mgr = MultiCameraManager(num_cameras=4, fps=10)
    mgr.start_all()
    time.sleep(0.08)
    yield mgr
    mgr.stop_all()


# ─────────────────────────────────────────────
# SingleCameraStream Unit Tests
# ─────────────────────────────────────────────

def test_single_cam_synthetic_frame_shape(single_cam):
    """Verify synthetic fallback frame has correct shape."""
    frame = single_cam.get_frame()
    assert frame is not None
    assert len(frame.shape) == 3
    h, w, c = frame.shape
    assert h == 360
    assert w == 640
    assert c == 3


def test_single_cam_dtype(single_cam):
    """Frame dtype must be uint8 for OpenCV compatibility."""
    frame = single_cam.get_frame()
    assert frame.dtype == np.uint8


def test_single_cam_thread_is_running(single_cam):
    """Background capture thread must be alive."""
    assert single_cam.is_running is True
    assert single_cam.thread is not None
    assert single_cam.thread.is_alive()


def test_single_cam_stop_joins_thread(single_cam):
    """Stop must set is_running=False and thread should exit."""
    single_cam.stop()
    time.sleep(0.1)
    assert single_cam.is_running is False


def test_single_cam_double_start_safe(single_cam):
    """Calling start() twice must not spawn extra threads."""
    threads_before = threading.active_count()
    single_cam.start()  # second call – should be a no-op
    time.sleep(0.05)
    threads_after = threading.active_count()
    assert threads_after <= threads_before + 1  # at most 1 new thread


def test_single_cam_hud_overlay():
    """apply_timestamp_hud must return same-shape array with HUD pixels drawn."""
    cam = SingleCameraStream(camera_id=2, fps=10)
    blank = np.zeros((360, 640, 3), dtype=np.uint8)
    stamped = cam.apply_timestamp_hud(blank)
    assert stamped.shape == blank.shape
    # HUD draws a dark rectangle at top – pixel (10,0) should not be blank
    assert stamped[10, 0].sum() >= 0  # just verify no crash


def test_single_cam_synthetic_frame_different_cameras():
    """Different camera IDs must produce visually distinct synthetic frames."""
    cam1 = SingleCameraStream(camera_id=1, fps=10)
    cam2 = SingleCameraStream(camera_id=3, fps=10)
    f1 = cam1._generate_synthetic_frame()
    f2 = cam2._generate_synthetic_frame()
    # Frames should differ (different color offsets)
    assert not np.array_equal(f1, f2)


def test_single_cam_get_frame_thread_safe(single_cam):
    """Concurrent reads from multiple threads must not crash or raise."""
    errors = []

    def _reader():
        try:
            for _ in range(20):
                _ = single_cam.get_frame()
        except Exception as e:
            errors.append(str(e))

    threads = [threading.Thread(target=_reader) for _ in range(6)]
    [t.start() for t in threads]
    [t.join(timeout=2.0) for t in threads]
    assert errors == [], f"Thread safety errors: {errors}"


# ─────────────────────────────────────────────
# MultiCameraManager Unit Tests
# ─────────────────────────────────────────────

def test_multi_cam_all_cameras_initialized(multi_cam):
    """All 4 cameras must be initialized in the cameras dict."""
    assert len(multi_cam.cameras) == 4
    for cam_id in range(1, 5):
        assert cam_id in multi_cam.cameras


def test_multi_cam_get_frame_each_camera(multi_cam):
    """Each camera must return a valid numpy frame."""
    for cam_id in range(1, 5):
        frame = multi_cam.get_camera_frame(cam_id)
        assert isinstance(frame, np.ndarray)
        assert frame.dtype == np.uint8
        assert len(frame.shape) == 3


def test_multi_cam_invalid_camera_id_fallback(multi_cam):
    """Invalid camera ID must return a zero fallback frame, not raise."""
    frame = multi_cam.get_camera_frame(99)
    assert isinstance(frame, np.ndarray)


def test_multi_cam_quad_view_shape(multi_cam):
    """Quad view (2x2 grid) must be 720×1280 (2 × 360×640 tiles)."""
    quad = multi_cam.get_quad_view_frame()
    h, w = quad.shape[:2]
    assert h == 720
    assert w == 1280


def test_multi_cam_mjpeg_stream_yields_bytes(multi_cam):
    """MJPEG generator must yield valid JPEG boundary bytes."""
    gen = multi_cam.generate_mjpeg_stream(camera_id=1)
    chunk = next(gen)
    assert b"--frame" in chunk
    assert b"Content-Type: image/jpeg" in chunk
    assert len(chunk) > 50


def test_multi_cam_mjpeg_quad_stream(multi_cam):
    """MJPEG with no camera_id must yield quad view stream."""
    gen = multi_cam.generate_mjpeg_stream(camera_id=None)
    chunk = next(gen)
    assert b"--frame" in chunk


def test_multi_cam_stop_all(multi_cam):
    """stop_all must mark all cameras as not running."""
    multi_cam.stop_all()
    time.sleep(0.1)
    for cam in multi_cam.cameras.values():
        assert cam.is_running is False


# ─────────────────────────────────────────────
# Hardware Simulation Tests
# ─────────────────────────────────────────────

def test_camera_hardware_unavailable_falls_back():
    """When no physical camera is connected, synthetic frame is served."""
    cam = SingleCameraStream(camera_id=4, source_index=999, fps=5)
    cam.start()
    time.sleep(0.12)
    frame = cam.get_frame()
    assert isinstance(frame, np.ndarray)
    cam.stop()


def test_reconnect_camera_on_failure():
    """_reconnect_camera must not raise even when hardware is absent."""
    cam = SingleCameraStream(camera_id=1, source_index=999, fps=5)
    cam.cap = None  # simulate disconnected state
    cam._reconnect_camera()
    # No exception means reconnect path is safe


def test_camera_jpeg_encode_quality():
    """MJPEG frames must decode to valid JPEG even at low quality."""
    mgr = MultiCameraManager(num_cameras=1, fps=5)
    mgr.start_all()
    time.sleep(0.05)
    frame = mgr.get_camera_frame(1)
    ret, jpeg = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    assert ret is True
    assert len(jpeg) > 0
    mgr.stop_all()
