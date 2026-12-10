"""CSV test of the Model 1 production models (per-load bundle) on an uploaded file.

Each row is scored by the production model for its load (40, 60, 75, or 85). Predictions are compared with `label`
only after scoring; the label never reaches the model. The Model 1 models were fitted on normal observations
from the original dataset. Rows drawn from that dataset make the metrics in-sample, so they are illustrative and
not an independent test; rows from elsewhere are scored the same way. Scores and thresholds are not returned.

Positive class = anomalous (label 1).
"""

from __future__ import annotations

from collections import defaultdict

from ..ml.model1 import Model1AnomalyDetector
from .csv_import import ParsedRow

TEST_NOTE = (
    "Illustrative result. The Model 1 models were fitted on normal observations from the original dataset. "
    "If the uploaded rows come from that dataset, these numbers are in-sample and not an independent test of the model."
)


def _rate(num: int, den: int) -> float | None:
    return round(100.0 * num / den, 2) if den else None


def confusion_metrics(tp: int, tn: int, fp: int, fn: int) -> dict:
    """Metrics in percent. A metric is None when its denominator is zero (never shown as 0)."""
    recall = tp / (tp + fn) if tp + fn else None
    specificity = tn / (tn + fp) if tn + fp else None
    balanced = (recall + specificity) / 2 if recall is not None and specificity is not None else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {
        "total": tp + tn + fp + fn,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": _rate(tp + tn, tp + tn + fp + fn),
        "precision": _rate(tp, tp + fp),
        "recall": _rate(tp, tp + fn),
        "specificity": _rate(tn, tn + fp),
        "f1": round(100.0 * f1, 2) if f1 is not None else None,
        "balanced_accuracy": round(100.0 * balanced, 2) if balanced is not None else None,
    }


def _counts(predictions: list[dict]) -> dict:
    tp = sum(1 for p in predictions if p["truth"] == 1 and p["predicted"] == 1)
    tn = sum(1 for p in predictions if p["truth"] == 0 and p["predicted"] == 0)
    fp = sum(1 for p in predictions if p["truth"] == 0 and p["predicted"] == 1)
    fn = sum(1 for p in predictions if p["truth"] == 1 and p["predicted"] == 0)
    return confusion_metrics(tp, tn, fp, fn)


def run_csv_test(rows: list[ParsedRow], detector: Model1AnomalyDetector) -> dict:
    by_load: dict[int, list[ParsedRow]] = defaultdict(list)
    for row in rows:
        assert row.load is not None and row.truth is not None
        by_load[row.load].append(row)

    predicted_by_row: dict[int, bool] = {}
    for load, group in by_load.items():
        flags = detector.predict_batch(load, [r.sensors for r in group])
        for row, flag in zip(group, flags):
            predicted_by_row[row.row] = flag

    predictions: list[dict] = []
    for row in sorted(rows, key=lambda r: r.row):
        predicted = int(predicted_by_row[row.row])
        predictions.append(
            {
                "row": row.row,
                "load": row.load,
                "truth": row.truth,
                "predicted": predicted,
                "correct": predicted == row.truth,
            }
        )

    per_load = []
    for load in sorted({p["load"] for p in predictions}):
        subset = [p for p in predictions if p["load"] == load]
        per_load.append({"load": load, **_counts(subset)})

    return {
        "test_note": TEST_NOTE,
        "combined": _counts(predictions),
        "per_load": per_load,
        "predictions": predictions,
    }
