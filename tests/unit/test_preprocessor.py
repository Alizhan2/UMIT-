"""Unit tests for CBC preprocessor — minimum 90% coverage required."""

import pytest

from backend.diagnostic.preprocessor import (
    REQUIRED_CBC_FIELDS,
    compute_deviation_flags,
    normalize_cbc,
    validate_cbc,
)

VALID_CBC = {
    "wbc": 7.5,
    "rbc": 4.5,
    "hgb": 140.0,
    "hct": 43.0,
    "plt": 250.0,
    "neut_pct": 60.0,
    "lymph_pct": 32.0,
    "mono_pct": 6.0,
    "eos_pct": 1.5,
    "baso_pct": 0.5,
}

HIGH_RISK_CBC = {
    "wbc": 45.2,
    "rbc": 2.8,
    "hgb": 88.0,
    "hct": 26.0,
    "plt": 65.0,
    "neut_pct": 12.0,
    "lymph_pct": 82.0,
    "mono_pct": 4.0,
    "eos_pct": 1.0,
    "baso_pct": 1.0,
}


class TestValidateCBC:
    def test_valid_cbc_passes(self):
        result = validate_cbc(VALID_CBC)
        assert result.is_valid
        assert result.missing_fields == []
        assert result.errors == []

    def test_missing_field_fails(self):
        incomplete = {k: v for k, v in VALID_CBC.items() if k != "wbc"}
        result = validate_cbc(incomplete)
        assert not result.is_valid
        assert "wbc" in result.missing_fields

    def test_none_field_treated_as_missing(self):
        cbc = {**VALID_CBC, "plt": None}
        result = validate_cbc(cbc)
        assert not result.is_valid
        assert "plt" in result.missing_fields

    def test_all_required_fields_covered(self):
        for field in REQUIRED_CBC_FIELDS:
            incomplete = {k: v for k, v in VALID_CBC.items() if k != field}
            result = validate_cbc(incomplete)
            assert not result.is_valid, f"Should fail without {field}"

    def test_extreme_but_valid_input(self):
        cbc = {**VALID_CBC, "wbc": 50.0}  # 5x normal but within 5x cap
        result = validate_cbc(cbc)
        assert result.is_valid


class TestNormalizeCBC:
    def test_normal_values_near_midpoint(self):
        normalized = normalize_cbc(VALID_CBC)
        # WBC 7.5 is near midpoint of [4, 11] → ~0.5
        assert 0.3 < normalized["wbc"] < 0.7

    def test_all_fields_in_zero_one_range(self):
        normalized = normalize_cbc(HIGH_RISK_CBC)
        for field, value in normalized.items():
            assert 0.0 <= value <= 1.0, f"{field}={value} out of [0,1]"

    def test_high_wbc_normalizes_above_one_clamped(self):
        cbc = {**VALID_CBC, "wbc": 200.0}  # extreme
        normalized = normalize_cbc(cbc)
        assert normalized["wbc"] == 1.0

    def test_low_value_clamped_to_zero(self):
        cbc = {**VALID_CBC, "hgb": 0.1}
        normalized = normalize_cbc(cbc)
        assert normalized["hgb"] == 0.0


class TestDeviationFlags:
    def test_normal_cbc_all_normal(self):
        flags = compute_deviation_flags(VALID_CBC)
        assert all(v == "NORMAL" for v in flags.values())

    def test_high_wbc_flagged_critical_high(self):
        cbc = {**VALID_CBC, "wbc": 45.0}  # > 11 * 2 = 22
        flags = compute_deviation_flags(cbc)
        assert flags["wbc"] == "CRITICAL_HIGH"

    def test_low_hgb_flagged(self):
        cbc = {**VALID_CBC, "hgb": 100.0}  # < 115
        flags = compute_deviation_flags(cbc)
        assert flags["hgb"] == "LOW"

    def test_critical_low_plt(self):
        cbc = {**VALID_CBC, "plt": 30.0}  # < 150 * 0.5 = 75
        flags = compute_deviation_flags(cbc)
        assert flags["plt"] == "CRITICAL_LOW"

    def test_missing_field_flagged(self):
        cbc = {k: v for k, v in VALID_CBC.items() if k != "mono_pct"}
        flags = compute_deviation_flags(cbc)
        assert flags["mono_pct"] == "MISSING"
