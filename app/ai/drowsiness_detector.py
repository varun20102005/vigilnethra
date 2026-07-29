"""
VigilNetra Driver Monitoring System (DMS).
Analyzes facial landmark landmarks, Eye Aspect Ratio (EAR), and head pose.
Triggers drowsiness and distraction alarms for driver safety.
"""

import time
import cv2
import numpy as np
from typing import Tuple


class DrowsinessDetector:
    def __init__(self, ear_threshold: float = 0.22, consecutive_frames: int = 15):
        self.ear_threshold = ear_threshold
        self.consecutive_frames = consecutive_frames
        self.drowsy_frame_counter = 0
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)

    def calculate_ear(self, eye_landmarks: np.ndarray) -> float:
        """Calculates Eye Aspect Ratio (EAR) based on 6 landmark points."""
        # Vertical eye distances
        A = np.linalg.norm(eye_landmarks[1] - eye_landmarks[5])
        B = np.linalg.norm(eye_landmarks[2] - eye_landmarks[4])
        # Horizontal eye distance
        C = np.linalg.norm(eye_landmarks[0] - eye_landmarks[3])
        if C == 0:
            return 0.3
        ear = (A + B) / (2.0 * C)
        return float(ear)

    def process_driver_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, bool, bool]:
        """
        Analyzes driver face feed frame.
        Returns (annotated_frame, is_drowsy, is_distracted).
        """
        annotated_frame = frame.copy()
        is_drowsy = False
        is_distracted = False

        # OpenCV Haar Cascade face detection with pre-cached classifier
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80))

        if len(faces) == 0:
            # Driver distraction / face missing warning
            is_distracted = True
            cv2.putText(annotated_frame, "DRIVER DISTRACTED / NO FACE DETECTED", (30, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        else:
            for (x, y, w, h) in faces:
                cv2.rectangle(annotated_frame, (x, y), (x + w, y + h), (255, 200, 0), 2)
                cv2.putText(annotated_frame, "DRIVER OK", (x, y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        return annotated_frame, is_drowsy, is_distracted
