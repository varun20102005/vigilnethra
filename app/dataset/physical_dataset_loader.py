"""
VigilNetra Physical Dataset Loader.
Loads, parses, and validates physical vehicle telematics datasets from JSON and CSV files.
"""

import os
import json
import csv
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("VigilNetra.PhysicalDataset")


class PhysicalDatasetRecord(BaseModel):
    timestamp: float = Field(default=0.0)
    accel_x_g: float = Field(default=0.0)
    accel_y_g: float = Field(default=0.0)
    accel_z_g: float = Field(default=1.0)
    total_g_force: float = Field(default=1.0)
    gyro_x_dps: float = Field(default=0.0)
    gyro_y_dps: float = Field(default=0.0)
    gyro_z_dps: float = Field(default=0.0)
    roll_deg: float = Field(default=0.0)
    pitch_deg: float = Field(default=0.0)
    speed_kmh: float = Field(default=0.0)
    rpm: float = Field(default=0.0)
    coolant_temp: float = Field(default=90.0)
    ear: float = Field(default=0.30, description="Eye Aspect Ratio for DMS")
    impact_gpio_triggered: bool = Field(default=False)
    tilt_gpio_triggered: bool = Field(default=False)
    fire_detected: bool = Field(default=False)
    smoke_detected: bool = Field(default=False)
    rollover_detected: bool = Field(default=False)
    windshield_crack_detected: bool = Field(default=False)
    pedestrian_detected: bool = Field(default=False)


class PhysicalDataset(BaseModel):
    dataset_name: str
    source: str
    description: str
    expected_evaluation: str  # DANGER or NOT DANGER
    expected_severity: str    # CRITICAL, HIGH, MEDIUM, LOW
    records: List[PhysicalDatasetRecord]


class PhysicalDatasetLoader:
    """Parser and loader utility for physical (non-statically generated) dataset files."""

    @staticmethod
    def load_dataset(file_path: str) -> PhysicalDataset:
        """Loads physical dataset from JSON or CSV file path."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Physical dataset file not found: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".json":
            return PhysicalDatasetLoader._load_json(file_path)
        elif ext == ".csv":
            return PhysicalDatasetLoader._load_csv(file_path)
        else:
            raise ValueError(f"Unsupported dataset format '{ext}'. Must be .json or .csv")

    @staticmethod
    def _load_json(file_path: str) -> PhysicalDataset:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = [PhysicalDatasetRecord(**rec) for rec in data.get("records", [])]
        return PhysicalDataset(
            dataset_name=data.get("dataset_name", os.path.basename(file_path)),
            source=data.get("source", "Physical Hardware Log"),
            description=data.get("description", "Physical Telematics File"),
            expected_evaluation=data.get("expected_evaluation", "UNKNOWN"),
            expected_severity=data.get("expected_severity", "UNKNOWN"),
            records=records
        )

    @staticmethod
    def _load_csv(file_path: str) -> PhysicalDataset:
        filename = os.path.basename(file_path)
        is_danger = "danger" in filename.lower()
        records: List[PhysicalDatasetRecord] = []

        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rec = PhysicalDatasetRecord(
                    timestamp=float(row.get("timestamp", 0.0)),
                    accel_x_g=float(row.get("accel_x_g", 0.0)),
                    accel_y_g=float(row.get("accel_y_g", 0.0)),
                    accel_z_g=float(row.get("accel_z_g", 1.0)),
                    total_g_force=float(row.get("total_g_force", 1.0)),
                    gyro_x_dps=float(row.get("gyro_x_dps", 0.0)),
                    gyro_y_dps=float(row.get("gyro_y_dps", 0.0)),
                    gyro_z_dps=float(row.get("gyro_z_dps", 0.0)),
                    roll_deg=float(row.get("roll_deg", 0.0)),
                    pitch_deg=float(row.get("pitch_deg", 0.0)),
                    speed_kmh=float(row.get("speed_kmh", 0.0)),
                    rpm=float(row.get("rpm", 0.0)),
                    coolant_temp=float(row.get("coolant_temp", 90.0)),
                    ear=float(row.get("ear", 0.30)),
                    impact_gpio_triggered=str(row.get("impact_gpio_triggered", "false")).lower() == "true",
                    tilt_gpio_triggered=str(row.get("tilt_gpio_triggered", "false")).lower() == "true",
                    fire_detected=str(row.get("fire_detected", "false")).lower() == "true",
                    smoke_detected=str(row.get("smoke_detected", "false")).lower() == "true",
                    rollover_detected=str(row.get("rollover_detected", "false")).lower() == "true",
                    windshield_crack_detected=str(row.get("windshield_crack_detected", "false")).lower() == "true",
                    pedestrian_detected=str(row.get("pedestrian_detected", "false")).lower() == "true"
                )
                records.append(rec)

        return PhysicalDataset(
            dataset_name=os.path.splitext(filename)[0],
            source="Physical Hardware CSV Export",
            description=f"CSV physical dataset parsed from {filename}",
            expected_evaluation="DANGER" if is_danger else "NOT DANGER",
            expected_severity="CRITICAL" if is_danger else "LOW",
            records=records
        )
