from __future__ import annotations

import csv
import io

from app.features import feature_names


def _payload(sensors, label=None):
    body = {"sensors": sensors}
    if label is not None:
        body["label"] = label
    return body


def _csv_bytes(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["label", *feature_names()])
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def test_health_reports_database_ok(client):
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "database": "ok"}


def test_models_status_reports_unavailable_without_artifacts(client):
    stages = {m["stage"]: m for m in client.get("/api/models/status").json()}
    assert stages["anomaly_detection"]["status"] == "unavailable"
    assert stages["fault_classification"]["status"] == "unavailable"


def test_models_status_reports_model1_production_artifact(model1_client):
    stages = {m["stage"]: m for m in model1_client.get("/api/models/status").json()}
    assert stages["anomaly_detection"]["status"] == "available"
    assert stages["anomaly_detection"]["provider"] == "model1:ocsvm_final_per_load"
    assert stages["fault_classification"]["status"] == "unavailable"


def test_model_catalog_cites_export_script_not_notebook_cells(client):
    models = {m["id"]: m for m in client.get("/api/models").json()}
    assert set(models) == {"model1", "model2"}
    assert "ml/training/export_model1_bundle.py" in models["model1"]["source"]
    assert "cell 19" not in str(models).lower()
    assert "cell 17" not in str(models).lower()
    assert "reported_metrics" not in models["model1"]


def test_manual_diagnosis_is_stored_as_model_unavailable(client, sensors):
    response = client.post("/api/diagnoses", json=_payload(sensors, label="Test run"))
    assert response.status_code == 201
    body = response.json()
    assert body["overall_status"] == "model_unavailable"
    assert body["stage1"]["status"] == "unavailable"
    assert body["stage1"]["is_anomaly"] is None
    assert body["stage2"]["status"] == "not_required"
    assert body["load_bin"] == 75
    assert body["label"] == "Test run"


def test_manual_diagnosis_rejects_missing_sensor(client, sensors):
    del sensors["Engine Speed"]
    response = client.post("/api/diagnoses", json=_payload(sensors))
    assert response.status_code == 422


def test_diagnosis_detail_and_404(client, sensors):
    created = client.post("/api/diagnoses", json=_payload(sensors)).json()
    assert client.get(f"/api/diagnoses/{created['id']}").json()["id"] == created["id"]
    assert client.get("/api/diagnoses/99999").status_code == 404


def test_history_pagination_and_search(client, sensors):
    for i in range(3):
        client.post("/api/diagnoses", json=_payload(sensors, label=f"Engine A {i}"))
    client.post("/api/diagnoses", json=_payload(sensors, label="Engine B"))

    page = client.get("/api/diagnoses", params={"page": 1, "page_size": 2}).json()
    assert page["total"] == 4
    assert len(page["items"]) == 2

    search = client.get("/api/diagnoses", params={"q": "engine b"}).json()
    assert search["total"] == 1
    assert search["items"][0]["label"] == "Engine B"

    unavailable = client.get("/api/diagnoses", params={"result": "unavailable"}).json()
    assert unavailable["total"] == 4
    anomalies = client.get("/api/diagnoses", params={"result": "anomaly"}).json()
    assert anomalies["total"] == 0


def test_dashboard_summary_counts(client, sensors):
    client.post("/api/diagnoses", json=_payload(sensors))
    summary = client.get("/api/dashboard/summary").json()
    assert summary["totals"]["diagnoses"] == 1
    assert summary["totals"]["model_unavailable"] == 1
    assert summary["load_distribution"] == [{"load": 75, "count": 1}]
    assert len(summary["recent"]) == 1


def test_csv_validate_and_import(client, sensors):
    good = {"label": "row A", **sensors}
    bad = {"label": "row B", **sensors, "Fuel Flow": "not-a-number"}
    content = _csv_bytes([good, bad])

    validation = client.post(
        "/api/diagnoses/csv/validate", files={"file": ("batch.csv", content, "text/csv")}
    ).json()
    assert validation["total_rows"] == 2
    assert validation["valid_rows"] == 1
    assert validation["invalid_rows"] == 1
    assert validation["can_import"] is False
    assert any("Fuel Flow" in e for row in validation["preview"] for e in row["errors"])

    # A file with any invalid row is rejected as a whole.
    rejected = client.post("/api/diagnoses/csv", files={"file": ("batch.csv", content, "text/csv")})
    assert rejected.status_code == 422

    clean = _csv_bytes([good, {"label": "row C", **sensors}])
    imported = client.post("/api/diagnoses/csv", files={"file": ("clean.csv", clean, "text/csv")})
    assert imported.status_code == 201
    assert imported.json()["created"] == 2
    stored = client.get(f"/api/diagnoses/{imported.json()['ids'][0]}").json()
    assert stored["source"] == "csv"
    assert stored["csv_filename"] == "clean.csv"
    assert stored["csv_row"] == 2


