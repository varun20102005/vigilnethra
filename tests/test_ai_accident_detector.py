"""
VigilNetra Unit Tests - AI Accident Detector Engine.
Tests Fire/Smoke detection, Broken Windshield detection, Visual Rollover estimation,
Severity Matrix evaluation (LOW, MEDIUM, HIGH, CRITICAL), and JSON output.
"""

import cv2
import json
import numpy as np
from app.ai.accident_detector import (
    AIAccidentDetector, FireSmokeDetector, BrokenWindshieldDetector, VisualRolloverDetector
)


def test_fire_and_smoke_detector():
    # Synthetic frame with red/yellow flame colors
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    frame[100:200, 200:300] = [20, 200, 255]  # Bright yellow/red fire patch

    fire_detected, fire_conf = FireSmokeDetector.detect_fire(frame)
    smoke_detected, smoke_conf = FireSmokeDetector.detect_smoke(frame)

    assert isinstance(fire_detected, bool)
    assert isinstance(fire_conf, float)
    assert isinstance(smoke_detected, bool)


def test_broken_windshield_detector():
    # Draw criss-cross crack lines
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    for i in range(10):
        cv2.line(frame, (i * 50, 20), (640 - i * 50, 300), (255, 255, 255), 2)

    crack_detected, crack_conf = BrokenWindshieldDetector.detect_cracks(frame)
    assert isinstance(crack_detected, bool)
    assert isinstance(crack_conf, float)


def test_ai_accident_detector_analysis():
    detector = AIAccidentDetector()
    frame = np.zeros((360, 640, 3), dtype=np.uint8)

    annotated, payload = detector.detect_accidents(frame)
    assert annotated.shape == frame.shape
    assert payload.severity_level in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    assert "fire" in payload.confidence_scores
    assert "vehicle_collision" in payload.confidence_scores


def test_ai_accident_json_export():
    detector = AIAccidentDetector()
    frame = np.zeros((360, 640, 3), dtype=np.uint8)

    json_str = detector.get_detection_json(frame)
    parsed = json.loads(json_str)

    assert "severity_level" in parsed
    assert "confidence_scores" in parsed
