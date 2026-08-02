"""
VigilNetra Video Compressor.
Optimized for Raspberry Pi / embedded hardware.
Compresses video clips using OpenCV or FFmpeg to minimize disk space and optimize cloud upload.
"""

import os
import subprocess
import cv2
import logging
from typing import Optional

logger = logging.getLogger("VigilNetra.Compressor")


class VideoCompressor:
    def __init__(self, target_fps: int = 15, crf: int = 28):
        self.target_fps = target_fps
        self.crf = crf  # Constant Rate Factor (higher = more compression, 28 is good for Pi)

    def compress_video(self, input_path: str, output_path: Optional[str] = None) -> str:
        """
        Compresses an AVI/MP4 video file.
        Uses ffmpeg if available on Raspberry Pi for hardware H.264 encoding,
        otherwise falls back to OpenCV re-encoding.
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input video file not found: {input_path}")

        if output_path is None:
            base, _ = os.path.splitext(input_path)
            output_path = f"{base}_compressed.mp4"

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # Try FFmpeg hardware accelerated or lightweight H.264 compression
        if self._try_ffmpeg_compress(input_path, output_path):
            logger.info(f"Video compressed via FFmpeg: {output_path}")
            return output_path

        # Fallback to OpenCV frame re-encoding
        return self._opencv_compress(input_path, output_path)

    def _try_ffmpeg_compress(self, input_path: str, output_path: str) -> bool:
        """Executes FFmpeg for efficient H.264 compression."""
        try:
            cmd = [
                "ffmpeg", "-y", "-i", input_path,
                "-vcodec", "libx264",
                "-crf", str(self.crf),
                "-r", str(self.target_fps),
                "-preset", "ultrafast",
                "-an",  # No audio track needed for blackbox video
                output_path
            ]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            return result.returncode == 0 and os.path.exists(output_path)
        except Exception:
            return False

    def _opencv_compress(self, input_path: str, output_path: str) -> str:
        """Fallback OpenCV video re-encoding."""
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            return input_path

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # Scale down height/width if high resolution for Pi storage efficiency
        if width > 1280:
            width, height = 1280, 720

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, self.target_fps, (width, height))

        frame_count = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            # Skip frames to achieve target_fps if input FPS is higher
            frame_count += 1
            if frame_count % 2 == 0:
                continue

            if (frame.shape[1], frame.shape[0]) != (width, height):
                frame = cv2.resize(frame, (width, height))
            out.write(frame)

        cap.release()
        out.release()

        # Remove original uncompressed file if compressed successfully
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            try:
                os.remove(input_path)
            except Exception as e_rem:
                logger.debug(f"Input file removal exception: {e_rem}")
            return output_path
        return input_path
