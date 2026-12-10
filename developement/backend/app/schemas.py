from __future__ import annotations

import math
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .features import ENGINE_SPEED, derive_load, feature_names, model1_feature_names


class DiagnosisCreate(BaseModel):
    label: str | None = Field(default=None, max_length=120)
    sensors: dict[str, float]

    @field_validator("sensors")
    @classmethod
    def _check_sensors(cls, values: dict[str, float]) -> dict[str, float]:
        allowed = set(feature_names())
        expected = set(model1_feature_names())
        missing = sorted(expected - set(values))
        unknown = sorted(set(values) - allowed)
        if missing:
            raise ValueError(f"Missing sensor values: {', '.join(missing)}")
        if unknown:
            raise ValueError(f"Unknown sensor names: {', '.join(unknown)}")
        for name, value in values.items():
            if not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number")
        if derive_load(values[ENGINE_SPEED]) is None:
            raise ValueError("Engine Speed is outside the supported range (0-500 rpm, load bins 40/60/75/85)")
        return values


class StageOut(BaseModel):
    name: str
    status: str
    message: str


class AnomalyStageOut(StageOut):
    is_anomaly: bool | None


class FaultStageOut(StageOut):
    fault_type: str | None


class DiagnosisOut(BaseModel):
    id: int
    created_at: datetime
    source: str
    label: str | None
    csv_filename: str | None
    csv_row: int | None
    engine_speed: float
    load_bin: int
    overall_status: str
    stage1: AnomalyStageOut
    stage2: FaultStageOut
    sensor_values: dict[str, float]


class DiagnosisSummary(BaseModel):
    id: int
    created_at: datetime
    source: str
    label: str | None
    engine_speed: float
    load_bin: int
    overall_status: str
    is_anomaly: bool | None
    fault_type: str | None


class PaginatedDiagnoses(BaseModel):
    items: list[DiagnosisSummary]
    total: int
    page: int
    page_size: int


class CsvRowPreview(BaseModel):
    row: int
    valid: bool
    engine_speed: float | None
    load_bin: int | None
    errors: list[str]


class CsvValidation(BaseModel):
    filename: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    missing_columns: list[str]
    extra_columns: list[str]
    can_import: bool
    errors: list[str]
    preview: list[CsvRowPreview]


class CsvImportResult(BaseModel):
    created: int
    ids: list[int]


class ModelStatus(BaseModel):
    stage: Literal["anomaly_detection", "fault_classification"]
    name: str
    provider: str
    status: Literal["available", "unavailable"]
    message: str


class ModelInfo(BaseModel):
    id: str
    stage: str
    name: str
    source: str
    status: str
    summary: str


class EvaluationSummary(BaseModel):
    id: int
    created_at: datetime
    filename: str
    total_rows: int
    provider: str
    combined: dict


class EvaluationOut(EvaluationSummary):
    test_note: str
    per_load: list[dict]
    predictions: list[dict]
