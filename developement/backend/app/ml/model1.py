"""Stage 1 adapter for the shipped per-load anomaly models.

Only the sensor features are model inputs. `scenario` and `label` are never passed to the model.
This code never trains or writes a model. joblib files are pickles: load only trusted local paths.
Scores and thresholds stay inside this module; they are not returned to the UI.
"""

from __future__ import annotations

import logging
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

from ..features import feature_names as schema_feature_names
from .base import AnomalyDetector, AnomalyResult

logger = logging.getLogger(__name__)

PRODUCTION_PROVIDER = "model1:marine_engine_final_models"
LOADS = (40, 60, 75, 85)


class Model1ArtifactError(ValueError):
    """Raised when an artifact does not have the structure this app expects."""


def _read_bundle(path: Path) -> tuple[dict, list[str]]:
    """Load a joblib bundle and check its feature list against the app schema."""
    import joblib

    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or not {"features", "models", "loads"}.issubset(bundle):
        raise Model1ArtifactError("artifact must be marine_engine_final_models.joblib with 'features', 'models', and 'loads'")
    names = [str(n) for n in bundle["features"]]
    if not names or len(set(names)) != len(names):
        raise Model1ArtifactError("'features' must be a non-empty list without duplicates")
    unknown = sorted(set(names) - set(schema_feature_names()))
    if unknown:
        raise Model1ArtifactError(f"artifact uses features that are not in the sensor schema: {unknown}")
    return bundle, names


def _feature_frame(rows: list[dict[str, float]], feature_names: list[str]) -> pd.DataFrame:
    # A DataFrame with the training column names avoids scikit-learn feature-name warnings.
    return pd.DataFrame([[float(r[f]) for f in feature_names] for r in rows], columns=feature_names)


class Model1AnomalyDetector(AnomalyDetector):
    """Production Stage 1: one detector per supported engine load."""

    name = PRODUCTION_PROVIDER

    def __init__(self, artifact_path: Path):
        self._artifact_path = artifact_path
        self._models: dict[int, tuple[Any, float]] | None = None
        self._feature_names: list[str] = []
        self._version = "unknown"
        self._error: str | None = None
        if not artifact_path.exists():
            self._error = (
                "Model 1 production artifact not found. Place marine_engine_final_models.joblib "
                "in ml/artifacts/model1/, or set MODEL1_PRODUCTION_ARTIFACT_PATH "
                "(see developement/backend/README.md)."
            )
            logger.warning("Model 1 production artifact missing at %s", artifact_path)

    def _load(self) -> None:
        if self._models is not None or self._error is not None:
            return
        try:
            bundle, names = _read_bundle(self._artifact_path)
            models = bundle["models"]
            missing = [load for load in LOADS if load not in models]
            if missing:
                raise Model1ArtifactError(f"no model stored for load(s) {missing}")
            self._models = {}
            for load in LOADS:
                entry = models[load]
                if not isinstance(entry, dict) or not {"model", "preprocessor", "threshold", "score_type"}.issubset(entry):
                    raise Model1ArtifactError(f"models[{load}] is missing scoring metadata")
                threshold = float(entry["threshold"])
                if not math.isfinite(threshold):
                    raise Model1ArtifactError(f"models[{load}]['threshold'] is not finite")
                score_type = entry["score_type"]
                score_method = "score_samples" if score_type == "gmm" else "decision_function" if score_type == "ocsvm" else None
                if score_method is None or not callable(getattr(entry["model"], score_method, None)):
                    raise Model1ArtifactError(f"models[{load}] has an unsupported model or score type")
                if not isinstance(entry["preprocessor"], dict) or not {"imputer", "scaler"}.issubset(entry["preprocessor"]):
                    raise Model1ArtifactError(f"models[{load}]['preprocessor'] is incomplete")
                self._models[load] = (entry, threshold)
            self._feature_names = names
            self._version = "marine_engine_final_models"
        except Exception as exc:  # noqa: BLE001 - surface load failures as status, not a 500
            logger.exception("Failed to load Model 1 production artifact")
            self._error = f"Model 1 production artifact could not be loaded: {exc}"

    @property
    def feature_names(self) -> list[str]:
        self._load()
        return list(self._feature_names)

    def describe(self) -> dict:
        self._load()
        base = {"name": "Anomaly detection", "provider": PRODUCTION_PROVIDER, "loads": list(LOADS)}
        if self._error is not None:
            return {**base, "status": "unavailable", "message": self._error}
        message = (
            f"Model 1 is loaded for loads {list(LOADS)} using {len(self._feature_names)} required sensor features "
            f"(artifact {self._version})."
        )
        summary_path = self._artifact_path.with_suffix(".summary.json")
        if summary_path.exists():
            try:
                observed = json.loads(summary_path.read_text(encoding="utf-8"))
                per_load = observed.get("predicted_output_by_load", {})
                values = "; ".join(
                    f"{load}%: {counts['abnormal']} ABNORMAL / {counts['normal']} NORMAL"
                    for load, counts in per_load.items()
                )
                if values:
                    message += (
                        f" Observed output on {observed.get('rows', '?'):,} source-dataset rows: {values}. "
                        "This output summary is not an independent validation result."
                    )
            except (OSError, ValueError, TypeError, KeyError):
                logger.warning("Could not read Model 1 output summary at %s", summary_path)
        return {
            **base,
            "status": "available",
            "message": message,
        }

    def predict_batch(self, load_bin: int, rows: list[dict[str, float]]) -> list[bool]:
        """Return is_anomaly for each row using the model of `load_bin`. Used by the CSV test."""
        self._load()
        if self._error is not None or self._models is None:
            raise Model1ArtifactError(self._error or "Model 1 is not loaded.")
        if load_bin not in self._models:
            raise Model1ArtifactError(f"No Model 1 model is stored for load {load_bin}.")
        entry, threshold = self._models[load_bin]
        frame = _feature_frame(rows, self._feature_names)
        prepared = entry["preprocessor"]["scaler"].transform(entry["preprocessor"]["imputer"].transform(frame))
        if entry.get("pca") is not None:
            prepared = entry["pca"].transform(prepared)
        model = entry["model"]
        score_type = entry["score_type"]
        if score_type == "gmm":
            values = model.score_samples(prepared)
        elif score_type == "ocsvm":
            values = model.decision_function(prepared)
        else:
            raise Model1ArtifactError(f"unsupported score type: {score_type}")
        if not all(math.isfinite(float(v)) for v in values):
            raise Model1ArtifactError("Model 1 returned a non-finite result.")
        return [bool(float(v) < threshold) for v in values]

    def detect(self, sensors: dict[str, float], load_bin: int) -> AnomalyResult:
        self._load()
        if self._error is not None or self._models is None:
            return AnomalyResult(status="unavailable", message=self._error or "Model 1 is not loaded.")
        if load_bin not in self._models:
            return AnomalyResult(status="unavailable", message=f"No Model 1 model is stored for load {load_bin}.")

        absent = [f for f in self._feature_names if f not in sensors]
        if absent:
            return AnomalyResult(status="error", message=f"Sensor values missing for Model 1: {', '.join(absent)}")

        try:
            is_anomaly = self.predict_batch(load_bin, [sensors])[0]
        except Exception as exc:  # noqa: BLE001
            logger.exception("Model 1 inference failed")
            return AnomalyResult(status="error", message=f"Model 1 inference failed: {exc}")
        return AnomalyResult(status="ok", message="Analysis complete.", is_anomaly=is_anomaly)
