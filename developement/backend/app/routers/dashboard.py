from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import get_providers, get_session
from ..models import Diagnosis
from ..schemas import DiagnosisSummary
from ..serializers import to_summary
from ..services.diagnosis import Providers

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(session: Session = Depends(get_session), providers: Providers = Depends(get_providers)) -> dict:
    def count(*conditions) -> int:
        stmt = select(func.count()).select_from(Diagnosis)
        if conditions:
            stmt = stmt.where(*conditions)
        return session.scalar(stmt) or 0

    total = count()
    fault_rows = session.execute(
        select(Diagnosis.fault_type, func.count())
        .where(Diagnosis.fault_type.is_not(None))
        .group_by(Diagnosis.fault_type)
        .order_by(func.count().desc())
    ).all()
    load_rows = session.execute(
        select(Diagnosis.load_bin, func.count()).group_by(Diagnosis.load_bin).order_by(Diagnosis.load_bin)
    ).all()
    recent: list[DiagnosisSummary] = [
        to_summary(d)
        for d in session.scalars(select(Diagnosis).order_by(Diagnosis.created_at.desc(), Diagnosis.id.desc()).limit(5))
    ]

    return {
        "totals": {
            "diagnoses": total,
            "anomalies": count(Diagnosis.is_anomaly.is_(True)),
            "normal": count(Diagnosis.is_anomaly.is_(False)),
            "model_unavailable": count(Diagnosis.overall_status == "model_unavailable"),
            "awaiting_fault_type": count(Diagnosis.is_anomaly.is_(True), Diagnosis.fault_type.is_(None)),
        },
        "fault_distribution": [{"fault_type": f, "count": c} for f, c in fault_rows],
        "load_distribution": [{"load": int(load), "count": c} for load, c in load_rows],
        "recent": [r.model_dump(mode="json") for r in recent],
        "models": [
            {"stage": "anomaly_detection", "name": providers.anomaly.describe()["name"],
             "status": providers.anomaly.describe()["status"]},
            {"stage": "fault_classification", "name": providers.fault.describe()["name"],
             "status": providers.fault.describe()["status"]},
        ],
    }
