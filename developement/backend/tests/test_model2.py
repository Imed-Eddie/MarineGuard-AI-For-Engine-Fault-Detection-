"""Tests for the Model 2 fixed-graph adapter. The artifacts are synthetic kNN Label Spreading models (see conftest)."""

from __future__ import annotations

import csv
import io
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.features import feature_names
from app.main import create_app
from app.ml.base import AnomalyDetector, AnomalyResult
from app.ml.model2 import FAULT_CLASSES, PROVIDER, UNKNOWN_FAULT, Model2FaultClassifier
from app.services.diagnosis import Providers

pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")
joblib = pytest.importorskip("joblib")


# ---------- helpers -------------------------------------------------------------------------

ENGINE_SPEED_75 = 375.0  # derives load 75


def _raw_rows(bundle, Xs, load=75) -> list[dict[str, float]]:
    """Map scaled rows back to raw sensor dicts. Engine Speed is pinned so the row derives load 75."""
    names = bundle["feature_columns"]
    raw = bundle["scalers"][load].inverse_transform(pd.DataFrame(Xs, columns=names))
    rows = []
    for values in raw:
        row = dict(zip(names, map(float, values)))
        row["Engine Speed"] = ENGINE_SPEED_75
        rows.append(row)
    return rows


def _scaled(bundle, rows, load=75) -> np.ndarray:
    names = bundle["feature_columns"]
    return bundle["scalers"][load].transform(pd.DataFrame(rows)[names])


def _sensor_rows(bundle, n, seed=7, noise=0.2) -> list[dict[str, float]]:
    rng = np.random.default_rng(seed)
    X = bundle["X_train_scaled"]
    Xq = X[rng.choice(len(X), size=n, replace=False)] + noise * rng.normal(size=(n, X.shape[1]))
    return _raw_rows(bundle, Xq)


def _far_row(bundle) -> dict[str, float]:
    """A sensor record far outside the training range."""
    row = {name: 1.0e4 for name in bundle["feature_columns"]}
    row["Engine Speed"] = ENGINE_SPEED_75
    return row


def _save(bundle, tmp_path, name="model2.joblib"):
    path = tmp_path / name
    joblib.dump(bundle, path)
    return path


# ---------- adapter (unit) ------------------------------------------------------------------


def test_artifact_reports_available_as_fixed_graph_estimate(model2_artifact):
    status = Model2FaultClassifier(model2_artifact).describe()
    assert status["status"] == "available"
    assert status["provider"] == PROVIDER
    assert "not been validated" in status["message"]


def test_known_rows_follow_the_frozen_graph_rule(model2_artifact, model2_bundle):
    rows = _sensor_rows(model2_bundle, 40)
    expected = model2_bundle["model"].predict(_scaled(model2_bundle, rows))
    clf = Model2FaultClassifier(model2_artifact)
    checked = 0
    for row, label in zip(rows, expected):
        result = clf.classify(row, 75)
        assert result.status == "ok"
        if result.fault_type == UNKNOWN_FAULT:
            continue
        assert result.fault_type == FAULT_CLASSES[int(label)]
        checked += 1
    assert checked >= 30


def test_rows_are_scored_independently_of_each_other(model2_artifact, model2_bundle):
    """Interleaving unrelated rows, or reversing order, must not change any row's result."""
    clf = Model2FaultClassifier(model2_artifact)
    rows = _sensor_rows(model2_bundle, 30)
    alone = [clf.classify(r, 75) for r in rows]

    reversed_results = [clf.classify(r, 75) for r in reversed(rows)][::-1]
    assert reversed_results == alone

    far = _far_row(model2_bundle)
    interleaved = []
    for r in rows:
        clf.classify(far, 75)  # an outlier processed in between must leave no trace
        interleaved.append(clf.classify(r, 75))
    assert interleaved == alone


def test_repeated_calls_return_identical_results(model2_artifact, model2_bundle):
    clf = Model2FaultClassifier(model2_artifact)
    rows = _sensor_rows(model2_bundle, 10)
    assert [clf.classify(r, 75) for r in rows] == [clf.classify(r, 75) for r in rows]


def test_label_fields_in_input_are_ignored(model2_artifact, model2_bundle):
    clf = Model2FaultClassifier(model2_artifact)
    row = _sensor_rows(model2_bundle, 1)[0]
    assert clf.classify({**row, "label": 2}, 75) == clf.classify(row, 75)


def test_far_row_is_reported_as_unknown_not_a_class(model2_artifact, model2_bundle):
    result = Model2FaultClassifier(model2_artifact).classify(_far_row(model2_bundle), 75)
    assert result.status == "ok"
    assert result.fault_type == UNKNOWN_FAULT
    assert result.fault_type not in FAULT_CLASSES


def test_training_rows_are_rarely_rejected(model2_artifact, model2_bundle):
    """The threshold is the 99th percentile of leave-one-out distances, so rejection should be rare."""
    clf = Model2FaultClassifier(model2_artifact)
    rows = _raw_rows(model2_bundle, model2_bundle["X_train_scaled"])
    rejected = sum(clf.classify(r, 75).fault_type == UNKNOWN_FAULT for r in rows)
    assert rejected / len(rows) < 0.05


def test_zero_label_neighbourhood_is_unknown_not_class_zero(tmp_path, model2_bundle):
    model2_bundle["model"].label_distributions_[:] = 0.0
    clf = Model2FaultClassifier(_save(model2_bundle, tmp_path))
    results = [clf.classify(r, 75) for r in _sensor_rows(model2_bundle, 20)]
    assert all(r.fault_type == UNKNOWN_FAULT for r in results)


