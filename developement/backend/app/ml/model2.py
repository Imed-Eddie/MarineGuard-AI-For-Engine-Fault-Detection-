"""Stage 2 weighted-distance fault profiles exported from ``modele_2_.ipynb``.

The saved profile for each load is built from chronological, purged 20-row median windows.
At runtime the app has one sensor snapshot, which is imputed/scaled and compared with those
profiles using the notebook's weighted Euclidean distance. This single-snapshot adaptation is
an estimate; the notebook's window-level scores do not establish its real-world accuracy.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..features import feature_names as schema_feature_names, model1_feature_names
from .base import FaultClassifier, FaultResult

logger = logging.getLogger(__name__)

PROVIDER = "model2:modele_2_weighted_distance_profiles"
LOADS = (40, 60, 75, 85)
ENGINEERED_FEATURES = (
    "Cylinder3_Exhaust_Temp_Imbalance",
    "Cylinder3_Pressure_Imbalance",
    "Cylinder3_Indicated_Work_Imbalance",
    "Cylinder3_Effective_Work_Imbalance",
)
ENGINEERING_INPUTS = {
    ENGINEERED_FEATURES[0]: ("No.3 Exh.Gas Temp.", "No.1 Exh.Gas Temp.", "No.2 Exh.Gas Temp."),
    ENGINEERED_FEATURES[1]: (
        "Max. In-Cylinder Press. No.3",
        "Max. In-Cylinder Press. No.1",
        "Max. In-Cylinder Press. No.2",
    ),
    ENGINEERED_FEATURES[2]: ("Indicated Work No.3", "Indicated Work No.1", "Indicated Work No.2"),
    ENGINEERED_FEATURES[3]: ("Effective Work No.3", "Effective Work No.1", "Effective Work No.2"),
}
ESTIMATE_MESSAGE = (
    "Experimental nearest-profile estimate from Model 2. The model was trained on 20-reading windows; "
    "this diagnosis contains one reading, so its result is not validated for real-world use."
)


class Model2ArtifactError(ValueError):
    """Raised when the Model 2 profile artifact does not match this adapter."""


class Model2FaultClassifier(FaultClassifier):
    """Nearest weighted-distance profile classifier, with one profile set per load."""

    name = PROVIDER

    def __init__(self, artifact_path: Path):
        self._artifact_path = artifact_path
        self._models: dict[int, dict[str, Any]] = {}
        self._sensor_features: list[str] = []
        self._feature_names: list[str] = []
        self._error: str | None = None
        self._version = "unknown"
        if not artifact_path.exists():
            self._error = (
                "Model 2 artifact not found. Generate ml/artifacts/model2/modele_2_profile_bundle.joblib "
                "with ml/training/export_model2_profile_bundle.py."
            )
            logger.warning("Model 2 artifact missing at %s", artifact_path)

    def _load(self) -> None:
        if self._models or self._error is not None:
            return
        try:
            import joblib

            artifact = joblib.load(self._artifact_path)
            self._read(artifact)
        except Exception as exc:  # noqa: BLE001 - report a failed artifact as model status
            logger.exception("Failed to load Model 2 artifact")
            self._error = f"Model 2 artifact could not be loaded: {exc}"

    def _read(self, artifact: Any) -> None:
        required = {
            "version", "sensor_features", "feature_names", "engineered_features",
            "model1_required_features", "models", "load_bins", "window_size",
        }
        if not isinstance(artifact, dict) or not required.issubset(artifact):
            raise Model2ArtifactError(f"artifact must contain {sorted(required)}")

        sensors = [str(name) for name in artifact["sensor_features"]]
        names = [str(name) for name in artifact["feature_names"]]
        if set(sensors) != set(schema_feature_names()) or len(sensors) != len(schema_feature_names()):
            raise Model2ArtifactError("sensor_features do not match the app sensor schema")
        if tuple(names) != tuple([*sensors, *ENGINEERED_FEATURES]):
            raise Model2ArtifactError("feature_names are not in the expected sensor/engineered order")
        if tuple(artifact["engineered_features"]) != ENGINEERED_FEATURES:
            raise Model2ArtifactError("engineered feature list does not match the notebook")
        if set(artifact["model1_required_features"]) != set(model1_feature_names()):
            raise Model2ArtifactError("Model 1 required features do not match the app input schema")
        if tuple(int(load) for load in artifact["load_bins"]) != LOADS:
            raise Model2ArtifactError(f"load_bins must be {list(LOADS)}")

        models = artifact["models"]
        missing = [load for load in LOADS if load not in models]
        if missing:
            raise Model2ArtifactError(f"artifact has no Model 2 profile for load(s) {missing}")

        checked: dict[int, dict[str, Any]] = {}
        for load in LOADS:
            model = models[load]
            if not isinstance(model, dict) or not {
                "imputer", "scaler", "reference_profiles", "feature_weights", "classes",
            }.issubset(model):
                raise Model2ArtifactError(f"models[{load}] is missing profile or preprocessing data")
            classes = [str(name) for name in model["classes"]]
            profiles = {str(name): np.asarray(profile, dtype=float) for name, profile in model["reference_profiles"].items()}
            weights = np.asarray(model["feature_weights"], dtype=float)
            if not classes or set(classes) != set(profiles):
                raise Model2ArtifactError(f"models[{load}] classes do not match its profiles")
            if weights.shape != (len(names),) or not np.isfinite(weights).all() or (weights <= 0).any():
                raise Model2ArtifactError(f"models[{load}] feature weights have an invalid shape or value")
            if any(profile.shape != (len(names),) or not np.isfinite(profile).all() for profile in profiles.values()):
                raise Model2ArtifactError(f"models[{load}] contains an invalid reference profile")
            if getattr(model["imputer"], "n_features_in_", None) != len(names):
                raise Model2ArtifactError(f"models[{load}] imputer has the wrong feature count")
            if getattr(model["scaler"], "n_features_in_", None) != len(names):
                raise Model2ArtifactError(f"models[{load}] scaler has the wrong feature count")
            checked[load] = {**model, "classes": classes, "reference_profiles": profiles, "feature_weights": weights}

        self._sensor_features = sensors
        self._feature_names = names
        self._models = checked
        self._version = str(artifact["version"])

    def describe(self) -> dict:
        self._load()
        base = {"name": "Weighted-distance fault profiles", "provider": PROVIDER, "loads": list(LOADS)}
        if self._error is not None:
            return {**base, "status": "unavailable", "message": self._error}
        class_counts = ", ".join(
            f"{load}%: {len(self._models[load]['classes'])} classes" for load in LOADS
        )
        test_scores = ", ".join(
            f"{load}% {self._models[load]['test']['balanced_accuracy']:.3f}"
            for load in LOADS
        )
        return {
            **base,
            "status": "available",
            "message": (
                f"Model 2 ({self._version}) is loaded for loads {list(LOADS)}. "
                f"Fault classes by load: {class_counts}. Window-level test balanced accuracy by load: {test_scores}. "
                "This chronological within-scenario test does not validate the one-reading web adaptation."
            ),
        }

    def classify(self, sensors: dict[str, float], load_bin: int) -> FaultResult:
        self._load()
        if self._error is not None:
            return FaultResult(status="unavailable", message=self._error)
        if load_bin not in self._models:
            return FaultResult(status="unavailable", message=f"Model 2 has no profile for load {load_bin}.")

        absent = [name for name in model1_feature_names() if name not in sensors]
        if absent:
            return FaultResult(status="error", message=f"Model 2 requires Model 1 sensor inputs: {', '.join(absent)}")

        try:
            row = {name: float(sensors[name]) if name in sensors else np.nan for name in self._sensor_features}
            for name, (c3, c1, c2) in ENGINEERING_INPUTS.items():
                row[name] = row[c3] - (row[c1] + row[c2]) / 2.0
            frame = pd.DataFrame([[row[name] for name in self._feature_names]], columns=self._feature_names)
            raw = frame.to_numpy(dtype=float)
            if np.isinf(raw).any():
                return FaultResult(status="error", message="Model 2 received a non-finite sensor value.")

            model = self._models[load_bin]
            prepared = model["imputer"].transform(raw)
            prepared = model["scaler"].transform(prepared)
            profiles: dict[str, np.ndarray] = model["reference_profiles"]
            weights: np.ndarray = model["feature_weights"]
            distances = {
                name: math.sqrt(float(np.sum(weights * np.square(prepared[0] - profile)) / weights.sum()))
                for name, profile in profiles.items()
            }
            fault = min(distances, key=distances.get)
            return FaultResult(status="ok", message=ESTIMATE_MESSAGE, fault_type=fault)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Model 2 inference failed")
            return FaultResult(status="error", message=f"Model 2 inference failed: {exc}")
