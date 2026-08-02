"""
VigilNetra Unit Tests - Physical Dataset Evaluation.
Tests loading physical JSON and CSV datasets, Sensor Fusion playback,
and DANGER vs NOT DANGER evaluation results.
"""

import os
import pytest
from app.dataset.physical_dataset_loader import PhysicalDatasetLoader
from app.sensor.fusion import SensorFusionEngine
from evaluate_dataset import PhysicalDatasetEvaluator


def test_load_physical_crash_danger_json():
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_crash.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    assert dataset.dataset_name == "physical_dataset_danger_crash"
    assert dataset.expected_evaluation == "DANGER"
    assert len(dataset.records) > 0


def test_load_physical_crash_danger_csv():
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_crash.csv")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    assert dataset.expected_evaluation == "DANGER"
    assert len(dataset.records) > 0


def test_evaluator_danger_crash():
    evaluator = PhysicalDatasetEvaluator()
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_crash.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    result = evaluator.evaluate(dataset)

    assert result["verdict"] == "DANGER"
    assert result["severity_level"] in ["CRITICAL", "HIGH"]
    assert result["matches_expected"] is True
    assert result["metrics"]["max_g_force"] > 3.5


def test_evaluator_danger_rollover():
    evaluator = PhysicalDatasetEvaluator()
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_rollover.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    result = evaluator.evaluate(dataset)

    assert result["verdict"] == "DANGER"
    assert result["matches_expected"] is True
    assert result["metrics"]["max_roll_deg"] > 50.0


def test_evaluator_danger_drowsiness():
    evaluator = PhysicalDatasetEvaluator()
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_drowsiness.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    result = evaluator.evaluate(dataset)

    assert result["verdict"] == "DANGER"
    assert result["matches_expected"] is True
    assert result["metrics"]["min_ear"] < 0.15


def test_evaluator_normal_highway():
    evaluator = PhysicalDatasetEvaluator()
    fpath = os.path.join("data", "datasets", "physical_dataset_normal_highway.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    result = evaluator.evaluate(dataset)

    assert result["verdict"] == "NOT DANGER"
    assert result["severity_level"] == "LOW"
    assert result["matches_expected"] is True


def test_evaluator_normal_city():
    evaluator = PhysicalDatasetEvaluator()
    fpath = os.path.join("data", "datasets", "physical_dataset_normal_city.json")
    dataset = PhysicalDatasetLoader.load_dataset(fpath)
    result = evaluator.evaluate(dataset)

    assert result["verdict"] == "NOT DANGER"
    assert result["severity_level"] == "LOW"
    assert result["matches_expected"] is True


def test_sensor_fusion_play_physical_dataset():
    engine = SensorFusionEngine(simulation_mode=True)
    fpath = os.path.join("data", "datasets", "physical_dataset_danger_crash.json")
    telemetry = engine.play_physical_dataset(fpath)

    assert "total_g_force" in telemetry
    assert telemetry["event_collision"] is True
