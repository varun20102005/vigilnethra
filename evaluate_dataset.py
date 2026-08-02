"""
VigilNetra Physical Telematics Dataset Evaluator.

Executes physical (non-statically generated) vehicle datasets and evaluates whether
the trajectory data indicates a DANGER scenario (crash, collision, rollover, severe fatigue)
or a NOT DANGER scenario (normal highway/city cruising).

Usage:
  python evaluate_dataset.py
  python evaluate_dataset.py --file data/datasets/physical_dataset_danger_crash.json
"""

import os
import sys
import glob
import argparse
import logging
from typing import Dict, Any, List

from app.dataset.physical_dataset_loader import PhysicalDatasetLoader, PhysicalDataset, PhysicalDatasetRecord
from app.ai.severity_model import AccidentSeverityPredictor, AccidentFeatureInput

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("VigilNetra.Evaluator")


class PhysicalDatasetEvaluator:
    """Evaluates physical dataset records through VigilNetra AI & Telematics rules."""

    def __init__(self):
        self.predictor = AccidentSeverityPredictor()

    def evaluate(self, dataset: PhysicalDataset) -> Dict[str, Any]:
        max_g = 0.0
        max_speed = 0.0
        max_roll = 0.0
        max_pitch = 0.0
        min_ear = 1.0

        collision_events = 0
        rollover_events = 0
        drowsiness_events = 0
        impact_gpio_hits = 0
        tilt_gpio_hits = 0
        hazards_detected = set()

        frame_evaluations = []

        for rec in dataset.records:
            total_g = rec.total_g_force
            max_g = max(max_g, total_g)
            max_speed = max(max_speed, rec.speed_kmh)
            max_roll = max(max_roll, abs(rec.roll_deg))
            max_pitch = max(max_pitch, abs(rec.pitch_deg))
            min_ear = min(min_ear, rec.ear)

            # Rule checks
            is_collision = (total_g >= 3.5) or rec.impact_gpio_triggered or rec.windshield_crack_detected
            is_rollover = (abs(rec.roll_deg) > 50.0 or abs(rec.pitch_deg) > 50.0) or rec.tilt_gpio_triggered or rec.rollover_detected
            is_drowsy = (rec.ear < 0.15 and rec.speed_kmh > 40.0)

            if rec.impact_gpio_triggered:
                impact_gpio_hits += 1
            if rec.tilt_gpio_triggered:
                tilt_gpio_hits += 1

            if is_collision:
                collision_events += 1
                hazards_detected.add("HIGH_G_IMPACT_COLLISION")
            if is_rollover:
                rollover_events += 1
                hazards_detected.add("VEHICLE_ROLLOVER_FLIP")
            if is_drowsy:
                drowsiness_events += 1
                hazards_detected.add("SEVERE_DRIVER_DROWSINESS")
            if rec.fire_detected:
                hazards_detected.add("ENGINE_BAY_FIRE")
            if rec.smoke_detected:
                hazards_detected.add("CABIN_SMOKE")

            # ML Predictor
            feature_in = AccidentFeatureInput(
                accel_x_g=rec.accel_x_g,
                accel_y_g=rec.accel_y_g,
                accel_z_g=rec.accel_z_g,
                total_g_force=rec.total_g_force,
                roll_deg=rec.roll_deg,
                pitch_deg=rec.pitch_deg,
                speed_kmh=rec.speed_kmh,
                fire_detected=rec.fire_detected,
                smoke_detected=rec.smoke_detected,
                rollover_detected=rec.rollover_detected or is_rollover,
                windshield_crack_detected=rec.windshield_crack_detected,
                pedestrian_detected=rec.pedestrian_detected
            )
            pred_out = self.predictor.predict_severity(feature_in)
            frame_evaluations.append(pred_out.predicted_severity_label)

        # Determine overall verdict: DANGER vs NOT DANGER
        has_danger_condition = (
            collision_events > 0 or
            rollover_events > 0 or
            drowsiness_events > 0 or
            impact_gpio_hits > 0 or
            tilt_gpio_hits > 0 or
            max_g >= 3.5 or
            "Fatal" in frame_evaluations or
            "Major" in frame_evaluations or
            "Moderate" in frame_evaluations
        )

        verdict = "DANGER" if has_danger_condition else "NOT DANGER"

        if "Fatal" in frame_evaluations or collision_events > 0 or impact_gpio_hits > 0:
            severity = "CRITICAL"
        elif "Major" in frame_evaluations or rollover_events > 0 or drowsiness_events > 0:
            severity = "HIGH"
        elif "Moderate" in frame_evaluations:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        return {
            "dataset_name": dataset.dataset_name,
            "source": dataset.source,
            "description": dataset.description,
            "total_records": len(dataset.records),
            "verdict": verdict,
            "severity_level": severity,
            "expected_evaluation": dataset.expected_evaluation,
            "matches_expected": verdict == dataset.expected_evaluation,
            "metrics": {
                "max_g_force": round(max_g, 2),
                "max_speed_kmh": round(max_speed, 1),
                "max_roll_deg": round(max_roll, 1),
                "min_ear": round(min_ear, 2),
                "collision_count": collision_events,
                "rollover_count": rollover_events,
                "drowsiness_count": drowsiness_events,
                "hazards": sorted(list(hazards_detected))
            }
        }


