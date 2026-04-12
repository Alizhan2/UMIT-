"""Formats raw model output into doctor-facing DiagnosticResult."""

import logging
from dataclasses import dataclass, field
from typing import Any

from backend.config import settings
from backend.diagnostic.preprocessor import compute_deviation_flags

logger = logging.getLogger(__name__)

RISK_DESCRIPTIONS = {
    "LOW": "Показатели крови в норме. Признаков лейкемии не обнаружено.",
    "MEDIUM": "Выявлены отклонения, требующие дополнительного обследования.",
    "HIGH": "Высокий риск лейкемии. Требуется срочная консультация гематолога.",
    "UNAVAILABLE": "Модель временно недоступна. Обратитесь к администратору.",
}

LEUKEMIA_TYPE_LABELS = {
    "ALL": "Острый лимфобластный лейкоз (ОЛЛ)",
    "AML": "Острый миелоидный лейкоз (ОМЛ)",
    "CLL": "Хронический лимфоцитарный лейкоз (ХЛЛ)",
    "CML": "Хронический миелоидный лейкоз (ХМЛ)",
}


@dataclass
class DiagnosticResult:
    """Structured result returned to the API and stored in the database."""

    diagnostic_id: str
    patient_id: str
    doctor_id: str

    # Core findings
    leukemia_probability: float
    leukemia_type: str | None
    leukemia_type_label: str | None
    confidence_score: float
    risk_level: str
    risk_description: str

    # Clinical detail
    key_findings: list[str]
    recommendations: str
    deviation_flags: dict[str, str]

    # Traceability — mandatory for medical audit
    model_type: str
    model_version: str
    processing_time_ms: float

    raw_cbc: dict[str, float] = field(default_factory=dict)


def format_result(
    raw_model_output: dict[str, Any],
    raw_cbc: dict[str, float],
    diagnostic_id: str,
    patient_id: str,
    doctor_id: str,
    processing_time_ms: float,
) -> DiagnosticResult:
    """
    Transform raw model output into a structured DiagnosticResult.

    Args:
        raw_model_output: Dict returned by ModelRouter.predict().
        raw_cbc: Original unvalidated CBC values from the request.
        diagnostic_id: UUID of the DiagnosticRecord row.
        patient_id: UUID of the patient (for audit only).
        doctor_id: UUID of the requesting doctor.
        processing_time_ms: Wall-clock processing time.

    Returns:
        DiagnosticResult ready for API serialization and DB storage.
    """
    risk_level = raw_model_output.get("risk_level", "UNAVAILABLE")
    leukemia_type = raw_model_output.get("leukemia_type")
    confidence = float(raw_model_output.get("confidence_score", 0.0))

    # Confidence must be present — this is a medical system
    if confidence == 0.0:
        logger.warning(
            "diagnostic_id=%s confidence_score is 0.0 — check model output", diagnostic_id
        )

    result = DiagnosticResult(
        diagnostic_id=diagnostic_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        leukemia_probability=float(raw_model_output.get("leukemia_probability", 0.0)),
        leukemia_type=leukemia_type,
        leukemia_type_label=LEUKEMIA_TYPE_LABELS.get(leukemia_type) if leukemia_type else None,
        confidence_score=confidence,
        risk_level=risk_level,
        risk_description=RISK_DESCRIPTIONS.get(risk_level, ""),
        key_findings=raw_model_output.get("key_findings", []),
        recommendations=raw_model_output.get("recommendations", ""),
        deviation_flags=compute_deviation_flags(raw_cbc),
        model_type=raw_model_output.get("model_type", "unknown"),
        model_version=raw_model_output.get("model_version", settings.MODEL_VERSION),
        processing_time_ms=processing_time_ms,
        raw_cbc=raw_cbc,
    )

    logger.info(
        "Formatted result: diagnostic_id=%s risk=%s confidence=%.3f model=%s",
        diagnostic_id,
        risk_level,
        confidence,
        result.model_type,
    )
    return result
