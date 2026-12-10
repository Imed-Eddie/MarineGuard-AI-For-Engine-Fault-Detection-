from __future__ import annotations

from .models import Diagnosis, Evaluation
from .schemas import DiagnosisOut, DiagnosisSummary, EvaluationOut, EvaluationSummary


def to_detail(d: Diagnosis) -> DiagnosisOut:
    return DiagnosisOut(
        id=d.id,
        created_at=d.created_at,
        source=d.source,
        label=d.label,
        csv_filename=d.csv_filename,
        csv_row=d.csv_row,
        engine_speed=d.engine_speed,
        load_bin=d.load_bin,
        overall_status=d.overall_status,
        stage1={
            "name": "anomaly_detection",
            "status": d.anomaly_status,
            "message": d.anomaly_message,
            "is_anomaly": d.is_anomaly,
        },
        stage2={
            "name": "fault_classification",
            "status": d.fault_status,
            "message": d.fault_message,
            "fault_type": d.fault_type,
        },
        sensor_values=d.sensor_values,
    )


def to_summary(d: Diagnosis) -> DiagnosisSummary:
    return DiagnosisSummary(
        id=d.id,
        created_at=d.created_at,
        source=d.source,
        label=d.label,
        engine_speed=d.engine_speed,
        load_bin=d.load_bin,
        overall_status=d.overall_status,
        is_anomaly=d.is_anomaly,
        fault_type=d.fault_type,
    )


def to_evaluation_summary(e: Evaluation) -> EvaluationSummary:
    return EvaluationSummary(
        id=e.id,
        created_at=e.created_at,
        filename=e.filename,
        total_rows=e.total_rows,
        provider=e.provider,
        combined=e.result["combined"],
    )


def to_evaluation_out(e: Evaluation) -> EvaluationOut:
    return EvaluationOut(
        **to_evaluation_summary(e).model_dump(),
        test_note=e.result["test_note"],
        per_load=e.result["per_load"],
        predictions=e.result["predictions"],
    )