def print_evaluation_report(result: Dict[str, Any]):
    verdict = result["verdict"]

    print("=" * 72)
    print(f"DATASET EVALUATION: {result['dataset_name']}")
    print(f"   Source:      {result['source']}")
    print(f"   Description: {result['description']}")
    print("-" * 72)
    print(f"   VERDICT:             [ {verdict} ]")
    print(f"   SEVERITY LEVEL:      {result['severity_level']}")
    print(f"   EXPECTED EVALUATION: {result['expected_evaluation']}")
    print(f"   MATCHES EXPECTED:    {'[MATCH OK]' if result['matches_expected'] else '[MISMATCH FAIL]'}")
    print("-" * 72)
    print(f"   Peak Impact Force:   {result['metrics']['max_g_force']} G")
    print(f"   Peak Speed:          {result['metrics']['max_speed_kmh']} km/h")
    print(f"   Max Roll Angle:      {result['metrics']['max_roll_deg']} deg")
    print(f"   Min Eye Aspect Ratio:{result['metrics']['min_ear']}")
    print(f"   Hazards Identified:  {', '.join(result['metrics']['hazards']) if result['metrics']['hazards'] else 'None (Safe Driving)'}")
    print("=" * 72 + "\n")


def main():
    parser = argparse.ArgumentParser(description="VigilNetra Physical Dataset Evaluator")
    parser.add_argument("--file", type=str, help="Path to specific physical dataset JSON/CSV file")
    args = parser.parse_args()

    evaluator = PhysicalDatasetEvaluator()

    if args.file:
        files = [args.file]
    else:
        dataset_dir = os.path.join(os.path.dirname(__file__), "data", "datasets")
        files = glob.glob(os.path.join(dataset_dir, "physical_dataset_*.json")) + \
                glob.glob(os.path.join(dataset_dir, "physical_dataset_*.csv"))

    if not files:
        print("No physical datasets found in data/datasets/.")
        sys.exit(1)

    print("\n--- EXECUTING PHYSICAL DATASET EVALUATIONS IN VIGILNETRA ENGINE ---\n")

    passed_count = 0
    total_count = len(files)

    for fpath in files:
        try:
            ds = PhysicalDatasetLoader.load_dataset(fpath)
            res = evaluator.evaluate(ds)
            print_evaluation_report(res)
            if res["matches_expected"]:
                passed_count += 1
        except Exception as e:
            print(f"[ERROR] Processing {fpath}: {e}\n")

    print(f"Summary: {passed_count}/{total_count} datasets successfully matched expected DANGER / NOT DANGER evaluation.\n")


if __name__ == "__main__":
    main()
