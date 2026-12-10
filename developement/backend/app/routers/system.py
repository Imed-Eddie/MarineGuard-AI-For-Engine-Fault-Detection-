from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.engine import Engine

from ..database import check_database
from ..deps import get_providers
from ..features import feature_schema
from ..ml.registry import model_catalog
from ..schemas import ModelInfo, ModelStatus
from ..services.diagnosis import Providers

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(request: Request) -> dict:
    engine: Engine = request.app.state.engine
    db_ok = check_database(engine)
    return {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unreachable"}


@router.get("/features")
def features() -> dict:
    return feature_schema()


@router.get("/models/status", response_model=list[ModelStatus])
def models_status(providers: Providers = Depends(get_providers)) -> list[ModelStatus]:
    out = []
    for stage_name, provider in (("anomaly_detection", providers.anomaly), ("fault_classification", providers.fault)):
        info = provider.describe()
        out.append(
            ModelStatus(
                stage=stage_name,
                name=info["name"],
                provider=info["provider"],
                status=info["status"],
                message=info["message"],
            )
        )
    return out


@router.get("/models", response_model=list[ModelInfo])
def models(providers: Providers = Depends(get_providers)) -> list[ModelInfo]:
    return [ModelInfo(**m) for m in model_catalog(providers.anomaly, providers.fault)]