def test_unsupported_load_is_refused(model2_artifact, model2_bundle):
    result = Model2FaultClassifier(model2_artifact).classify(_sensor_rows(model2_bundle, 1)[0], 60)
    assert result.status == "error"
    assert result.fault_type is None
    assert "load 60" in result.message


def test_missing_sensor_is_refused(model2_artifact, model2_bundle):
    row = _sensor_rows(model2_bundle, 1)[0]
    row.pop("Engine Speed")
    result = Model2FaultClassifier(model2_artifact).classify(row, 75)
    assert result.status == "error"
    assert "Engine Speed" in result.message


def test_non_finite_sensor_is_refused(model2_artifact, model2_bundle):
    row = _sensor_rows(model2_bundle, 1)[0]
    row["Fuel Flow"] = float("nan")
    result = Model2FaultClassifier(model2_artifact).classify(row, 75)
    assert result.status == "error"
    assert result.fault_type is None


def test_missing_artifact_is_unavailable(tmp_path, model2_bundle):
    clf = Model2FaultClassifier(tmp_path / "absent.joblib")
    assert clf.describe()["status"] == "unavailable"
    result = clf.classify(_sensor_rows(model2_bundle, 1)[0], 75)
    assert result.status == "unavailable"
    assert result.fault_type is None


def test_feature_order_mismatch_is_unavailable(tmp_path, model2_bundle):
    bundle = {**model2_bundle, "feature_columns": list(reversed(model2_bundle["feature_columns"]))}
    clf = Model2FaultClassifier(_save(bundle, tmp_path))
    assert clf.describe()["status"] == "unavailable"
    assert "feature_columns" in clf.describe()["message"]


def test_graph_not_matching_index_is_unavailable(tmp_path, model2_bundle):
    bundle = {**model2_bundle, "X_train_scaled": model2_bundle["X_train_scaled"] + 1.0}
    clf = Model2FaultClassifier(_save(bundle, tmp_path))
    assert clf.describe()["status"] == "unavailable"


# ---------- API: row order, batch independence, stage gating -------------------------------


class _StubAnomaly(AnomalyDetector):
    """Stage 1 stand-in with a fixed answer. Model 1 is tested elsewhere."""

    name = "stub_stage1"

    def __init__(self, anomalous: bool):
        self._anomalous = anomalous

    def describe(self) -> dict:
        return {"name": "Anomaly detection", "provider": "test:stub", "status": "available", "loads": [40, 75]}

    def detect(self, sensors, load_bin) -> AnomalyResult:
        return AnomalyResult(status="ok", message="stub", is_anomaly=self._anomalous)


class _CountingClassifier(Model2FaultClassifier):
    def __init__(self, path):
        super().__init__(path)
        self.calls = 0

    def classify(self, sensors, load_bin):
        self.calls += 1
        return super().classify(sensors, load_bin)


@contextmanager
def _stage_client(tmp_path, artifact, *, anomalous: bool = True):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'm2.db'}",
        cors_origins=["http://localhost:5173"],
        model1_production_artifact=tmp_path / "missing_production.joblib",
        model2_artifact=artifact,
    )
    app = create_app(settings)
    fault = _CountingClassifier(artifact)
    app.state.providers = Providers(anomaly=_StubAnomaly(anomalous), fault=fault)
    with TestClient(app) as client:
        yield client, fault


def _csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["label", *feature_names()])
    writer.writeheader()
    writer.writerows([{"label": f"row {i}", **row} for i, row in enumerate(rows)])
    return buf.getvalue().encode("utf-8")


def _upload_stage2(client, rows) -> list[dict]:
    """Upload rows as one CSV and return each row's stage2 block, in upload order."""
    response = client.post("/api/diagnoses/csv", files={"file": ("batch.csv", _csv(rows), "text/csv")})
    assert response.status_code == 201, response.text
    ids = response.json()["ids"]
    return [client.get(f"/api/diagnoses/{i}").json()["stage2"] for i in ids]


def test_csv_results_are_batch_independent_and_keep_row_order(tmp_path, model2_artifact, model2_bundle):
    rows = _sensor_rows(model2_bundle, 12)
    far = _far_row(model2_bundle)
    with _stage_client(tmp_path, model2_artifact) as (client, _):
        full = _upload_stage2(client, rows)
        singles = [_upload_stage2(client, [row])[0] for row in rows]
        reversed_run = _upload_stage2(client, list(reversed(rows)))
        with_outlier = _upload_stage2(client, [far, *rows])

    assert [s["fault_type"] for s in full] == [s["fault_type"] for s in singles]
    assert [s["fault_type"] for s in reversed_run] == [s["fault_type"] for s in full][::-1]
    assert [s["fault_type"] for s in with_outlier[1:]] == [s["fault_type"] for s in full]
    assert with_outlier[0]["fault_type"] == UNKNOWN_FAULT
    assert all(s["status"] == "ok" for s in full + with_outlier)


def test_normal_rows_never_reach_model2(tmp_path, model2_artifact, model2_bundle):
    rows = _sensor_rows(model2_bundle, 5)
    with _stage_client(tmp_path, model2_artifact, anomalous=False) as (client, fault):
        stage2 = _upload_stage2(client, rows)
    assert fault.calls == 0
    assert all(s["status"] == "not_required" and s["fault_type"] is None for s in stage2)


def test_missing_artifact_reports_stage2_unavailable(tmp_path, model2_bundle):
    rows = _sensor_rows(model2_bundle, 1)
    with _stage_client(tmp_path, tmp_path / "absent.joblib") as (client, _):
        body = client.post("/api/diagnoses", json={"sensors": rows[0]}).json()
    assert body["stage2"]["status"] == "unavailable"
    assert body["stage2"]["fault_type"] is None
    assert body["overall_status"] == "partial"
