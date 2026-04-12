"""Unit tests for result_formatter.py."""

import pytest

from backend.diagnostic.result_formatter import RISK_DESCRIPTIONS, format_result


SAMPLE_CBC = {
    "wbc": 45.2, "rbc": 2.8, "hgb": 88.0, "hct": 26.0,
    "plt": 65.0, "neut_pct": 12.0, "lymph_pct": 82.0,
    "mono_pct": 4.0, "eos_pct": 1.0, "baso_pct": 1.0,
}

SAMPLE_MODEL_OUTPUT = {
    "leukemia_probability": 0.85,
    "leukemia_type": "ALL",
    "risk_level": "HIGH",
    "confidence_score": 0.91,
    "key_findings": ["Elevated lymphocytes", "Thrombocytopenia"],
    "recommendations": "Срочно направьте на биопсию.",
    "model_type": "ollama",
    "model_version": "llama3.1:8b",
}


class TestFormatResult:
    def test_returns_correct_risk_level(self):
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-1",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=250.0,
        )
        assert result.risk_level == "HIGH"

    def test_confidence_score_present(self):
        """confidence_score must always be present — medical requirement."""
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-2",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=100.0,
        )
        assert result.confidence_score == 0.91

    def test_leukemia_type_label_mapped(self):
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-3",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=100.0,
        )
        assert result.leukemia_type == "ALL"
        assert "лимфобластный" in (result.leukemia_type_label or "")

    def test_risk_description_populated(self):
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-4",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=100.0,
        )
        assert result.risk_description == RISK_DESCRIPTIONS["HIGH"]

    def test_deviation_flags_computed(self):
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-5",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=100.0,
        )
        assert result.deviation_flags["wbc"] == "CRITICAL_HIGH"
        assert result.deviation_flags["plt"] == "CRITICAL_LOW"

    def test_model_version_preserved(self):
        result = format_result(
            raw_model_output=SAMPLE_MODEL_OUTPUT,
            raw_cbc=SAMPLE_CBC,
            diagnostic_id="test-id-6",
            patient_id="550e8400-e29b-41d4-a716-446655440000",
            doctor_id="550e8400-e29b-41d4-a716-446655440001",
            processing_time_ms=100.0,
        )
        assert result.model_version == "llama3.1:8b"
