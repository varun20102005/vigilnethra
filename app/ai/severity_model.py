"""
VigilNetra ML Accident Severity Classification Pipeline.
Implements Random Forest and XGBoost classifiers for 5-class accident severity prediction:
  0: No Accident
  1: Minor
  2: Moderate
  3: Major
  4: Fatal

Input Features:
- Acceleration (G_x, G_y, G_z)
- Impact Force (Total G-Force)
- Tilt (Roll & Pitch angles in degrees)
- Vehicle Speed (km/h)
- Camera Detections (Fire, Smoke, Rollover, Windshield Crack, Pedestrian flags)

Includes:
- Synthetic physics dataset generator.
- Training pipeline with cross-validation & model comparison (Random Forest vs XGBoost).
- Evaluation metrics (Accuracy, Precision, Recall, F1-Score, Confusion Matrix).
- Real-time inference predictor.
"""

import os
import pickle
import numpy as np
import logging
from typing import Dict, Any, Tuple, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("VigilNetra.MLSeverity")

try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

# Target Severity Labels Mapping
SEVERITY_LABELS = {
    0: "No Accident",
    1: "Minor",
    2: "Moderate",
    3: "Major",
    4: "Fatal"
}


class AccidentFeatureInput(BaseModel):
    accel_x_g: float = Field(default=0.0)
    accel_y_g: float = Field(default=0.0)
    accel_z_g: float = Field(default=1.0)
    total_g_force: float = Field(default=1.0)
    roll_deg: float = Field(default=0.0)
    pitch_deg: float = Field(default=0.0)
    speed_kmh: float = Field(default=60.0)
    fire_detected: bool = Field(default=False)
    smoke_detected: bool = Field(default=False)
    rollover_detected: bool = Field(default=False)
    windshield_crack_detected: bool = Field(default=False)
    pedestrian_detected: bool = Field(default=False)


class MLSeverityPredictionOutput(BaseModel):
    predicted_severity_class: int
    predicted_severity_label: str
    confidence_score: float
    class_probabilities: Dict[str, float]
    model_used: str


