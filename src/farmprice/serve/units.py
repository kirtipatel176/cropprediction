"""Deterministic agricultural price unit conversion utilities.

Supports converting verified per-quintal (and per-kg) prices to:
- quintal (INR per quintal)
- 20kg (INR per 20 kg)
- kg (INR per kg)

Preserves original source prices and units, and refuses unsupported conversions
(e.g., per bag, per box, per number, local units) with an explicit explanation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

SUPPORTED_DISPLAY_UNITS = ("quintal", "20kg", "kg")

UNIT_DISPLAY_LABELS: dict[str, str] = {
    "quintal": "INR/quintal",
    "20kg": "INR/20 kg",
    "kg": "INR/kg",
}

_QUINTAL_ALIASES = {
    "rs./quintal",
    "rs/quintal",
    "inr/quintal",
    "inr per quintal",
    "quintal",
    "per quintal",
    "rs./qtl",
    "rs/qtl",
    "qtl",
    "100 kg",
    "100kg",
}

_KG_ALIASES = {
    "rs./kg",
    "rs/kg",
    "inr/kg",
    "inr per kg",
    "kg",
    "per kg",
    "kilogram",
}

_20KG_ALIASES = {
    "rs./20kg",
    "rs./20 kg",
    "inr/20 kg",
    "inr/20kg",
    "inr per 20 kg",
    "20kg",
    "20 kg",
    "per 20 kg",
    "per 20kg",
    "mann",
}


@dataclass(frozen=True)
class UnitConversionResult:
    """Result of converting a single price value between units."""

    value: Optional[float]
    raw_value: Optional[float]
    source_unit: str
    display_unit: str
    conversion_supported: bool
    conversion_applied: bool
    conversion_factor: Optional[float]
    reason: Optional[str] = None


def normalize_display_unit(unit: Optional[str]) -> str:
    """Normalize a requested display unit key to one of 'quintal', '20kg', 'kg'."""
    if not unit:
        return "quintal"
    cleaned = unit.strip().lower().replace("_", " ")
    if cleaned in _QUINTAL_ALIASES or cleaned == "quintal":
        return "quintal"
    if cleaned in _20KG_ALIASES or cleaned in {"20kg", "20 kg"}:
        return "20kg"
    if cleaned in _KG_ALIASES or cleaned == "kg":
        return "kg"
    raise ValueError(
        f"Unsupported display unit '{unit}'. Supported units: quintal, 20kg, kg."
    )


def _canonical_source_weight_kg(source_unit: Optional[str]) -> Optional[float]:
    """Return the verified weight in kg for a source unit, or None if unsupported."""
    if not source_unit:
        return None
    cleaned = source_unit.strip().lower()
    if cleaned in _QUINTAL_ALIASES:
        return 100.0
    if cleaned in _20KG_ALIASES:
        return 20.0
    if cleaned in _KG_ALIASES:
        return 1.0
    return None


def _target_weight_kg(target_unit: str) -> float:
    if target_unit == "quintal":
        return 100.0
    if target_unit == "20kg":
        return 20.0
    if target_unit == "kg":
        return 1.0
    raise ValueError(f"Unsupported target unit '{target_unit}'")


def convert_price(
    value: Optional[float],
    source_unit: Optional[str],
    target_unit: Optional[str] = "quintal",
) -> UnitConversionResult:
    """Convert a price deterministically while preserving raw values and provenance."""
    norm_target = normalize_display_unit(target_unit)
    raw_source = str(source_unit).strip() if source_unit else "Unknown"
    target_label = UNIT_DISPLAY_LABELS[norm_target]

    source_kg = _canonical_source_weight_kg(raw_source)
    if source_kg is None:
        return UnitConversionResult(
            value=round(float(value), 2) if value is not None else None,
            raw_value=round(float(value), 2) if value is not None else None,
            source_unit=raw_source,
            display_unit=raw_source,
            conversion_supported=False,
            conversion_applied=False,
            conversion_factor=None,
            reason=(
                f"Conversion from source unit '{raw_source}' to '{target_label}' "
                "is unsupported because no verified weight factor exists."
            ),
        )

    target_kg = _target_weight_kg(norm_target)
    factor = target_kg / source_kg
    applied = abs(factor - 1.0) > 1e-12

    converted = round(float(value) * factor, 2) if value is not None else None
    raw_rounded = round(float(value), 2) if value is not None else None

    return UnitConversionResult(
        value=converted,
        raw_value=raw_rounded,
        source_unit=raw_source,
        display_unit=target_label,
        conversion_supported=True,
        conversion_applied=applied,
        conversion_factor=factor,
        reason=None,
    )


def convert_price_record(
    record: dict[str, Any],
    target_unit: Optional[str] = "quintal",
    price_fields: tuple[str, ...] = ("min_price", "max_price", "modal_price"),
) -> dict[str, Any]:
    """Return a copy of a price/forecast dict with converted fields and unit metadata."""
    out = dict(record)
    source_unit = out.get("price_unit") or out.get("unit") or "Rs./Quintal"
    norm_target = normalize_display_unit(target_unit)

    probe = convert_price(out.get(price_fields[0]), source_unit, norm_target)
    out["source_price_unit"] = probe.source_unit
    out["display_unit"] = probe.display_unit
    out["requested_unit"] = UNIT_DISPLAY_LABELS[norm_target]
    out["conversion_supported"] = probe.conversion_supported
    out["conversion_applied"] = probe.conversion_applied
    out["conversion_factor"] = probe.conversion_factor
    if probe.reason:
        out["conversion_reason"] = probe.reason

    for field in price_fields:
        if field in out:
            raw_val = out[field]
            out[f"raw_{field}"] = round(float(raw_val), 2) if raw_val is not None else None
            conv = convert_price(raw_val, source_unit, norm_target)
            out[field] = conv.value

    return out
