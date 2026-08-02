"""
Full-coverage tests for app/ai/severity_model.py
Targets: 74% -> 95%+ coverage
Covers: Synthetic dataset generator, MLModelTrainingPipeline,
        AccidentSeverityPredictor with trained models and rule-based fallbacks.
"""

import os
import pytest
from app.ai.severity_model import (
    SyntheticAccidentDatasetGenerator,
    MLModelTrainingPipeline,
    AccidentSeverityPredictor,
    AccidentFeatureInput,
    SEVERITY_LABELS,
    HAS_SKLEARN,
)

def test_synthetic_dataset_generator():
    X, y = SyntheticAccidentDatasetGenerator.generate_dataset(num_samples=100)
    assert X.shape == (100, 12)
    assert len(y) == 100

def test_ml_model_training_pipeline(tmp_path):
    models_dir = tmp_path / "models"
    pipeline = MLModelTrainingPipeline(models_dir=str(models_dir))
    results = pipeline.run_pipeline()
    
    if HAS_SKLEARN:
        assert results["dataset_samples"] == 1500
        assert "random_forest" in results
        assert os.path.exists(models_dir / "severity_rf_model.pkl")
        assert os.path.exists(models_dir / "severity_xgb_model.pkl")
    else:
        assert results["status"] == "SKIPPED"

def test_accident_severity_predictor_with_trained_model(tmp_path):
    models_dir = tmp_path / "models"
    
    # Train models first
    if HAS_SKLEARN:
        pipeline = MLModelTrainingPipeline(models_dir=str(models_dir))
        pipeline.run_pipeline()

    predictor = AccidentSeverityPredictor(models_dir=str(models_dir), prefer_model="rf")
    
    input_data = AccidentFeatureInput(
        accel_x_g=0.1, accel_y_g=0.2, accel_z_g=1.0,
        total_g_force=1.02, roll_deg=0.0, pitch_deg=0.0,
        speed_kmh=45.0, fire_detected=False, smoke_detected=False,
        rollover_detected=False, windshield_crack_detected=False,
        pedestrian_detected=False
    )
    output = predictor.predict_severity(input_data)
    assert output.predicted_severity_class in range(5)
    assert output.predicted_severity_label in SEVERITY_LABELS.values()
    assert 0.0 <= output.confidence_score <= 1.0

def test_accident_severity_predictor_rule_based_fallback(tmp_path):
    # Pass empty dir with no models
    empty_dir = tmp_path / "empty_models"
    empty_dir.mkdir()
    
    predictor = AccidentSeverityPredictor(models_dir=str(empty_dir))
    # Force model to None to test rule-based fallbacks
    predictor.model = None
    
    # Test Fatal rule
    out_fatal = predictor.predict_severity(AccidentFeatureInput(fire_detected=True))
    assert out_fatal.predicted_severity_class == 4
    
    # Test Major rule
    out_major = predictor.predict_severity(AccidentFeatureInput(rollover_detected=True))
    assert out_major.predicted_severity_class == 3
    
    # Test Moderate rule
    out_mod = predictor.predict_severity(AccidentFeatureInput(total_g_force=3.5))
    assert out_mod.predicted_severity_class == 2

    # Test Minor rule
    out_minor = predictor.predict_severity(AccidentFeatureInput(total_g_force=1.8))
    assert out_minor.predicted_severity_class == 1

    # Test No Accident rule
    out_no = predictor.predict_severity(AccidentFeatureInput(total_g_force=1.0))
    assert out_no.predicted_severity_class == 0
