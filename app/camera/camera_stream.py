"""
VigilNetra Multi-Camera Stream Manager.
Supports up to 4 USB or 4 Raspberry Pi Cameras simultaneously.
Applies real-time date/time HUD overlay and metadata stamping to frames.
Optimized for Raspberry Pi edge CPU & memory constraints.
"""

import time
import logging
import threading
import cv2
import numpy as np
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.Camera")


class SingleCameraStream:
    """Threaded capture handler for a single USB or Pi Camera stream."""

    def __init__(self, camera_id: int, source_index: int = 0, width: int = 1280, height: int = 720, fps: int = 15):
        self.camera_id = camera_id          # Logical Cam ID (1, 2, 3, 4)
        self.source_index = source_index    # Hardware device index (0, 1, 2, 3) or RTSP path
        self.width = width
        self.height = height
        self.fps = fps

        self.cap: Optional[cv2.VideoCapture] = None
        self.is_running = False
        self.current_frame: Optional[np.ndarray] = None
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None
        self.camera_name = f"CAM_{camera_id}"
        self._cached_synthetic: Optional[np.ndarray] = None

    def start(self):
        """Starts background capture thread for this camera."""
        if self.is_running:
            return
        self.is_running = True

        try:
            self.cap = cv2.VideoCapture(self.source_index, cv2.CAP_V4L2 if hasattr(cv2, 'CAP_V4L2') else cv2.CAP_ANY)
            if self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                self.cap.set(cv2.CAP_PROP_FPS, self.fps)
                # Raspberry Pi V4L2 optimization
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            else:
                self.cap = None
        except Exception:
            self.cap = None

        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()

    def _reconnect_camera(self):
        """Attempts automatic hardware reconnection if camera disconnects or freezes."""
        try:
            if self.cap and self.cap.isOpened():
                self.cap.release()
            self.cap = cv2.VideoCapture(self.source_index, cv2.CAP_V4L2 if hasattr(cv2, 'CAP_V4L2') else cv2.CAP_ANY)
            if self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                self.cap.set(cv2.CAP_PROP_FPS, self.fps)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            self.cap = None

    def _capture_loop(self):
        """Continuous frame acquisition thread with automatic error recovery & reconnection."""
        frame_interval = 1.0 / self.fps
        consecutive_failures = 0

        try:
            while self.is_running:
                start_time = time.time()
                frame = None

                if self.cap and self.cap.isOpened():
                    ret, img = self.cap.read()
                    if ret and img is not None:
                        frame = img
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                else:
                    consecutive_failures += 1

                # Reconnect automatically after 15 consecutive failed frame reads (~1 second)
                if consecutive_failures >= 15:
                    self._reconnect_camera()
                    consecutive_failures = 0

                if frame is None:
                    # Fallback synthetic frame if physical camera is disconnected
                    frame = self._generate_synthetic_frame()

                # Apply timestamp & HUD overlay
                stamped_frame = self.apply_timestamp_hud(frame)

                with self.lock:
                    self.current_frame = stamped_frame

                elapsed = time.time() - start_time
                sleep_time = max(0.001, frame_interval - elapsed)
                time.sleep(sleep_time)
        finally:
            if self.cap and self.cap.isOpened():
                try:
                    self.cap.release()
                except Exception as e:
                    logger.debug(f"Camera release ignore: {e}")

    def apply_timestamp_hud(self, frame: np.ndarray, speed_kmh: float = 0.0, g_force: float = 1.0) -> np.ndarray:
        """Applies date/time timestamp and Black Box metadata HUD overlay to frame."""
        now = datetime.now(timezone.utc)
        timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " UTC"

        h, w = frame.shape[:2]

        # Top overlay banner bar
        cv2.rectangle(frame, (0, 0), (w, 36), (10, 15, 25), -1)

        # Stamped Text: Timestamp + Camera ID
        hud_text = f"VIGILNETRA [{self.camera_name}] | {timestamp_str}"
        cv2.putText(frame, hud_text, (12, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 230, 255), 2)

        # Telematics info
        telem_text = f"SPD: {speed_kmh:.1f} KM/H  G: {g_force:.2f}G"
        cv2.putText(frame, telem_text, (w - 280, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

        return frame

    def _generate_synthetic_frame(self) -> np.ndarray:
        """Generates synthetic video feed for demonstration/testing on non-hardware platforms."""
        if self._cached_synthetic is not None:
            return self._cached_synthetic

        img = np.zeros((self.height, self.width, 3), dtype=np.uint8)

        # Draw road environment depending on camera ID perspective
        color_offset = (self.camera_id * 50) % 255
        cv2.rectangle(img, (0, 0), (self.width, int(self.height * 0.5)), (30, 30, 40), -1)
        cv2.rectangle(img, (0, int(self.height * 0.5)), (self.width, self.height), (20, 20 + color_offset // 4, 20), -1)

        # Perspective lines
        cv2.line(img, (int(self.width * 0.4), int(self.height * 0.5)), (80, self.height), (0, 200, 255), 2)
        cv2.line(img, (int(self.width * 0.6), int(self.height * 0.5)), (self.width - 80, self.height), (0, 200, 255), 2)

        # Camera Identifier watermark
        cv2.putText(img, f"CAMERA CH-{self.camera_id}", (int(self.width * 0.35), int(self.height * 0.4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (100, 255, 100), 2)

        self._cached_synthetic = img
        return img

    def get_frame(self) -> np.ndarray:
        """Returns the latest timestamped frame."""
        with self.lock:
            if self.current_frame is None:
                return self._generate_synthetic_frame().copy()
            return self.current_frame.copy()

    def stop(self):
        """Stops single camera thread."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)
        if self.cap and self.cap.isOpened():
            self.cap.release()


class MultiCameraManager:
    """
    Manages up to 4 USB or 4 Raspberry Pi Cameras simultaneously.
    Provides combined quad-view matrix stream and individual camera streams.
    """

    def __init__(self, num_cameras: int = 4, fps: int = 15):
        self.num_cameras = num_cameras
        self.fps = fps
        self.cameras: Dict[int, SingleCameraStream] = {}
        self._quad_matrix = np.zeros((720, 1280, 3), dtype=np.uint8)
        self._init_cameras()

    def _init_cameras(self):
        """Initializes 4 camera stream instances (CAM 1..4)."""
        for i in range(1, self.num_cameras + 1):
            source_index = i - 1  # Hardware indices 0, 1, 2, 3
            cam_stream = SingleCameraStream(camera_id=i, source_index=source_index, fps=self.fps)
            self.cameras[i] = cam_stream

    def start_all(self):
        """Starts all 4 camera capture threads."""
        for cam in self.cameras.values():
            cam.start()

    def get_camera_frame(self, camera_id: int) -> np.ndarray:
        """Returns latest timestamped frame for specific camera (1..4)."""
        if camera_id in self.cameras:
            return self.cameras[camera_id].get_frame()
        # Fallback
        h, w = settings.FRAME_HEIGHT, settings.FRAME_WIDTH
        return np.zeros((h, w, 3), dtype=np.uint8)

    def get_quad_view_frame(self) -> np.ndarray:
        """
        Combines all 4 camera streams into a single 2x2 Quad-View video matrix.
        Uses in-place slice assignment to avoid hstack/vstack array allocations.
        """
        frame1 = self.get_camera_frame(1)
        frame2 = self.get_camera_frame(2)
        frame3 = self.get_camera_frame(3)
        frame4 = self.get_camera_frame(4)

        target_w, target_h = 640, 360
        # Slice assignment directly into quad matrix
        cv2.resize(frame1, (target_w, target_h), dst=self._quad_matrix[0:target_h, 0:target_w])
        cv2.resize(frame2, (target_w, target_h), dst=self._quad_matrix[0:target_h, target_w:1280])
        cv2.resize(frame3, (target_w, target_h), dst=self._quad_matrix[target_h:720, 0:target_w])
        cv2.resize(frame4, (target_w, target_h), dst=self._quad_matrix[target_h:720, target_w:1280])

        return self._quad_matrix.copy()

    def generate_mjpeg_stream(self, camera_id: Optional[int] = None):
        """Yields MJPEG encoded video stream for web dashboard."""
        while True:
            if camera_id and camera_id in (1, 2, 3, 4):
                frame = self.get_camera_frame(camera_id)
            else:
                frame = self.get_quad_view_frame()

            ret, jpeg = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if ret:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
            time.sleep(1.0 / self.fps)

    def stop_all(self):
        """Stops all camera hardware streams."""
        for cam in self.cameras.values():
            cam.stop()