def test_csv_missing_columns_reported(client):
    content = b"label,Engine Speed\nx,375\n"
    body = client.post(
        "/api/diagnoses/csv/validate", files={"file": ("short.csv", content, "text/csv")}
    ).json()
    assert body["can_import"] is False
    assert "Fuel Flow" in body["missing_columns"]


def test_pdf_report_is_returned(client, sensors):
    created = client.post("/api/diagnoses", json=_payload(sensors)).json()
    response = client.get(f"/api/diagnoses/{created['id']}/report.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_cors_allows_configured_origin(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_openapi_docs_available(client):
    assert client.get("/docs").status_code == 200


def test_production_diagnosis_uses_load_model_and_stores_score(model1_client, sensors):
    body = model1_client.post("/api/diagnoses", json=_payload(sensors)).json()
    assert body["stage1"]["status"] == "ok"
    assert body["stage1"]["is_anomaly"] in (True, False)
    assert set(body["stage1"]) == {"name", "status", "message", "is_anomaly"}
    assert body["load_bin"] == 75


def test_production_csv_accepts_63_features_without_scenario(model1_client, sensors):
    content = _csv_bytes([{"label": "shift", **sensors}])
    validation = model1_client.post(
        "/api/diagnoses/csv/validate", files={"file": ("prod.csv", content, "text/csv")}
    ).json()
    assert validation["can_import"] is True
    assert validation["extra_columns"] == []


def _test_csv(sensors, rows: list[dict]) -> bytes:
    names = [*feature_names(), "load", "label"]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=names)
    writer.writeheader()
    writer.writerows([{**sensors, **row} for row in rows])
    return buf.getvalue().encode("utf-8")


def test_csv_test_run_is_stored_and_listed(model1_client, sensors):
    content = _test_csv(
        sensors,
        [
            {"load": "75", "label": "1"},
            {"load": "75", "label": "0"},
            {"load": "40", "label": "0", "Engine Speed": "320"},
        ],
    )
    response = model1_client.post(
        "/api/evaluations/model1/csv", files={"file": ("test.csv", content, "text/csv")}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["total_rows"] == 3
    assert body["combined"]["total"] == 3
    assert "Illustrative" in body["test_note"]
    assert {p["row"] for p in body["predictions"]} == {2, 3, 4}
    assert all(set(p) == {"row", "load", "truth", "predicted", "correct"} for p in body["predictions"])
    assert all("score" not in p and "threshold" not in str(p) for p in body["predictions"])

    fetched = model1_client.get(f"/api/evaluations/{body['id']}").json()
    assert fetched["combined"] == body["combined"]
    listed = model1_client.get("/api/evaluations").json()
    assert listed[0]["id"] == body["id"]
    assert model1_client.get("/api/evaluations/99999").status_code == 404


def test_csv_test_rejects_load_that_contradicts_engine_speed(model1_client, sensors):
    content = _test_csv(sensors, [{"load": "40", "label": "1"}])
    response = model1_client.post(
        "/api/evaluations/model1/csv", files={"file": ("bad.csv", content, "text/csv")}
    )
    assert response.status_code == 422
    assert "does not match Engine Speed" in str(response.json()["detail"]["errors"])


def test_csv_test_rejects_non_binary_label(model1_client, sensors):
    content = _test_csv(sensors, [{"load": "75", "label": "2"}])
    response = model1_client.post(
        "/api/evaluations/model1/csv", files={"file": ("bad.csv", content, "text/csv")}
    )
    assert response.status_code == 422


def test_csv_test_unavailable_without_artifact(client, sensors):
    content = _test_csv(sensors, [{"load": "75", "label": "1"}])
    response = client.post("/api/evaluations/model1/csv", files={"file": ("t.csv", content, "text/csv")})
    assert response.status_code == 503
