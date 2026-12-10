"""CSV test of the Model 1 production models (per-load bundle) on uploaded test files.

These endpoints never write Diagnosis rows. They use the same production models as diagnoses, and the
results are labelled illustrative in the response, with a note on in-sample use when rows come from the dataset.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import get_providers, get_session
from ..models import Evaluation
from ..schemas import EvaluationOut, EvaluationSummary
from ..serializers import to_evaluation_out, to_evaluation_summary
from ..services.csv_import import MAX_TEST_ROWS, parse_csv
from ..services.diagnosis import Providers
from ..services.evaluation import run_csv_test

router = APIRouter(prefix="/api/evaluations", tags=["evaluations"])


@router.get("", response_model=list[EvaluationSummary])
def list_evaluations(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> list[EvaluationSummary]:
    rows = session.scalars(
        select(Evaluation).order_by(Evaluation.created_at.desc(), Evaluation.id.desc()).limit(limit)
    ).all()
    return [to_evaluation_summary(r) for r in rows]


@router.post("/model1/csv", response_model=EvaluationOut, status_code=status.HTTP_201_CREATED)
async def run_model1_csv_test(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    providers: Providers = Depends(get_providers),
) -> EvaluationOut:
    detector = providers.anomaly
    state = detector.describe()
    if state["status"] != "available":
        raise HTTPException(status_code=503, detail=state["message"])

    filename = file.filename or "upload.csv"
    parsed = parse_csv(filename, await file.read(), test=True)
    if not parsed.can_import:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Test CSV failed validation. Fix the rows listed below and upload again.",
                "file_errors": parsed.file_errors,
                "missing_columns": parsed.missing_columns,
                "invalid_rows": len(parsed.invalid),
                "errors": [{"row": e.row, "errors": e.errors} for e in parsed.invalid[:50]],
                "max_rows": MAX_TEST_ROWS,
            },
        )

    result = run_csv_test(parsed.valid, detector)
    record = Evaluation(
        filename=filename,
        total_rows=len(parsed.valid),
        provider=detector.name,
        result=result,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return to_evaluation_out(record)


@router.get("/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: int, session: Session = Depends(get_session)) -> EvaluationOut:
    record = session.get(Evaluation, evaluation_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    return to_evaluation_out(record)
