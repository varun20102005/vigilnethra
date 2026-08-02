"""
VigilNetra 10-Minute Rolling Buffer & Incident Clip Engine.
Maintains continuous rolling 10-minute video buffer across 4 cameras.
Upon accident trigger:
- Extracts 5 minutes BEFORE accident.
- Captures 5 minutes AFTER accident.
- Timestamped, stored by date (reports/clips/YYYY-MM-DD/incident_<id>/), and automatically compressed.
Optimized for Raspberry Pi edge performance and memory efficiency.
"""

import os
import glob
import time
import shutil
import threading
import logging
import cv2
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from app.camera.camera_stream import MultiCameraManager
from app.camera.compressor import VideoCompressor
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.RingBuffer")


class TenMinuteRollingBuffer:
    """
    Rolling 10-minute continuous buffer manager for 4 cameras.
    Uses rolling 1-minute video chunk files on disk/RAM-disk to avoid Pi RAM exhaustion.
    """

    def __init__(self, camera_manager: MultiCameraManager,
                 buffer_dir: str = "logs/buffer",
                 reports_dir: str = "reports/clips",
                 fps: int = 15):
        self.camera_manager = camera_manager
        self.buffer_dir = buffer_dir
        self.reports_dir = reports_dir
        self.fps = fps

        self.buffer_duration_sec = 600   # 10 minutes total buffer
        self.chunk_duration_sec = 60     # 1 minute per chunk file
        self.max_chunks = 10             # Keep last 10 1-minute chunks per camera

        self.is_running = False
        self.lock = threading.Lock()
        self.writer_thread: Optional[threading.Thread] = None
        self.compressor = VideoCompressor(target_fps=self.fps, crf=28)

        os.makedirs(self.buffer_dir, exist_ok=True)
        os.makedirs(self.reports_dir, exist_ok=True)

    def start(self):
        """Starts background continuous 10-minute rolling chunk recorder."""
        if self.is_running:
            return
        self.is_running = True
        self.writer_thread = threading.Thread(target=self._rolling_recorder_loop, daemon=True)
        self.writer_thread.start()
        logger.info("10-Minute Rolling Camera Buffer initialized.")

    def _rolling_recorder_loop(self):
        """Continuous thread writing 1-minute video chunks and purging chunks older than 10 mins."""
        fourcc = cv2.VideoWriter_fourcc(*'MJPG')

        while self.is_running:
            timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            chunk_writers: Dict[int, cv2.VideoWriter] = {}

            # Create video writers for all 4 cameras
            for cam_id in range(1, 5):
                chunk_filename = os.path.join(self.buffer_dir, f"cam_{cam_id}_{timestamp_str}.avi")
                frame = self.camera_manager.get_camera_frame(cam_id)
                h, w = frame.shape[:2]
                chunk_writers[cam_id] = cv2.VideoWriter(chunk_filename, fourcc, self.fps, (w, h))

            # Record for 60 seconds (1 chunk)
            chunk_start = time.time()
            frame_interval = 1.0 / self.fps

            while time.time() - chunk_start < self.chunk_duration_sec and self.is_running:
                loop_start = time.time()
                for cam_id in range(1, 5):
                    frame = self.camera_manager.get_camera_frame(cam_id)
                    chunk_writers[cam_id].write(frame)

                elapsed = time.time() - loop_start
                sleep_time = max(0.001, frame_interval - elapsed)
                time.sleep(sleep_time)

            # Close writers for this minute
            for writer in chunk_writers.values():
                writer.release()

            # Purge buffer chunks older than 10 minutes
            self._purge_old_chunks()

    def _purge_old_chunks(self):
        """Deletes buffer chunks older than 10 minutes per camera to conserve disk space."""
        try:
            for cam_id in range(1, 5):
                pattern = os.path.join(self.buffer_dir, f"cam_{cam_id}_*.avi")
                files = sorted(glob.glob(pattern))

                # Keep only the last 10 chunks (10 minutes)
                if len(files) > self.max_chunks:
                    for f_to_del in files[:-self.max_chunks]:
                        try:
                            os.remove(f_to_del)
                        except Exception as e_del:
                            logger.debug(f"Buffer chunk purge exception ({e_del}).")
        except Exception as e:
            logger.error(f"Error purging old buffer chunks: {e}")

    def trigger_accident_saving(self, event_id: str, pre_mins: int = 5, post_mins: int = 5) -> Dict[str, str]:
        """
        Triggered when an accident/impact occurs.
        - Harvests 5 minutes BEFORE accident from rolling buffer.
        - Records 5 minutes AFTER accident in real-time.
        - Stores in date-organized folder: reports/clips/YYYY-MM-DD/incident_<event_id>/
        - Automatically compresses saved video files in background thread.
        Returns dict of camera ID to saved video file path.
        """
        logger.warning(f"ACCIDENT TRIGGER RECEIVED [{event_id}]. Extracting {pre_mins}m pre-accident & recording {post_mins}m post-accident...")

        now = datetime.now(timezone.utc)
        date_folder = now.strftime("%Y-%m-%d")
        incident_dir = os.path.join(self.reports_dir, date_folder, f"incident_{event_id}")
        os.makedirs(incident_dir, exist_ok=True)

        saved_files: Dict[str, str] = {}

        # Launch thread to handle post-accident recording & compilation
        def _process_accident_clip():
            fourcc = cv2.VideoWriter_fourcc(*'MJPG')

            for cam_id in range(1, 5):
                cam_output_raw = os.path.join(incident_dir, f"cam_{cam_id}_raw.avi")
                sample_frame = self.camera_manager.get_camera_frame(cam_id)
                h, w = sample_frame.shape[:2]
                out_writer = cv2.VideoWriter(cam_output_raw, fourcc, self.fps, (w, h))

                # Step 1: Write 5 minutes BEFORE accident from rolling buffer
                buffer_chunks = sorted(glob.glob(os.path.join(self.buffer_dir, f"cam_{cam_id}_*.avi")))
                # Take last 5 1-minute chunks (5 minutes pre-accident)
                pre_chunks = buffer_chunks[-pre_mins:] if len(buffer_chunks) >= pre_mins else buffer_chunks

                for chunk_file in pre_chunks:
                    cap = cv2.VideoCapture(chunk_file)
                    while cap.isOpened():
                        ret, frame = cap.read()
                        if not ret:
                            break
                        out_writer.write(frame)
                    cap.release()

                # Step 2: Record 5 minutes AFTER accident in real-time
                post_frames_count = post_mins * 60 * self.fps
                frame_interval = 1.0 / self.fps

                for _ in range(post_frames_count):
                    start_t = time.time()
                    frame = self.camera_manager.get_camera_frame(cam_id)
                    out_writer.write(frame)
                    elapsed = time.time() - start_t
                    time.sleep(max(0.001, frame_interval - elapsed))

                out_writer.release()

                # Step 3: Automatically Compress Video File
                compressed_path = os.path.join(incident_dir, f"cam_{cam_id}.mp4")
                final_path = self.compressor.compress_video(cam_output_raw, compressed_path)
                saved_files[f"cam_{cam_id}"] = final_path
                logger.info(f"Incident clip for CAM_{cam_id} saved & compressed at: {final_path}")

        # Start accident clip processing in background thread
        clip_thread = threading.Thread(target=_process_accident_clip, daemon=True)
        clip_thread.start()

        # Return target expected output paths immediately for API callers
        for cam_id in range(1, 5):
            saved_files[f"cam_{cam_id}"] = os.path.join(incident_dir, f"cam_{cam_id}.mp4")

        return saved_files

    def stop(self):
        """Stops rolling buffer thread."""
        self.is_running = False
        if self.writer_thread and self.writer_thread.is_alive():
            self.writer_thread.join(timeout=2.0)
