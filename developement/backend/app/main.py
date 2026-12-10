from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .database import Base, make_engine, make_session_factory
from .ml.registry import build_providers
from .routers import dashboard, diagnoses, evaluations, system
from .services.diagnosis import Providers


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory. Run with: uvicorn app.main:create_app --factory"""
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Creates tables on first start. Replace with Alembic migrations once the schema stabilises.
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="MarineGuard API",
        version="0.1.0",
        description="Marine engine fault diagnosis: two-stage workflow (anomaly detection, fault classification).",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    anomaly, fault = build_providers(settings)
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.providers = Providers(anomaly=anomaly, fault=fault)

    app.include_router(system.router)
    app.include_router(dashboard.router)
    app.include_router(diagnoses.router)
    app.include_router(evaluations.router)
    return app
