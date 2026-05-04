"""Main diagnostic pipeline — orchestrates preprocessing → inference → formatting."""

import logging
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.config import settings
from backend.diagnostic.preprocessor import normalize_cbc, validate_cbc
from backend.diagnostic.result_formatter import DiagnosticResult, format_result
from backend.models.router import ModelRouter, ModelType

logger = logging.getLogger(__name__)

_router: ModelRouter | None = None


def get_router() -> ModelRouter:
    """Lazily initialize the model router (singleton per process)."""
    global _router
    if _router is None:
        _router = ModelRouter()
    return _router


async def run_diagnostic(
    raw_cbc: dict[str, float | None],
    patient_id: str,
    doctor_id: str,
    db: Session,
    model_type: ModelType = ModelType.AUTO,
) -> DiagnosticResult:
    """
    Execute the full diagnostic pipeline for a CBC sample.

    Flow:
        validate → normalize → route to model → format result → persist to DB

    Args:
        raw_cbc: Raw CBC input from the API request.
        patient_id: UUID string of the patient.
        doctor_id: UUID string of the requesting doctor.
        db: Active SQLAlchemy session.
        model_type: Which model to use for inference.

    Returns:
        DiagnosticResult with full diagnostic output.

    Raises:
        ValueError: If CBC validation fails.
        RuntimeError: If model inference fails.
    """
    diagnostic_id = str(uuid.uuid4())

    # 1. Validate
    validation = validate_cbc(raw_cbc)  # type: ignore[arg-type]
    if not validation.is_valid:
        logger.warning(
            "CBC validation failed: patient_id=%s errors=%s", patient_id, validation.errors
        )
        raise ValueError(f"Ошибка валидации CBC: {'; '.join(validation.errors)}")

    logger.info(
        "Starting diagnostic: diagnostic_id=%s doctor_id=%s patient_id=%s model=%s",
        diagnostic_id,
        doctor_id,
        patient_id,
        model_type.value,
    )

    # 2. Normalize
    clean_cbc: dict[str, float] = {k: float(v) for k, v in raw_cbc.items() if v is not None}
    normalized_cbc = normalize_cbc(clean_cbc)

    # 3. Inference
    start_ms = time.perf_counter()
    try:
        router = get_router()
        raw_output: dict[str, Any] = await router.predict(normalized_cbc, model_type)
    except Exception as exc:
        logger.error("Model inference failed: diagnostic_id=%s error=%s", diagnostic_id, exc)
        raise RuntimeError(f"Ошибка модели: {exc}") from exc
    processing_time_ms = (time.perf_counter() - start_ms) * 1000

    # 4. Format
    result = format_result(
        raw_model_output=raw_output,
        raw_cbc=clean_cbc,
        diagnostic_id=diagnostic_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        processing_time_ms=processing_time_ms,
    )

    # 5. Persist — logging is mandatory for medical audit
    _persist_result(result, clean_cbc, raw_output, db)

    return result


async def run_image_diagnostic(
    file_bytes: bytes,
    filename: str,
    patient_id: str,
    doctor_id: str,
    db: Session,
) -> tuple[DiagnosticResult, str | None]:
    """
    Execute the image-based diagnostic pipeline.

    Flow:
        save temp file → vision model inference + Grad-CAM → format → persist to DB

    Args:
        file_bytes: Raw bytes of the uploaded image.
        filename:   Original filename (for audit log).
        patient_id: UUID string of the patient.
        doctor_id:  UUID string of the requesting doctor.
        db:         Active SQLAlchemy session.

    Returns:
        (DiagnosticResult, gradcam_b64) where gradcam_b64 may be None.

    Raises:
        ValueError: If the uploaded file is not a supported image format.
        RuntimeError: If vision model inference fails.
    """
    ext = Path(filename).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp"}:
        raise ValueError(f"Неподдерживаемый формат изображения: {ext}")

    diagnostic_id = str(uuid.uuid4())

    logger.info(
        "Starting image diagnostic: diagnostic_id=%s doctor_id=%s patient_id=%s file=%s",
        diagnostic_id, doctor_id, patient_id, filename,
    )

    # Save to temp file (vision model needs a file path for PIL)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = Path(tmp.name)

        start_ms = time.perf_counter()
        try:
            router = get_router()
            raw_output, gradcam_b64 = router.vision_model.predict_image_with_gradcam(
                image_path=tmp_path
            )
            raw_output["model_type"] = "vision"
        except Exception as exc:
            logger.error(
                "Vision inference failed: diagnostic_id=%s error=%s", diagnostic_id, exc
            )
            raise RuntimeError(f"Ошибка vision модели: {exc}") from exc
        processing_time_ms = (time.perf_counter() - start_ms) * 1000

    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()

    # Format result (no CBC for image-only diagnostics)
    result = format_result(
        raw_model_output=raw_output,
        raw_cbc={},
        diagnostic_id=diagnostic_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        processing_time_ms=processing_time_ms,
    )

    # Persist — image filename stored in cbc_data for audit
    _persist_result(
        result,
        cbc_data={"input_type": "image", "filename": filename},
        raw_model_output=raw_output,
        db=db,
    )

    return result, gradcam_b64


def _persist_result(
    result: DiagnosticResult,
    cbc_data: dict[str, float],
    raw_model_output: dict[str, Any],
    db: Session,
) -> None:
    """Save diagnostic record to DB. Must not be skipped."""
    from backend.db.models import DiagnosticRecord

    record = DiagnosticRecord(
        id=uuid.UUID(result.diagnostic_id),
        patient_id=uuid.UUID(result.patient_id),
        doctor_id=uuid.UUID(result.doctor_id),
        cbc_data=cbc_data,
        leukemia_probability=result.leukemia_probability,
        leukemia_type=result.leukemia_type,
        confidence_score=result.confidence_score,
        risk_level=result.risk_level,
        recommendations=result.recommendations,
        raw_model_output=raw_model_output,
        model_type=result.model_type,
        model_version=result.model_version,
        processing_time_ms=result.processing_time_ms,
    )
    db.add(record)
    db.commit()
    logger.info(
        "Persisted diagnostic: id=%s risk=%s confidence=%.3f",
        result.diagnostic_id,
        result.risk_level,
        result.confidence_score,
    )
