"""Two-stage diagnosis workflow: Stage 1 anomaly detection, then Stage 2 fault classification."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..features import ENGINE_SPEED, derive_load
from ..ml.base import AnomalyDetector, FaultClassifier
from ..models import Diagnosis


@dataclass
class Providers:
    anomaly: AnomalyDetector
    fault: FaultClassifier


def run_diagnosis(
    session: Session,
    providers: Providers,
    *,
    sensors: dict[str, float],
    source: str,
    label: str | None = None,
    csv_filename: str | None = None,
    csv_row: int | None = None,
    commit: bool = True,
) -> Diagnosis:
    engine_speed = float(sensors[ENGINE_SPEED])
    load_bin = derive_load(engine_speed)
    if load_bin is None:
        raise ValueError("Engine Speed is outside the supported range")

    stage1 = providers.anomaly.detect(sensors, load_bin)

    if stage1.status != "ok":
        fault_status = "not_required"
        fault_message = "Stage 1 did not produce a result, so fault classification was not run."
        fault_provider = providers.fault.describe()["provider"]
        fault_type = None
        overall = "model_unavailable"
    elif not stage1.is_anomaly:
        fault_status = "not_required"
        fault_message = "Stage 1 classified the sample as normal; fault classification is not required."
        fault_provider = providers.fault.describe()["provider"]
        fault_type = None
        overall = "complete"
    else:
        stage2 = providers.fault.classify(sensors, load_bin)
        fault_status = stage2.status
        fault_message = stage2.message
        fault_provider = providers.fault.describe()["provider"]
        fault_type = stage2.fault_type
        overall = "complete" if stage2.status == "ok" else "partial"

    diagnosis = Diagnosis(
        created_at=datetime.now(timezone.utc),
        source=source,
        label=label,
        csv_filename=csv_filename,
        csv_row=csv_row,
        engine_speed=engine_speed,
        load_bin=load_bin,
        sensor_values={k: float(v) for k, v in sensors.items()},
        anomaly_status=stage1.status,
        anomaly_provider=providers.anomaly.describe()["provider"],
        is_anomaly=stage1.is_anomaly if stage1.status == "ok" else None,
        anomaly_message=stage1.message,
        fault_status=fault_status,
        fault_provider=fault_provider,
        fault_type=fault_type,
        fault_message=fault_message,
        overall_status=overall,
    )
    session.add(diagnosis)
    if commit:
        session.commit()
        session.refresh(diagnosis)
    return diagnosis
