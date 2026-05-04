"""Pydantic schemas for the diagnostic API endpoints."""

from pydantic import BaseModel, Field, field_validator


class CBCInput(BaseModel):
    """Complete Blood Count values submitted by the doctor."""

    # Required fields
    wbc: float = Field(..., gt=0, le=500, description="Лейкоциты (10⁹/л)")
    rbc: float = Field(..., gt=0, le=15, description="Эритроциты (10¹²/л)")
    hgb: float = Field(..., gt=0, le=250, description="Гемоглобин (г/л)")
    hct: float = Field(..., gt=0, le=100, description="Гематокрит (%)")
    plt: float = Field(..., gt=0, le=3000, description="Тромбоциты (10⁹/л)")
    neut_pct: float = Field(..., ge=0, le=100, description="Нейтрофилы (%)")
    lymph_pct: float = Field(..., ge=0, le=100, description="Лимфоциты (%)")
    mono_pct: float = Field(..., ge=0, le=100, description="Моноциты (%)")
    eos_pct: float = Field(..., ge=0, le=100, description="Эозинофилы (%)")
    baso_pct: float = Field(..., ge=0, le=100, description="Базофилы (%)")

    @field_validator("neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct", mode="after")
    @classmethod
    def differential_sum_reasonable(cls, v: float) -> float:
        """Individual percentage must be ≤ 100."""
        if v > 100:
            raise ValueError("Дифференциал не может превышать 100%")
        return v


class DiagnosticRequest(BaseModel):
    patient_id: str = Field(..., description="UUID пациента")
    cbc: CBCInput
    model_type: str = Field(default="auto", description="ollama | proprietary | auto")
    notes: str | None = Field(default=None, max_length=1000)


class DeviationFlag(BaseModel):
    field: str
    status: str  # NORMAL | LOW | HIGH | CRITICAL_LOW | CRITICAL_HIGH


class DiagnosticResponse(BaseModel):
    diagnostic_id: str
    patient_id: str

    leukemia_probability: float
    leukemia_type: str | None
    leukemia_type_label: str | None
    confidence_score: float
    risk_level: str
    risk_description: str

    key_findings: list[str]
    recommendations: str
    deviation_flags: dict[str, str]

    model_type: str
    model_version: str
    processing_time_ms: float

    # Vision-only fields (None for CBC-based requests)
    gradcam_b64: str | None = Field(
        default=None,
        description="Base64-encoded PNG Grad-CAM heatmap (image requests only)",
    )


class DiagnosticListItem(BaseModel):
    diagnostic_id: str
    patient_id: str
    risk_level: str
    confidence_score: float
    leukemia_probability: float
    leukemia_type: str | None
    model_type: str
    created_at: str


class DiagnosticHistoryResponse(BaseModel):
    total: int
    items: list[DiagnosticListItem]
