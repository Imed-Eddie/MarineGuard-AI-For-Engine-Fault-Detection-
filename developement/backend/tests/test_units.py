from __future__ import annotations

import csv
import io

import pytest

from app.config import normalize_database_url
from app.features import derive_load, feature_names, feature_schema
from app.ml.model1 import Model1AnomalyDetector
from app.services.csv_import import parse_csv
from app.services.evaluation import TEST_NOTE, confusion_metrics, run_csv_test

DROPPED_FROM_69 = {
    "Compressor Filter Loss",
    "Loss with TCH LO",
    "Min. In-Cylinder Press. No.1",
    "Min. In-Cylinder Press. No.2",
    "Min. In-Cylinder Press. No.3",
    "Other Loss",
}


def _csv(rows: list[dict], names: list[str]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=names)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def test_schema_has_the_63_model1_features():
    assert len(feature_names()) == 63
    assert feature_schema()["feature_count"] == 63
    assert "Time" not in feature_names()
    assert "Engine Speed" in feature_names()
    assert not DROPPED_FROM_69 & set(feature_names())


@pytest.mark.parametrize(
    "speed, load",
    [(300, 40), (330, 40), (331, 60), (365, 60), (366, 75), (388, 75), (389, 85), (450, 85), (500, 85)],
)
def test_load_bins_follow_notebook_boundaries(speed, load):
    assert derive_load(speed) == load


@pytest.mark.parametrize("speed", [0, -5, 501])
def test_out_of_range_speed_has_no_load(speed):
    assert derive_load(speed) is None


def test_normalize_database_url_uses_psycopg_driver():
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_get_settings_requires_database_url(monkeypatch):
    from app import config

    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        config.get_settings()


def test_artifact_path_is_repo_relative_without_duplicated_segments():
    from app import config

    production = config.PRODUCTION_ARTIFACT_RELPATH.as_posix()
    assert production == "ml/artifacts/model1/model1_ocsvm_bundle.joblib"
    assert not hasattr(config, "EVALUATION_ARTIFACT_RELPATH")


def test_production_reports_unavailable_when_artifact_missing(tmp_path):
    detector = Model1AnomalyDetector(tmp_path / "absent.joblib")
    assert detector.describe()["status"] == "unavailable"
    result = detector.detect({name: 1.0 for name in feature_names()}, 75)
    assert result.status == "unavailable"
    assert result.is_anomaly is None


def _bundle(tmp_path, model, threshold, name="prod.joblib"):
    joblib = pytest.importorskip("joblib")
    path = tmp_path / name
    joblib.dump(
        {
            "version": "test",
            "feature_names": list(feature_names()),
            "models": {40: {"model": model, "threshold": threshold}, 75: {"model": model, "threshold": threshold}},
        },
        path,
    )
    return path


def test_production_applies_threshold_to_decision_function(tmp_path, sensors, fitted_ocsvm):
    pd = pytest.importorskip("pandas")
    names = list(feature_names())
    row = pd.DataFrame([[float(sensors[f]) for f in names]], columns=names)
    expected = float(fitted_ocsvm.decision_function(row)[0])

    above = Model1AnomalyDetector(_bundle(tmp_path, fitted_ocsvm, expected + 1.0, "a.joblib")).detect(sensors, 75)
    assert above.status == "ok"
    assert above.is_anomaly is True

    below = Model1AnomalyDetector(_bundle(tmp_path, fitted_ocsvm, expected - 1.0, "b.joblib")).detect(sensors, 75)
    assert below.is_anomaly is False


def _two_load_bundle(tmp_path, model40, threshold40, model75, threshold75, name="two_load.joblib"):
    joblib = pytest.importorskip("joblib")
    path = tmp_path / name
    joblib.dump(
        {
            "version": "test",
            "feature_names": list(feature_names()),
            "loads": [40, 75],
            "models": {
                40: {"model": model40, "threshold": threshold40},
                75: {"model": model75, "threshold": threshold75},
            },
        },
        path,
    )
    return path


def test_each_load_uses_only_its_own_pipeline_and_threshold(tmp_path, sensors, fitted_ocsvm):
    pd = pytest.importorskip("pandas")
    names = list(feature_names())
    row = pd.DataFrame([[float(sensors[f]) for f in names]], columns=names)
    score = float(fitted_ocsvm.decision_function(row)[0])
    # Same sensors, different thresholds per load: each load must apply its own threshold.
    path = _two_load_bundle(tmp_path, fitted_ocsvm, score + 1.0, fitted_ocsvm, score - 1.0)
    detector = Model1AnomalyDetector(path)
    assert detector.detect(sensors, 40).is_anomaly is True
    assert detector.detect(sensors, 75).is_anomaly is False
    assert detector.predict_batch(40, [sensors]) == [True]
    assert detector.predict_batch(75, [sensors]) == [False]


def test_load_without_model_is_unavailable_not_borrowed(tmp_path, sensors, fitted_ocsvm):
    joblib = pytest.importorskip("joblib")
    path = tmp_path / "only40.joblib"
    joblib.dump(
        {
            "version": "test",
            "feature_names": list(feature_names()),
            "models": {40: {"model": fitted_ocsvm, "threshold": 0.0}},
        },
        path,
    )
    detector = Model1AnomalyDetector(path)
    assert detector.describe()["status"] == "unavailable"
    assert "75" in detector.describe()["message"]