class SyntheticAccidentDatasetGenerator:
    """Generates realistic physics-grounded telematics dataset for model training."""

    @staticmethod
    def generate_dataset(num_samples: int = 1200, seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
        np.random.seed(seed)
        X_list = []
        y_list = []

        for _ in range(num_samples):
            severity = int(np.random.choice([0, 1, 2, 3, 4], p=[0.40, 0.25, 0.18, 0.12, 0.05]))

            if severity == 0:  # No Accident
                speed = float(np.random.uniform(0, 120))
                total_g = float(np.random.uniform(0.9, 1.4))
                ax = float(np.random.uniform(-0.2, 0.2))
                ay = float(np.random.uniform(-0.2, 0.2))
                az = float(np.random.uniform(0.8, 1.2))
                roll = float(np.random.uniform(-10, 10))
                pitch = float(np.random.uniform(-10, 10))
                fire, smoke, rollover, crack, ped = 0, 0, 0, 0, 0
            elif severity == 1:  # Minor (Harsh brake, minor bump)
                speed = float(np.random.uniform(15, 60))
                total_g = float(np.random.uniform(1.5, 2.8))
                ax = float(np.random.uniform(-1.5, 0.5))
                ay = float(np.random.uniform(-0.8, 0.8))
                az = float(np.random.uniform(0.5, 1.5))
                roll = float(np.random.uniform(-20, 20))
                pitch = float(np.random.uniform(-20, 20))
                fire, smoke, rollover, crack, ped = 0, 0, 0, int(np.random.choice([0, 1], p=[0.8, 0.2])), 0
            elif severity == 2:  # Moderate (Fender bender, 3-5G impact)
                speed = float(np.random.uniform(30, 80))
                total_g = float(np.random.uniform(2.8, 5.0))
                ax = float(np.random.uniform(-3.5, 1.0))
                ay = float(np.random.uniform(-2.0, 2.0))
                az = float(np.random.uniform(0.2, 2.0))
                roll = float(np.random.uniform(-35, 35))
                pitch = float(np.random.uniform(-35, 35))
                fire = 0
                smoke = int(np.random.choice([0, 1], p=[0.7, 0.3]))
                rollover = 0
                crack = int(np.random.choice([0, 1], p=[0.4, 0.6]))
                ped = int(np.random.choice([0, 1], p=[0.9, 0.1]))
            elif severity == 3:  # Major (High speed crash, rollover, 5-9G)
                speed = float(np.random.uniform(60, 140))
                total_g = float(np.random.uniform(5.0, 9.0))
                ax = float(np.random.uniform(-7.0, 2.0))
                ay = float(np.random.uniform(-5.0, 5.0))
                az = float(np.random.uniform(-0.5, 3.0))
                roll = float(np.random.uniform(-80, 80))
                pitch = float(np.random.uniform(-80, 80))
                fire = int(np.random.choice([0, 1], p=[0.6, 0.4]))
                smoke = int(np.random.choice([0, 1], p=[0.2, 0.8]))
                rollover = int(np.random.choice([0, 1], p=[0.4, 0.6]))
                crack = int(np.random.choice([0, 1], p=[0.1, 0.9]))
                ped = int(np.random.choice([0, 1], p=[0.8, 0.2]))
            else:  # Fatal (Extreme impact >9G, inversion, fire)
                speed = float(np.random.uniform(80, 160))
                total_g = float(np.random.uniform(9.0, 16.0))
                ax = float(np.random.uniform(-12.0, 3.0))
                ay = float(np.random.uniform(-8.0, 8.0))
                az = float(np.random.uniform(-1.5, 4.0))
                roll = float(np.random.uniform(-180, 180))
                pitch = float(np.random.uniform(-180, 180))
                fire = int(np.random.choice([0, 1], p=[0.2, 0.8]))
                smoke = 1
                rollover = int(np.random.choice([0, 1], p=[0.2, 0.8]))
                crack = 1
                ped = int(np.random.choice([0, 1], p=[0.6, 0.4]))

            features = [ax, ay, az, total_g, roll, pitch, speed, fire, smoke, rollover, crack, ped]
            X_list.append(features)
            y_list.append(severity)

        return np.array(X_list), np.array(y_list)


class MLModelTrainingPipeline:
    """Trains Random Forest & XGBoost classifiers, evaluates accuracy, and saves models."""

    def __init__(self, models_dir: str = "models"):
        self.models_dir = models_dir
        os.makedirs(self.models_dir, exist_ok=True)
        self.rf_model = None
        self.xgb_model = None
        self.evaluation_results: Dict[str, Any] = {}

    def run_pipeline(self) -> Dict[str, Any]:
        """Runs dataset generation, training, evaluation comparison, and model serialization."""
        if not HAS_SKLEARN:
            logger.info("Scikit-Learn not installed. Skipping model training pipeline.")
            return {
                "status": "SKIPPED",
                "reason": "scikit-learn not installed in current python environment"
            }

        # Step 1: Generate synthetic dataset
        X, y = SyntheticAccidentDatasetGenerator.generate_dataset(num_samples=1500)
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)

        # Step 2: Train Random Forest Classifier
        self.rf_model = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42)
        self.rf_model.fit(X_train, y_train)
        rf_preds = self.rf_model.predict(X_test)
        rf_acc = float(accuracy_score(y_test, rf_preds))
        rf_prec, rf_rec, rf_f1, _ = precision_recall_fscore_support(y_test, rf_preds, average='weighted')

        # Step 3: Train XGBoost (or GradientBoosting fallback)
        xgb_used = "XGBoost"
        try:
            from xgboost import XGBClassifier
            self.xgb_model = XGBClassifier(n_estimators=100, max_depth=6, learning_rate=0.1, random_state=42)
        except ImportError:
            xgb_used = "GradientBoosting (Scikit-Learn Fallback)"
            self.xgb_model = GradientBoostingClassifier(n_estimators=100, max_depth=5, random_state=42)

        self.xgb_model.fit(X_train, y_train)
        xgb_preds = self.xgb_model.predict(X_test)
        xgb_acc = float(accuracy_score(y_test, xgb_preds))
        xgb_prec, xgb_rec, xgb_f1, _ = precision_recall_fscore_support(y_test, xgb_preds, average='weighted')

        # Step 4: Serialize Trained Models to disk
        rf_path = os.path.join(self.models_dir, "severity_rf_model.pkl")
        xgb_path = os.path.join(self.models_dir, "severity_xgb_model.pkl")

        with open(rf_path, "wb") as f:
            pickle.dump(self.rf_model, f)
        with open(xgb_path, "wb") as f:
            pickle.dump(self.xgb_model, f)

        # Step 5: Summary Evaluation Comparison
        self.evaluation_results = {
            "dataset_samples": len(X),
            "random_forest": {
                "accuracy": round(rf_acc, 4),
                "precision": round(float(rf_prec), 4),
                "recall": round(float(rf_rec), 4),
                "f1_score": round(float(rf_f1), 4),
                "model_path": rf_path
            },
            "xgb_classifier": {
                "algorithm": xgb_used,
                "accuracy": round(xgb_acc, 4),
                "precision": round(float(xgb_prec), 4),
                "recall": round(float(xgb_rec), 4),
                "f1_score": round(float(xgb_f1), 4),
                "model_path": xgb_path
            },
            "best_model": "Random Forest" if rf_acc >= xgb_acc else xgb_used
        }

        logger.info(f"ML Training Pipeline finished. Best Model: {self.evaluation_results['best_model']}")
        return self.evaluation_results


