from __future__ import annotations

from ..config import Settings
from .base import AnomalyDetector, FaultClassifier
from .model1 import Model1AnomalyDetector
from .model2 import Model2FaultClassifier


def build_providers(settings: Settings) -> tuple[AnomalyDetector, FaultClassifier]:
    return Model1AnomalyDetector(settings.model1_production_artifact), Model2FaultClassifier(settings.model2_artifact)


def model_catalog(detector: AnomalyDetector, classifier: FaultClassifier) -> list[dict]:
    """Describe the models shown on the Model Insights page. Only facts from the repo are listed."""
    det = detector.describe()
    clf = classifier.describe()
    return [
        {
            "id": "model1",
            "stage": "anomaly_detection",
            "name": "Marine Engine Anomaly Models (40%, 60%, 75%, 85%)",
            "source": "ml/artifacts/model1/marine_engine_final_models.joblib",
            "status": det["status"],
            "summary": (
                "Stage 1 anomaly detector selects the model matching the Engine Speed load bin (40, 60, 75, or 85%) "
                "and reports NORMAL or ABNORMAL. Each load model applies its saved preprocessing, optional PCA, and "
                "score threshold to the artifact's 59 sensor features."
            ),
        },
        {
            "id": "model2",
            "stage": "fault_classification",
            "name": "Weighted-distance fault profiles (40%, 60%, 75%, 85%)",
            "source": "ml/artifacts/model2/modele_2_profile_bundle.joblib (exported from ml/models/fault_classification/modele_2_.ipynb)",
            "status": clf["status"],
            "summary": (
                "Stage 2 fault-type estimate run only when Model 1 flags an anomaly. Separate training-only "
                "weighted-distance profiles cover all four loads and the fault classes present at each load. "
                "Profiles are medians of 20-reading windows from chronological, purged train splits. The web "
                "classifies one reading against those profiles; this single-reading adaptation is experimental "
                "and has not been validated for real-world diagnosis."
            ),
        },
    ]