def test_load_outside_40_and_75_is_unavailable(tmp_path, sensors, fitted_ocsvm):
    detector = Model1AnomalyDetector(_two_load_bundle(tmp_path, fitted_ocsvm, 0.0, fitted_ocsvm, 0.0))
    result = detector.detect(sensors, 60)
    assert result.status == "unavailable"
    assert result.is_anomaly is None


def test_exported_bundle_matches_source_models_when_present():
    """Checks the exported per-load bundle against its sources. Skipped on a clean clone (artifacts are not in Git)."""
    joblib = pytest.importorskip("joblib")
    pd = pytest.importorskip("pandas")
    import numpy as np

    from app import config

    bundle_path = config.REPO_ROOT / config.PRODUCTION_ARTIFACT_RELPATH
    source_75 = config.REPO_ROOT / "ml/models/anomaly_detection/model1.joblib"
    test_csv = config.REPO_ROOT / "ml/test_data/model1_test.csv"
    if not (bundle_path.exists() and source_75.exists() and test_csv.exists()):
        pytest.skip("Model 1 bundle or its source files are not present in this checkout.")

    bundle = joblib.load(bundle_path)
    assert bundle["feature_names"] == list(feature_names())
    assert sorted(bundle["models"]) == [40, 75]
    # Thresholds from notebook Cell 10 (15th percentile of calibration decision_function).
    assert bundle["models"][40]["threshold"] == pytest.approx(16.732600, abs=1e-5)
    assert bundle["models"][75]["threshold"] == pytest.approx(14.333700, abs=1e-5)

    # The load-75 pipeline must be the original model1.joblib, unchanged.
    names = list(feature_names())
    frame = pd.read_csv(test_csv, usecols=names).head(200)
    original = joblib.load(source_75).decision_function(frame)
    exported = bundle["models"][75]["model"].decision_function(frame)
    assert np.allclose(original, exported)


def test_production_rejects_bundle_without_thresholds(tmp_path, fitted_ocsvm):
    joblib = pytest.importorskip("joblib")
    path = tmp_path / "old_bundle.joblib"
    joblib.dump(
        {"version": "old", "feature_names": list(feature_names()), "models": {40: fitted_ocsvm, 75: fitted_ocsvm}},
        path,
    )
    detector = Model1AnomalyDetector(path)
    assert detector.describe()["status"] == "unavailable"
    assert "threshold" in detector.describe()["message"]


def test_production_csv_ignores_load_and_label_values(sensors):
    names = ["label", "load", *feature_names()]
    row = {"label": "shift 1", "load": "999", **sensors}
    parsed = parse_csv("batch.csv", _csv([row], names))
    assert parsed.can_import is True
    assert parsed.valid[0].label == "shift 1"
    assert parsed.valid[0].truth is None


def test_test_csv_requires_matching_load_and_binary_label(sensors):
    names = [*feature_names(), "load", "label"]
    good = {**sensors, "load": "75", "label": "1"}
    wrong_load = {**sensors, "load": "40", "label": "0"}
    no_label = {**sensors, "load": "75", "label": ""}

    parsed = parse_csv("t.csv", _csv([good], names), test=True)
    assert parsed.can_import is True
    assert parsed.valid[0].truth == 1 and parsed.valid[0].load == 75

    rejected = parse_csv("t.csv", _csv([good, wrong_load, no_label], names), test=True)
    assert rejected.can_import is False
    messages = " ".join(m for e in rejected.invalid for m in e.errors)
    assert "does not match Engine Speed" in messages
    assert "label must be 0 (normal) or 1 (anomalous)" in messages


def test_test_csv_requires_label_and_load_columns(sensors):
    names = list(feature_names())
    parsed = parse_csv("t.csv", _csv([sensors], names), test=True)
    assert parsed.can_import is False
    assert {"label", "load"} <= set(parsed.missing_columns)


def test_confusion_metrics_are_none_when_denominator_is_zero():
    metrics = confusion_metrics(tp=3, tn=0, fp=0, fn=1)
    assert metrics["recall"] == 75.0
    assert metrics["specificity"] is None
    assert metrics["precision"] == 100.0
    assert metrics["f1"] == 85.71
    assert metrics["balanced_accuracy"] is None


def test_csv_test_counts_match_predictions(tmp_path, sensors, fitted_ocsvm):
    detector = Model1AnomalyDetector(_bundle(tmp_path, fitted_ocsvm, 0.0))
    names = [*feature_names(), "load", "label"]
    rows = [
        {**sensors, "load": "75", "label": "1"},
        {**sensors, "load": "75", "label": "0"},
    ]
    parsed = parse_csv("t.csv", _csv(rows, names), test=True)
    result = run_csv_test(parsed.valid, detector)
    combined = result["combined"]
    assert combined["total"] == 2
    assert combined["tp"] + combined["fn"] == 1  # one anomalous row
    assert combined["tn"] + combined["fp"] == 1  # one normal row
    assert len(result["predictions"]) == 2
    for prediction in result["predictions"]:
        assert prediction["predicted"] in (0, 1)
    assert result["test_note"] == TEST_NOTE
    assert "in-sample" in result["test_note"]
