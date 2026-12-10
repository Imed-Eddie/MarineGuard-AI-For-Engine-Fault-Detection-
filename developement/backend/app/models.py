from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Diagnosis(Base):
    """One diagnosis run. Model outputs are stored only when a model actually produced them."""

    __tablename__ = "diagnoses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    source: Mapped[str] = mapped_column(String(16))  # "manual" | "csv"
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    csv_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    csv_row: Mapped[int | None] = mapped_column(Integer, nullable=True)

    engine_speed: Mapped[float] = mapped_column(Float)
    load_bin: Mapped[int] = mapped_column(Integer)
    sensor_values: Mapped[dict] = mapped_column(JSON)

    # Stage 1: anomaly detection
    anomaly_status: Mapped[str] = mapped_column(String(24))  # ok | unavailable | error
    anomaly_provider: Mapped[str] = mapped_column(String(120))
    is_anomaly: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    anomaly_message: Mapped[str] = mapped_column(Text, default="")

    # Stage 2: fault classification (only when stage 1 flags an anomaly)
    fault_status: Mapped[str] = mapped_column(String(24))  # ok | unavailable | error | not_required
    fault_provider: Mapped[str] = mapped_column(String(120), default="")
    fault_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    fault_message: Mapped[str] = mapped_column(Text, default="")

    # complete | partial | model_unavailable
    overall_status: Mapped[str] = mapped_column(String(24), index=True)


class Evaluation(Base):
    """One CSV test run of the Model 1 production models on an uploaded file. Stores real model output only."""

    __tablename__ = "model1_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    total_rows: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(String(120))
    result: Mapped[dict] = mapped_column(JSON)
