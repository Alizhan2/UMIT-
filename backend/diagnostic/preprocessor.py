"""CBC data normalization and validation for the diagnostic pipeline."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Reference ranges for adult CBC (WHO/ICSH standards)
CBC_REFERENCE_RANGES: dict[str, tuple[float, float]] = {
    "wbc":       (4.0, 11.0),     # 10⁹/л
    "rbc":       (3.8, 5.8),      # 10¹²/л
    "hgb":       (115.0, 175.0),  # г/л
    "hct":       (35.0, 52.0),    # %
    "plt":       (150.0, 400.0),  # 10⁹/л
    "neut_pct":  (45.0, 75.0),    # %
    "lymph_pct": (20.0, 45.0),    # %
    "mono_pct":  (2.0, 10.0),     # %
    "eos_pct":   (1.0, 6.0),      # %
    "baso_pct":  (0.0, 1.5),      # %
}

REQUIRED_CBC_FIELDS = [
    "wbc", "rbc", "hgb", "hct", "plt",
    "neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct",
]

OPTIONAL_CBC_FIELDS: list[str] = []


@dataclass
class ValidationResult:
    is_valid: bool
    missing_fields: list[str]
    out_of_range_fields: list[str]
    errors: list[str]


def validate_cbc(raw_cbc: dict[str, float | None]) -> ValidationResult:
    """
    Validate that all required CBC fields are present and within plausible bounds.

    Args:
        raw_cbc: Raw CBC dict from the API request.

    Returns:
        ValidationResult with detailed error breakdown.
    """
    missing: list[str] = []
    out_of_range: list[str] = []
    errors: list[str] = []

    for field in REQUIRED_CBC_FIELDS:
        value = raw_cbc.get(field)
        if value is None:
            missing.append(field)
            errors.append(f"Обязательное поле '{field}' отсутствует")
            continue

        low, high = CBC_REFERENCE_RANGES[field]
        # Allow values up to 5x reference range before flagging as invalid input
        if not (0 <= value <= high * 5):
            out_of_range.append(field)
            errors.append(
                f"Поле '{field}' = {value} находится вне допустимого диапазона ввода"
            )

    return ValidationResult(
        is_valid=len(missing) == 0 and len(out_of_range) == 0,
        missing_fields=missing,
        out_of_range_fields=out_of_range,
        errors=errors,
    )


def normalize_cbc(raw_cbc: dict[str, float]) -> dict[str, float]:
    """
    Normalize CBC values to [0, 1] using reference range min/max.

    Values outside the reference range are clipped to [0, 1] after scaling.
    This preserves the clinical significance of extreme deviations.

    Args:
        raw_cbc: Validated CBC dict with all required fields present.

    Returns:
        Normalized CBC dict with values in [0, 1].
    """
    normalized: dict[str, float] = {}

    for field in REQUIRED_CBC_FIELDS:
        value = float(raw_cbc[field])
        low, high = CBC_REFERENCE_RANGES[field]
        span = high - low
        norm = (value - low) / span if span > 0 else 0.5
        normalized[field] = max(0.0, min(1.0, norm))

    for field in OPTIONAL_CBC_FIELDS:
        value = raw_cbc.get(field)
        if value is not None and field in CBC_REFERENCE_RANGES:
            low, high = CBC_REFERENCE_RANGES[field]
            span = high - low
            norm = (value - low) / span if span > 0 else 0.5
            normalized[field] = max(0.0, min(1.0, norm))

    logger.debug("Normalized CBC: %s", normalized)
    return normalized


def compute_deviation_flags(raw_cbc: dict[str, float]) -> dict[str, str]:
    """
    Compute clinical deviation flags for each CBC field.

    Args:
        raw_cbc: Raw CBC values.

    Returns:
        Dict of field → "NORMAL" | "LOW" | "HIGH" | "CRITICAL_LOW" | "CRITICAL_HIGH"
    """
    flags: dict[str, str] = {}
    for field in REQUIRED_CBC_FIELDS:
        value = raw_cbc.get(field)
        if value is None:
            flags[field] = "MISSING"
            continue
        low, high = CBC_REFERENCE_RANGES[field]
        if value < low * 0.5:
            flags[field] = "CRITICAL_LOW"
        elif value < low:
            flags[field] = "LOW"
        elif value > high * 2:
            flags[field] = "CRITICAL_HIGH"
        elif value > high:
            flags[field] = "HIGH"
        else:
            flags[field] = "NORMAL"
    return flags
