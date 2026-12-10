from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..deps import get_providers, get_session
from ..features import derive_load
from ..models import Diagnosis
from ..schemas import (
    CsvImportResult,
    CsvRowPreview,
    CsvValidation,
    DiagnosisCreate,
    DiagnosisOut,
    PaginatedDiagnoses,
)
from ..serializers import to_detail, to_summary
from ..services.csv_import import MAX_ROWS, PREVIEW_ROWS, parse_csv
from ..services.diagnosis import Providers, run_diagnosis
from ..services.report import build_report

router = APIRouter(prefix="/api/diagnoses", tags=["diagnoses"])


@router.get("", response_model=PaginatedDiagnoses)
def list_diagnoses(
    q: str | None = Query(default=None, max_length=120, description="Search label, fault type, or numeric id"),
    result: Literal["all", "anomaly", "normal", "unavailable"] = "all",
    fault_type: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    session: Session = Depends(get_session),
) -> PaginatedDiagnoses:
    stmt = select(Diagnosis)
    if q:
        term = f"%{q.strip()}%"
        conditions = [Diagnosis.label.ilike(term), Diagnosis.fault_type.ilike(term)]
        if q.strip().isdigit():
            conditions.append(Diagnosis.id == int(q.strip()))
        stmt = stmt.where(or_(*conditions))
    if result == "anomaly":
        stmt = stmt.where(Diagnosis.is_anomaly.is_(True))
    elif result == "normal":
        stmt = stmt.where(Diagnosis.is_anomaly.is_(False))
    elif result == "unavailable":
        stmt = stmt.where(Diagnosis.overall_status == "model_unavailable")
    if fault_type:
        stmt = stmt.where(Diagnosis.fault_type == fault_type)

    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(Diagnosis.created_at.desc(), Diagnosis.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedDiagnoses(items=[to_summary(r) for r in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=DiagnosisOut, status_code=status.HTTP_201_CREATED)
def create_diagnosis(
    payload: DiagnosisCreate,
    session: Session = Depends(get_session),
    providers: Providers = Depends(get_providers),
) -> DiagnosisOut:
    diagnosis = run_diagnosis(session, providers, sensors=payload.sensors, source="manual", label=payload.label)
    return to_detail(diagnosis)


@router.post("/csv/validate", response_model=CsvValidation)
async def validate_csv(file: UploadFile = File(...)) -> CsvValidation:
    parsed = parse_csv(file.filename or "upload.csv", await file.read())
    preview: list[CsvRowPreview] = []
    for row in parsed.valid[:PREVIEW_ROWS]:
        preview.append(
            CsvRowPreview(
                row=row.row,
                valid=True,
                engine_speed=row.sensors.get("Engine Speed"),
                load_bin=derive_load(row.sensors["Engine Speed"]),
                errors=[],
            )
        )
    for bad in parsed.invalid[: max(0, PREVIEW_ROWS - len(preview))]:
        preview.append(
            CsvRowPreview(row=bad.row, valid=False, engine_speed=bad.engine_speed, load_bin=bad.load_bin, errors=bad.errors)
        )
    preview.sort(key=lambda p: p.row)
    errors = list(parsed.file_errors)
    if parsed.missing_columns:
        errors.append(f"Missing required columns: {', '.join(parsed.missing_columns)}")
    if not parsed.file_errors and not parsed.missing_columns and not parsed.valid and not parsed.invalid:
        errors.append("No data rows to import.")
    if parsed.invalid:
        errors.append(
            f"{len(parsed.invalid)} row(s) have problems. Fix them and upload again; the whole file is rejected otherwise."
        )
    return CsvValidation(
        filename=parsed.filename,
        total_rows=parsed.total_rows,
        valid_rows=len(parsed.valid),
        invalid_rows=len(parsed.invalid),
        missing_columns=parsed.missing_columns,
        extra_columns=parsed.extra_columns,
        can_import=parsed.can_import,
        errors=errors,
        preview=preview,
    )


@router.post("/csv", response_model=CsvImportResult, status_code=status.HTTP_201_CREATED)
async def import_csv(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    providers: Providers = Depends(get_providers),
) -> CsvImportResult:
    filename = file.filename or "upload.csv"
    parsed = parse_csv(filename, await file.read())
    if not parsed.can_import:
        detail = {
            "message": "CSV failed validation. Use /api/diagnoses/csv/validate for details.",
            "file_errors": parsed.file_errors,
            "missing_columns": parsed.missing_columns,
            "invalid_rows": len(parsed.invalid),
            "max_rows": MAX_ROWS,
        }
        raise HTTPException(status_code=422, detail=detail)

    diagnoses = [
        run_diagnosis(
            session,
            providers,
            sensors=row.sensors,
            source="csv",
            label=row.label,
            csv_filename=filename,
            csv_row=row.row,
            commit=False,
        )
        for row in parsed.valid
    ]
    # One flush for all rows: a per-row flush costs one database round trip each.
    session.flush()
    ids = [diagnosis.id for diagnosis in diagnoses]
    session.commit()
    return CsvImportResult(created=len(ids), ids=ids)


@router.get("/{diagnosis_id}", response_model=DiagnosisOut)
def get_diagnosis(diagnosis_id: int, session: Session = Depends(get_session)) -> DiagnosisOut:
    diagnosis = session.get(Diagnosis, diagnosis_id)
    if diagnosis is None:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    return to_detail(diagnosis)


@router.get("/{diagnosis_id}/report.pdf")
def get_report(diagnosis_id: int, session: Session = Depends(get_session)) -> Response:
    diagnosis = session.get(Diagnosis, diagnosis_id)
    if diagnosis is None:
        raise HTTPException(status_code=404, detail="Diagnosis not found")
    pdf = build_report(diagnosis)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="marineguard-diagnosis-{diagnosis.id}.pdf"'},
    )

