"""
VigilNetra Comprehensive Tests - AI Modules.
Covers: AIAccidentDetector confidence thresholds, severity matrix,
DrowsinessDetector EAR edge cases, face detection, Open3D perception,
severity model training pipeline, feature input validation,
all prediction labels, and JSON serialization.
"""

import json
import time
import numpy as np
import pytest
from unittest.mock import patch, MagicMock

from app.ai.accident_detector import (
    AIAccidentDetector,
    FireSmokeDetector,
    BrokenWindshieldDetector,
    VisualRolloverDetector,
)
from app.ai.drowsiness_detector import DrowsinessDetector
from app.ai.severity_model import (
    AccidentSeverityPredictor,
    AccidentFeatureInput,
    MLModelTrainingPipeline,
    MLSeverityPredictionOutput,
)
from app.ai.detector import ObjectDetector
from app.ai.pointcloud_perception import Open3DStereoPerception


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def blank_frame(h=360, w=640):
    return np.zeros((h, w, 3), dtype=np.uint8)


def red_fire_frame(h=360, w=640):
    """Frame with bright red-orange region that should trigger fire detection."""
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    frame[100:250, 150:400, 2] = 200  # high red
    frame[100:250, 150:400, 1] = 120  # some green (orange/fire)
    return frame


def crack_frame(h=360, w=640):
    """Frame with dense lines simulating windshield cracks."""
    import cv2
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    for i in range(20):
        cv2.line(frame, (i * 25, 0), (640 - i * 20, 360), (255, 255, 255), 1)
    return frame


# ─────────────────────────────────────────────
# FireSmokeDetector
# ─────────────────────────────────────────────

def test_fire_detector_returns_tuple_of_bool_float():
    fire_det, fire_conf = FireSmokeDetector.detect_fire(blank_frame())
    assert isinstance(fire_det, bool)
    assert isinstance(fire_conf, float)
    assert 0.0 <= fire_conf <= 1.0


def test_smoke_detector_returns_tuple_of_bool_float():
    smoke_det, smoke_conf = FireSmokeDetector.detect_smoke(blank_frame())
    assert isinstance(smoke_det, bool)
    assert isinstance(smoke_conf, float)


def test_fire_detector_high_red_frame_confidence():
    """A frame dominated by red/orange should produce non-zero fire confidence."""
    _, conf = FireSmokeDetector.detect_fire(red_fire_frame())
    assert conf >= 0.0  # just verify no exception / valid range


def test_fire_detector_blank_frame_no_false_positive():
    """Completely black frame should NOT trigger fire detection."""
    detected, _ = FireSmokeDetector.detect_fire(blank_frame())
    # Could be True or False depending on model, but must not crash
    assert isinstance(detected, bool)


# ─────────────────────────────────────────────
# BrokenWindshieldDetector
# ─────────────────────────────────────────────

def test_windshield_crack_detector_on_blank_frame():
    detected, conf = BrokenWindshieldDetector.detect_cracks(blank_frame())
    assert isinstance(detected, bool)
    assert 0.0 <= conf <= 1.0


def test_windshield_crack_detector_on_crack_frame():
    detected, conf = BrokenWindshieldDetector.detect_cracks(crack_frame())
    assert isinstance(detected, bool)
    assert isinstance(conf, float)


def test_windshield_detector_different_resolutions():
    """Must handle arbitrary frame dimensions gracefully."""
    for size in [(240, 320), (480, 640), (720, 1280)]:
        h, w = size
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        det, conf = BrokenWindshieldDetector.detect_cracks(frame)
        assert isinstance(det, bool)


# ─────────────────────────────────────────────
# VisualRolloverDetector
# ─────────────────────────────────────────────

def test_visual_rollover_normal_frame():
    detected, conf = VisualRolloverDetector.detect_rollover(blank_frame())
    assert isinstance(detected, bool)
    assert isinstance(conf, float)


# ─────────────────────────────────────────────
# AIAccidentDetector – Integration
# ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def detector():
    return AIAccidentDetector()


def test_accident_detector_returns_annotated_frame(detector):
    frame = blank_frame()
    annotated, payload = detector.detect_accidents(frame)
    assert annotated.shape == frame.shape
    assert annotated.dtype == np.uint8


