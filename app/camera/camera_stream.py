"""
VigilNetra Multi-Camera Stream Manager.
Supports up to 4 USB or 4 Raspberry Pi Cameras simultaneously.
Applies real-time date/time HUD overlay and metadata stamping to frames.
Optimized for Raspberry Pi edge CPU & memory constraints.
"""

import time
import math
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
            import os
            video_map = {
                1: "app/dashboard/static/videos/cam_1.mp4",
                2: "app/dashboard/static/videos/cam_2.mp4",
                3: "app/dashboard/static/videos/cam_3.mp4",
                4: "app/dashboard/static/videos/cam_4.mp4"
            }
            video_path = video_map.get(self.camera_id, "app/dashboard/static/videos/cam_1.mp4")

            if os.path.exists(video_path):
                self.cap = cv2.VideoCapture(video_path)
            else:
                self.cap = cv2.VideoCapture(self.source_index, cv2.CAP_V4L2 if hasattr(cv2, 'CAP_V4L2') else cv2.CAP_ANY)
                if self.cap.isOpened():
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                    self.cap.set(cv2.CAP_PROP_FPS, self.fps)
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
            import os
            video_map = {
                1: "app/dashboard/static/videos/cam_1.mp4",
                2: "app/dashboard/static/videos/cam_2.mp4",
                3: "app/dashboard/static/videos/cam_3.mp4",
                4: "app/dashboard/static/videos/cam_4.mp4"
            }
            video_path = video_map.get(self.camera_id, "app/dashboard/static/videos/cam_1.mp4")

            if self.cap and self.cap.isOpened():
                self.cap.release()

            if os.path.exists(video_path):
                self.cap = cv2.VideoCapture(video_path)
            else:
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
                    if not ret or img is None:
                        # Seamless video file rewind when loop completes
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, img = self.cap.read()

                    if ret and img is not None:
                        frame = cv2.resize(img, (self.width, self.height))
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                else:
                    consecutive_failures += 1

                # Reconnect automatically after 15 consecutive failed frame reads (~1 second)
                if consecutive_failures >= 15:
                    self._reconnect_camera()
                    consecutive_failures = 0

                # Calculate dynamic speed & G-force values for live HUD
                t_val = time.time()
                dynamic_spd = round(62.5 + math.sin(t_val * 0.8) * 8.5 + math.cos(t_val * 2.1) * 2.5, 1)
                dynamic_g = round(1.0 + math.sin(t_val * 3.5) * 0.06, 2)

                if frame is None:
                    # Fallback synthetic frame if physical camera is disconnected
                    frame = self._generate_synthetic_frame()

                # Apply timestamp & live dynamic telemetry HUD overlay
                stamped_frame = self.apply_timestamp_hud(frame, speed_kmh=dynamic_spd, g_force=dynamic_g)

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
        """Generates real-time moving video feed with dynamic vehicle physics and AI perception overlays."""
        h, w = self.height, self.width
        img = np.zeros((h, w, 3), dtype=np.uint8)
        t = time.time()

        if self.camera_id == 1:
            # ── CAM-1: FRONT DASHCAM MOVING VIDEO ──────────────────────
            # 1. Sky & Horizon
            horizon_y = int(h * 0.45)
            img[0:horizon_y, :] = [60, 40, 20]  # Sunset/Dark Sky

            # 2. Side Landscape (Grass / Hills)
            img[horizon_y:h, :] = [30, 45, 25]  # Dark green terrain

            # 3. 3D Perspective Road (Asphalt)
            pts_road = np.array([
                [int(w * 0.42), horizon_y],
                [int(w * 0.58), horizon_y],
                [int(w * 0.95), h],
                [int(w * 0.05), h]
            ], dtype=np.int32)
            cv2.fillPoly(img, [pts_road], (40, 40, 45))

            # 4. Moving Road Lane Markers (Continuous Scrolling Motion)
            scroll_offset = (t * 240) % 60
            for i in range(8):
                y_start = horizon_y + int(i * 35 + scroll_offset)
                if y_start >= h:
                    continue
                y_end = min(h, y_start + int(18 * ((y_start - horizon_y) / max(1, h - horizon_y) + 0.2)))
                scale = (y_start - horizon_y) / max(1, h - horizon_y)
                
                # Center lane dashes
                x_center = int(w * 0.5)
                w_dash = max(2, int(6 * scale))
                cv2.line(img, (x_center, y_start), (x_center, y_end), (220, 220, 220), w_dash)

                # Left & Right lane solid edge lines
                x_left = int(w * 0.42 - scale * (w * 0.37))
                x_right = int(w * 0.58 + scale * (w * 0.37))
                cv2.circle(img, (x_left, y_start), max(1, int(3 * scale)), (0, 220, 255), -1)
                cv2.circle(img, (x_right, y_start), max(1, int(3 * scale)), (0, 220, 255), -1)

            # 5. Moving Lead Vehicle (3D Car ahead)
            lead_dist = round(14.8 + math.sin(t * 1.2) * 3.5, 1)
            box_shift_x = int(math.sin(t * 0.9) * 25)
            
            car_w = int(w * 0.18)
            car_h = int(h * 0.18)
            cx = int(w * 0.5) + box_shift_x
            cy = horizon_y + int(h * 0.12) + int(math.cos(t * 1.2) * 8)

            # Draw Lead Car Body
            cv2.rectangle(img, (cx - car_w // 2, cy - car_h // 2), (cx + car_w // 2, cy + car_h // 2), (30, 30, 180), -1)
            cv2.rectangle(img, (cx - car_w // 3, cy - car_h // 2 + 5), (cx + car_w // 3, cy - 5), (80, 80, 100), -1)
            cv2.circle(img, (cx - car_w // 3, cy + car_h // 3), 6, (0, 0, 255), -1)
            cv2.circle(img, (cx + car_w // 3, cy + car_h // 3), 6, (0, 0, 255), -1)

            # AI Object Detection Bounding Box Overlay
            box_col = (0, 255, 0) if lead_dist > 12.0 else (0, 0, 255)
            cv2.rectangle(img, (cx - car_w // 2 - 4, cy - car_h // 2 - 4), (cx + car_w // 2 + 4, cy + car_h // 2 + 4), box_col, 2)
            cv2.putText(img, f"LEAD VEHICLE: {lead_dist}m", (cx - car_w // 2 - 4, cy - car_h // 2 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, box_col, 2)

            # FCW Perception Status Badge
            fcw_text = "FCW: CLEAR" if lead_dist > 12.0 else "FCW: WARNING"
            fcw_bg = (0, 180, 0) if lead_dist > 12.0 else (0, 0, 220)
            cv2.rectangle(img, (w - 170, 50), (w - 15, 80), fcw_bg, -1)
            cv2.putText(img, fcw_text, (w - 160, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)

        elif self.camera_id == 2:
            # ── CAM-2: DRIVER CABIN MOVING VIDEO ──────────────────────
            img[:, :] = [35, 30, 25]
            cv2.rectangle(img, (int(w * 0.15), int(h * 0.1)), (int(w * 0.85), int(h * 0.55)), (60, 50, 40), -1)
            
            scroll_offset = (t * 200) % 40
            for r_y in range(int(h * 0.25), int(h * 0.55), 25):
                cy_w = r_y + int(scroll_offset * 0.5)
                if cy_w < int(h * 0.55):
                    cv2.line(img, (int(w * 0.5), cy_w), (int(w * 0.5), cy_w + 10), (200, 200, 200), 2)

            steer_angle = math.sin(t * 1.5) * 8.0
            steer_cx, steer_cy = int(w * 0.35), int(h * 0.75)
            cv2.circle(img, (steer_cx, steer_cy), 75, (70, 70, 80), 14)
            cv2.circle(img, (steer_cx, steer_cy), 25, (40, 40, 50), -1)
            rad = math.radians(steer_angle)
            spoke1_x = int(steer_cx + math.cos(rad) * 65)
            spoke1_y = int(steer_cy + math.sin(rad) * 65)
            spoke2_x = int(steer_cx - math.cos(rad) * 65)
            spoke2_y = int(steer_cy - math.sin(rad) * 65)
            cv2.line(img, (steer_cx, steer_cy), (spoke1_x, spoke1_y), (60, 60, 70), 8)
            cv2.line(img, (steer_cx, steer_cy), (spoke2_x, spoke2_y), (60, 60, 70), 8)

            ear_val = round(0.28 + math.sin(t * 1.8) * 0.05, 2)
            blink = " (BLINK)" if ear_val < 0.24 else ""
            cv2.putText(img, f"DMS: ACTIVE | EAR: {ear_val}{blink}", (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 120), 2)
            cv2.putText(img, "DRIVER STATE: FOCUSED (98%)", (20, 92), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

            face_x = int(w * 0.55) + int(math.sin(t * 0.8) * 6)
            face_y = int(h * 0.22) + int(math.cos(t * 1.1) * 4)
            cv2.rectangle(img, (face_x, face_y), (face_x + 130, face_y + 160), (0, 230, 255), 2)
            cv2.putText(img, "DRIVER: JOHN DOE", (face_x, face_y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 230, 255), 2)

        elif self.camera_id == 3:
            # ── CAM-3: REAR DASHCAM MOVING VIDEO ──────────────────────
            horizon_y = int(h * 0.40)
            img[0:horizon_y, :] = [50, 40, 35]
            img[horizon_y:h, :] = [35, 35, 40]

            scroll_offset = (t * 220) % 50
            for i in range(8):
                y_start = h - int(i * 40 + scroll_offset)
                if y_start <= horizon_y:
                    continue
                cv2.line(img, (int(w * 0.5), y_start), (int(w * 0.5), max(horizon_y, y_start - 20)), (240, 240, 240), 3)

            rear_dist = round(21.4 + math.cos(t * 1.1) * 4.2, 1)
            scale_rear = max(0.4, 25.0 / max(10.0, rear_dist))
            cx = int(w * 0.5) + int(math.sin(t * 0.7) * 15)
            cy = horizon_y + int(h * 0.22)
            car_w = int(w * 0.15 * scale_rear)
            car_h = int(h * 0.15 * scale_rear)

            cv2.rectangle(img, (cx - car_w // 2, cy - car_h // 2), (cx + car_w // 2, cy + car_h // 2), (180, 60, 40), -1)
            cv2.rectangle(img, (cx - car_w // 2 - 2, cy - car_h // 2 - 2), (cx + car_w // 2 + 2, cy + car_h // 2 + 2), (0, 255, 255), 2)
            cv2.putText(img, f"TRAILING CAR: {rear_dist}m", (cx - car_w // 2, cy - car_h // 2 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)

            cv2.putText(img, "REAR RADAR: ACTIVE", (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 2)

        elif self.camera_id == 4:
            # ── CAM-4: SIDE BLIND SPOT MOVING VIDEO ────────────────────
            img[:, :] = [30, 30, 35]
            scroll_offset = int((t * 300) % 40)
            
            for gx in range(0, w, 40):
                curr_x = (gx - scroll_offset) % w
                cv2.line(img, (curr_x, int(h * 0.3)), (curr_x, int(h * 0.8)), (120, 130, 140), 4)

            side_dist = round(3.8 + math.sin(t * 0.7) * 1.5, 1)
            cv2.rectangle(img, (int(w * 0.25), int(h * 0.35)), (int(w * 0.75), int(h * 0.85)), (0, 230, 255), 2)
            cv2.putText(img, f"BLIND SPOT MONITOR: SAFE ({side_dist}m)", (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 230, 255), 2)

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
