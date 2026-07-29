"""
VigilNetra Unit Tests - AI Perception Modules.
"""

import numpy as np
from app.ai.detector import ObjectDetector
from app.ai.drowsiness_detector import DrowsinessDetector
from app.ai.pointcloud_perception import PointCloudPerception


def test_object_detector_synthetic_frame():
    detector = ObjectDetector()
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    annotated, result = detector.detect_objects(frame)
    assert annotated.shape == frame.shape
    assert hasattr(result, "forward_collision_warning")


def test_drowsiness_detector_ear():
    dms = DrowsinessDetector()
    eye_pts = np.array([
        [10, 10], [12, 15], [18, 15], [20, 10], [18, 5], [12, 5]
    ])
    ear = dms.calculate_ear(eye_pts)
    assert ear > 0.0


def test_pointcloud_perception():
    pcd_mod = PointCloudPerception()
    summary = pcd_mod.process_point_cloud()
    assert "total_points" in summary