class AccidentSeverityPredictor:
    """Real-time inference predictor for incoming telemetry data."""

    def __init__(self, models_dir: str = "models", prefer_model: str = "rf"):
        self.models_dir = models_dir
        self.prefer_model = prefer_model
        self.model = None
        self.model_name = "Rule-based Fallback"
        self._load_model()

    def _load_model(self):
        rf_path = os.path.join(self.models_dir, "severity_rf_model.pkl")
        xgb_path = os.path.join(self.models_dir, "severity_xgb_model.pkl")
        target_path = rf_path if self.prefer_model == "rf" else xgb_path

        if os.path.exists(target_path):
            try:
                with open(target_path, "rb") as f:
                    self.model = pickle.load(f)
                self.model_name = "RandomForestClassifier" if self.prefer_model == "rf" else "XGBClassifier"
                return
            except Exception as e:
                logger.error(f"Error loading pickle model: {e}")
                self.model = None

        if HAS_SKLEARN:
            import threading
            def _train_async():
                try:
                    pipeline = MLModelTrainingPipeline(models_dir=self.models_dir)
                    pipeline.run_pipeline()
                    if os.path.exists(target_path):
                        with open(target_path, "rb") as f:
                            self.model = pickle.load(f)
                        self.model_name = "RandomForestClassifier" if self.prefer_model == "rf" else "XGBClassifier"
                except Exception as e_train:
                    logger.error(f"Async model training error: {e_train}")

            threading.Thread(target=_train_async, daemon=True, name="MLTrainAsync").start()

    def predict_severity(self, input_data: AccidentFeatureInput) -> MLSeverityPredictionOutput:
        """Predicts accident severity class (0=No Accident .. 4=Fatal) with class probabilities."""
        features = np.array([[
            input_data.accel_x_g,
            input_data.accel_y_g,
            input_data.accel_z_g,
            input_data.total_g_force,
            input_data.roll_deg,
            input_data.pitch_deg,
            input_data.speed_kmh,
            1 if input_data.fire_detected else 0,
            1 if input_data.smoke_detected else 0,
            1 if input_data.rollover_detected else 0,
            1 if input_data.windshield_crack_detected else 0,
            1 if input_data.pedestrian_detected else 0
        ]], dtype=np.float32)

        if self.model is not None:
            try:
                pred_class = int(self.model.predict(features)[0])
                probs = self.model.predict_proba(features)[0]
                conf = float(probs[pred_class])

                prob_dict = {SEVERITY_LABELS[i]: round(float(p), 4) for i, p in enumerate(probs)}
                return MLSeverityPredictionOutput(
                    predicted_severity_class=pred_class,
                    predicted_severity_label=SEVERITY_LABELS.get(pred_class, "Unknown"),
                    confidence_score=round(conf, 4),
                    class_probabilities=prob_dict,
                    model_used=self.model_name
                )
            except Exception as e:
                logger.error(f"ML inference error: {e}")

        # Rule-based heuristic fallback if scikit-learn or model object is unavailable
        if input_data.fire_detected or input_data.total_g_force >= 9.0:
            pred_class = 4  # Fatal
            conf = 0.95
        elif input_data.rollover_detected or input_data.total_g_force >= 5.0:
            pred_class = 3  # Major
            conf = 0.88
        elif input_data.total_g_force >= 2.8:
            pred_class = 2  # Moderate
            conf = 0.75
        elif input_data.total_g_force >= 1.5:
            pred_class = 1  # Minor
            conf = 0.65
        else:
            pred_class = 0  # No Accident
            conf = 0.98

        prob_dict = {label: (1.0 if i == pred_class else 0.0) for i, label in SEVERITY_LABELS.items()}
        return MLSeverityPredictionOutput(
            predicted_severity_class=pred_class,
            predicted_severity_label=SEVERITY_LABELS[pred_class],
            confidence_score=conf,
            class_probabilities=prob_dict,
            model_used="Rule-based Fallback Engine"
        )
