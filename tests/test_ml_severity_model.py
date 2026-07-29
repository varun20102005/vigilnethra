"""
VigilNetra Unit Tests - ML Accident Severity Classification Pipeline.
Tests synthetic dataset generation, Random Forest & XGBoost model training,
accuracy evaluation metrics comparison, model serialization, and real-time inference prediction.
"""

import pytest
from app.ai.severity_model import (
    MLModelTrainingPipeline, AccidentSeverityPredictor,
    SyntheticAccidentDatasetGenerator, AccidentFeatureInput, HAS_SKLEARN
)


def test_synthetic_dataset_generator():
    X, y = SyntheticAccidentDatasetGenerator.generate_dataset(num_samples=100)
    assert X.shape == (100, 12)
    assert len(y) == 100
    assert set(y).issubset({0, 1, 2, 3, 4})


def test_ml_model_training_pipeline(tmp_path):
    models_dir = tmp_path / "test_models"
    pipeline = MLModelTrainingPipeline(models_dir=str(models_dir))
    metrics = pipeline.run_pipeline()

    if HAS_SKLEARN:
        assert "random_forest" in metrics
        assert "xgb_classifier" in metrics
        assert metrics["random_forest"]["accuracy"] > 0.85
    else:
        assert metrics["status"] == "SKIPPED"


def test_accident_severity_predictor(tmp_path):
    models_dir = tmp_path / "test_models_inf"
    predictor = AccidentSeverityPredictor(models_dir=str(models_dir), prefer_model="rf")

    # Major crash feature test input
    test_input = AccidentFeatureInput(
        accel_x_g=-6.5,
        accel_y_g=3.2,
        accel_z_g=0.5,
        total_g_force=7.5,
        roll_deg=75.0,
        pitch_deg=20.0,
        speed_kmh=110.0,
        fire_detected=False,
        smoke_detected=True,
        rollover_detected=True,
        windshield_crack_detected=True,
        pedestrian_detected=False
    )

    pred = predictor.predict_severity(test_input)
    assert pred.predicted_severity_class in [3, 4]  # Major or Fatal
    assert pred.predicted_severity_label in ["Major", "Fatal"]
    assert pred.confidence_score > 0.5
    assert len(pred.class_probabilities) == 5