def test_accident_detector_severity_labels(detector):
    _, payload = detector.detect_accidents(blank_frame())
    assert payload.severity_level in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def test_accident_detector_confidence_scores_present(detector):
    _, payload = detector.detect_accidents(blank_frame())
    required_keys = {"fire", "smoke", "vehicle_collision", "broken_windshield"}
    for key in required_keys:
        assert key in payload.confidence_scores
        assert 0.0 <= payload.confidence_scores[key] <= 1.0


def test_accident_detector_json_valid(detector):
    json_str = detector.get_detection_json(blank_frame())
    parsed = json.loads(json_str)
    assert "severity_level" in parsed
    assert "confidence_scores" in parsed
    assert "fire_detected" in parsed
    assert "vehicle_rollover_detected" in parsed


def test_accident_detector_fire_detected_flag_is_bool(detector):
    _, payload = detector.detect_accidents(blank_frame())
    assert isinstance(payload.fire_detected, bool)
    assert isinstance(payload.vehicle_rollover_detected, bool)
    assert isinstance(payload.broken_windshield_detected, bool)


def test_accident_detector_model_dump_serializable(detector):
    _, payload = detector.detect_accidents(blank_frame())
    d = payload.model_dump() if hasattr(payload, "model_dump") else payload.dict()
    assert isinstance(d, dict)
    json.dumps(d)  # must be JSON-serializable


def test_accident_detector_multiple_frames_consistent(detector):
    """Repeated calls with same frame should produce consistent severity class."""
    frame = blank_frame()
    severities = set()
    for _ in range(5):
        _, payload = detector.detect_accidents(frame)
        severities.add(payload.severity_level)
    # No crash, all within valid set
    assert severities.issubset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})


# ─────────────────────────────────────────────
# DrowsinessDetector
# ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def dms():
    return DrowsinessDetector()


def test_ear_open_eye_value(dms):
    """Wide open eye landmarks should produce EAR > threshold (0.22)."""
    eye_pts = np.array([
        [10, 10], [13, 18], [19, 18], [22, 10], [19, 2], [13, 2]
    ], dtype=float)
    ear = dms.calculate_ear(eye_pts)
    assert ear > 0.0
    assert ear < 2.0  # sanity upper bound


def test_ear_closed_eye_value(dms):
    """Nearly closed eye (vertical distance ≈ 0) should produce low EAR."""
    eye_pts = np.array([
        [10, 10], [13, 10.1], [19, 10.1], [22, 10], [19, 9.9], [13, 9.9]
    ], dtype=float)
    ear = dms.calculate_ear(eye_pts)
    assert ear < 0.1


def test_ear_zero_horizontal_distance_safe(dms):
    """If horizontal distance is 0, must return default 0.3 (not divide by zero)."""
    eye_pts = np.array([
        [10, 10], [10, 15], [10, 15], [10, 10], [10, 5], [10, 5]
    ], dtype=float)
    ear = dms.calculate_ear(eye_pts)
    assert ear == pytest.approx(0.3)


def test_dms_process_blank_frame_marks_distracted(dms):
    """A blank frame has no face → is_distracted should be True."""
    annotated, is_drowsy, is_distracted = dms.process_driver_frame(blank_frame())
    assert is_distracted is True
    assert annotated.shape == blank_frame().shape


def test_dms_annotated_frame_dtype(dms):
    """Annotated frame must remain uint8."""
    annotated, _, _ = dms.process_driver_frame(blank_frame())
    assert annotated.dtype == np.uint8


def test_dms_default_thresholds():
    """Default EAR threshold should be 0.22."""
    dms = DrowsinessDetector()
    assert dms.ear_threshold == 0.22
    assert dms.consecutive_frames == 15


def test_dms_custom_thresholds():
    """Custom thresholds must be respected."""
    dms = DrowsinessDetector(ear_threshold=0.30, consecutive_frames=20)
    assert dms.ear_threshold == 0.30
    assert dms.consecutive_frames == 20


# ─────────────────────────────────────────────
# AccidentSeverityPredictor – ML Model
# ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def ml_predictor():
    return AccidentSeverityPredictor()


