"""Diagnostic API routes."""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from jose import JWTError
from sqlalchemy.orm import Session

from backend.api.schemas.diagnostic import (
    DiagnosticHistoryResponse,
    DiagnosticListItem,
    DiagnosticRequest,
    DiagnosticResponse,
)
from backend.auth.jwt_handler import decode_token
from backend.db import get_db
from backend.db.models import DiagnosticRecord, Doctor
from backend.diagnostic.pipeline import run_diagnostic
from backend.models.router import ModelType

router = APIRouter(prefix="/diagnostic", tags=["diagnostic"])
logger = logging.getLogger(__name__)


def _get_current_doctor(
    token: str,
    db: Session,
) -> Doctor:
    """Extract and validate doctor from Bearer token."""
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен")
    doctor = db.query(Doctor).filter(Doctor.id == payload["sub"]).first()
    if not doctor or not doctor.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")
    return doctor


@router.post("/analyze", response_model=DiagnosticResponse, status_code=status.HTTP_201_CREATED)
async def analyze(
    body: DiagnosticRequest,
    authorization: str,
    db: Session = Depends(get_db),
) -> DiagnosticResponse:
    """
    Run leukemia screening on CBC data.

    Requires Authorization: Bearer <token> header.
    """
    token = authorization.removeprefix("Bearer ").strip()
    doctor = _get_current_doctor(token, db)

    try:
        model_type = ModelType(body.model_type)
    except ValueError:
        model_type = ModelType.AUTO

    # Validate patient_id is a valid UUID
    try:
        uuid.UUID(body.patient_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="patient_id должен быть валидным UUID",
        )

    raw_cbc = body.cbc.model_dump()

    try:
        result = await run_diagnostic(
            raw_cbc=raw_cbc,
            patient_id=body.patient_id,
            doctor_id=str(doctor.id),
            db=db,
            model_type=model_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    return DiagnosticResponse(
        diagnostic_id=result.diagnostic_id,
        patient_id=result.patient_id,
        leukemia_probability=result.leukemia_probability,
        leukemia_type=result.leukemia_type,
        leukemia_type_label=result.leukemia_type_label,
        confidence_score=result.confidence_score,
        risk_level=result.risk_level,
        risk_description=result.risk_description,
        key_findings=result.key_findings,
        recommendations=result.recommendations,
        deviation_flags=result.deviation_flags,
        model_type=result.model_type,
        model_version=result.model_version,
        processing_time_ms=result.processing_time_ms,
    )


@router.get("/history", response_model=DiagnosticHistoryResponse)
def get_history(
    authorization: str,
    db: Session = Depends(get_db),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DiagnosticHistoryResponse:
    """Return paginated diagnostic history for the authenticated doctor."""
    token = authorization.removeprefix("Bearer ").strip()
    doctor = _get_current_doctor(token, db)

    offset = (page - 1) * page_size
    total = (
        db.query(DiagnosticRecord)
        .filter(DiagnosticRecord.doctor_id == doctor.id)
        .count()
    )
    records = (
        db.query(DiagnosticRecord)
        .filter(DiagnosticRecord.doctor_id == doctor.id)
        .order_by(DiagnosticRecord.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    items = [
        DiagnosticListItem(
            diagnostic_id=str(r.id),
            patient_id=str(r.patient_id),
            risk_level=r.risk_level,
            confidence_score=r.confidence_score,
            leukemia_probability=r.leukemia_probability,
            leukemia_type=r.leukemia_type,
            model_type=r.model_type,
            created_at=r.created_at.isoformat(),
        )
        for r in records
    ]
    return DiagnosticHistoryResponse(total=total, items=items)


@router.get("/{diagnostic_id}", response_model=DiagnosticResponse)
def get_diagnostic(
    diagnostic_id: str,
    authorization: str,
    db: Session = Depends(get_db),
) -> DiagnosticResponse:
    """Fetch a single diagnostic result by ID."""
    token = authorization.removeprefix("Bearer ").strip()
    doctor = _get_current_doctor(token, db)

    record = db.query(DiagnosticRecord).filter(DiagnosticRecord.id == diagnostic_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Диагностика не найдена")
    if str(record.doctor_id) != str(doctor.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет доступа")

    from backend.diagnostic.preprocessor import compute_deviation_flags
    from backend.diagnostic.result_formatter import LEUKEMIA_TYPE_LABELS, RISK_DESCRIPTIONS

    return DiagnosticResponse(
        diagnostic_id=str(record.id),
        patient_id=str(record.patient_id),
        leukemia_probability=record.leukemia_probability,
        leukemia_type=record.leukemia_type,
        leukemia_type_label=LEUKEMIA_TYPE_LABELS.get(record.leukemia_type) if record.leukemia_type else None,
        confidence_score=record.confidence_score,
        risk_level=record.risk_level,
        risk_description=RISK_DESCRIPTIONS.get(record.risk_level, ""),
        key_findings=record.raw_model_output.get("key_findings", []),
        recommendations=record.recommendations or "",
        deviation_flags=compute_deviation_flags(record.cbc_data),
        model_type=record.model_type,
        model_version=record.model_version,
        processing_time_ms=record.processing_time_ms,
    )