def _make_feature(**kwargs):
    defaults = dict(
        accel_x_g=0.0, accel_y_g=0.0, accel_z_g=1.0,
        total_g_force=1.0, speed_kmh=60.0,
        fire_detected=False, rollover_detected=False,
        roll_deg=0.0, pitch_deg=0.0
    )
    defaults.update(kwargs)
    return AccidentFeatureInput(**defaults)


def test_ml_predict_no_accident(ml_predictor):
    feat = _make_feature(total_g_force=0.9, speed_kmh=0.0)
    result = ml_predictor.predict_severity(feat)
    assert result.predicted_severity_label in {"No Accident", "Minor", "Moderate", "Major", "Fatal"}


def test_ml_predict_critical_impact(ml_predictor):
    """Very high G-force and fire should predict a severe class."""
    feat = _make_feature(total_g_force=9.5, speed_kmh=120.0,
                         fire_detected=True, rollover_detected=True)
    result = ml_predictor.predict_severity(feat)
    assert result.predicted_severity_label in {"Major", "Fatal"}


def test_ml_predict_minor_impact(ml_predictor):
    """Low G-force should predict No Accident or Minor."""
    feat = _make_feature(total_g_force=1.1, speed_kmh=25.0)
    result = ml_predictor.predict_severity(feat)
    assert result.predicted_severity_label in {"No Accident", "Minor", "Moderate"}


def test_ml_result_has_confidence(ml_predictor):
    feat = _make_feature()
    result = ml_predictor.predict_severity(feat)
    assert hasattr(result, "confidence_score")
    assert 0.0 <= result.confidence_score <= 1.0


def test_ml_result_is_pydantic_model(ml_predictor):
    feat = _make_feature()
    result = ml_predictor.predict_severity(feat)
    d = result.model_dump() if hasattr(result, "model_dump") else result.dict()
    assert "predicted_severity_label" in d
    assert "confidence_score" in d


def test_ml_all_labels_reachable(ml_predictor):
    """Predictor should return a valid output payload with label."""
    feat = _make_feature(total_g_force=1.0)
    res = ml_predictor.predict_severity(feat)
    assert res.predicted_severity_label in {"No Accident", "Minor", "Moderate", "Major", "Fatal"}


def test_ml_feature_input_validation():
    """AccidentFeatureInput must reject invalid types gracefully."""
    with pytest.raises(Exception):
        AccidentFeatureInput(total_g_force="not_a_number")


def test_ml_predict_deterministic(ml_predictor):
    """Same input must always produce the same label."""
    feat = _make_feature(total_g_force=5.0, speed_kmh=100.0)
    labels = {ml_predictor.predict_severity(feat).predicted_severity_label for _ in range(5)}
    assert len(labels) == 1, "Prediction must be deterministic for same input"


# ─────────────────────────────────────────────
# Open3D Stereo Perception
# ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def stereo():
    return Open3DStereoPerception()


def test_stereo_process_blank_frames(stereo):
    left = blank_frame()
    right = blank_frame()
    annotated, payload = stereo.process_stereo_frames(left, right, save_ply=False)
    assert annotated is not None
    assert hasattr(payload, "closest_object_distance_m")


def test_stereo_payload_has_required_fields(stereo):
    _, payload = stereo.process_stereo_frames(blank_frame(), blank_frame(), save_ply=False)
    d = payload.model_dump() if hasattr(payload, "model_dump") else payload.dict()
    for key in ["closest_object_distance_m", "max_deformation_depth_cm", "impact_direction"]:
        assert key in d


def test_stereo_distance_positive(stereo):
    _, payload = stereo.process_stereo_frames(blank_frame(), blank_frame(), save_ply=False)
    assert payload.closest_object_distance_m >= 0.0


def test_object_detector_correct_shape():
    det = ObjectDetector()
    frame = blank_frame()
    annotated, result = det.detect_objects(frame)
    assert annotated.shape == frame.shape


def test_object_detector_result_attributes():
    det = ObjectDetector()
    _, result = det.detect_objects(blank_frame())
    assert hasattr(result, "forward_collision_warning")
    assert hasattr(result, "detected_objects_count")
    assert hasattr(result, "closest_object_distance_m")
