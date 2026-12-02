"""Market coordinate registry and agricultural entity name standardization."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

STATE_ALIASES: dict[str, str] = {
    "keralam": "Kerala",
    "orissa": "Odisha",
    "pondicherry": "Puducherry",
    "uttaranchal": "Uttarakhand",
}

DISTRICT_ALIASES: dict[str, str] = {
    "banaskanth": "Banaskantha",
    "vadodara(baroda)": "Vadodara",
    "vadodara (baroda)": "Vadodara",
    "panchmahals": "Panchmahal",
}

COMMODITY_ALIASES: dict[str, str] = {
    "bhindi(ladies finger)": "Bhindi",
    "paddy(common)": "Paddy",
    "bengal gram(gram)(whole)": "Bengal Gram",
    "sesamum(sesame,gingelly,til)": "Sesamum",
}


def make_market_id(state: str, market: str) -> str:
    """Create a deterministic, filesystem-safe market identifier."""
    raw = f"{state}_{market}".strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", raw).strip("_") or "unknown_market"


def normalize_text(value: Any) -> str:
    """Collapse extra internal whitespace and strip surrounding spaces."""
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def normalize_state_name(value: Any) -> str:
    cleaned = normalize_text(value)
    return STATE_ALIASES.get(cleaned.lower(), cleaned)


def normalize_district_name(value: Any) -> str:
    cleaned = normalize_text(value)
    return DISTRICT_ALIASES.get(cleaned.lower(), cleaned)


def normalize_market_name(value: Any) -> str:
    """Normalize mandi name spacing and strip historical vs APMC-2.0 suffix drift."""
    cleaned = normalize_text(value)
    if not cleaned:
        return ""
    cleaned = re.sub(r"\s*\(\s*", " (", cleaned)
    cleaned = re.sub(r"\s*\)\s*", ") ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"\s+APMC$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def normalize_commodity_name(value: Any) -> str:
    cleaned = normalize_text(value)
    return COMMODITY_ALIASES.get(cleaned.lower(), cleaned)


def normalize_variety_name(value: Any) -> str:
    cleaned = normalize_text(value)
    return cleaned or "Unknown"


def is_valid_coordinates(lat: Any, lon: Any) -> bool:
    """Validate geographic bounds and reject placeholder (0.0, 0.0) coordinates."""
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    if pd.isna(lat_f) or pd.isna(lon_f):
        return False
    if lat_f == 0.0 and lon_f == 0.0:
        return False
    return -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0


def build_market_registry(cfg: dict[str, Any]) -> pd.DataFrame:
    """Build market coordinate registry from configuration with verification flags."""
    region = cfg.get("region", {})
    default_state = normalize_state_name(region.get("state", ""))
    rows: list[dict[str, Any]] = []

    for mkt in region.get("markets", []):
        name = normalize_market_name(mkt.get("name", ""))
        state = normalize_state_name(mkt.get("state", default_state))
        district = normalize_district_name(mkt.get("district", ""))
        lat = mkt.get("lat")
        lon = mkt.get("lon")
        source = str(mkt.get("coordinate_source") or "unverified")
        explicit_status = str(mkt.get("verification_status") or "").strip().lower()

        if is_valid_coordinates(lat, lon):
            status = (
                explicit_status
                if explicit_status in {"verified", "unresolved"}
                else "verified"
            )
            lat_val: float | None = float(lat)
            lon_val: float | None = float(lon)
        else:
            status = "unresolved"
            lat_val = None
            lon_val = None

        rows.append(
            {
                "market_id": str(mkt.get("id") or make_market_id(state, name)),
                "market": name,
                "district": district,
                "state": state,
                "latitude": lat_val,
                "longitude": lon_val,
                "coordinate_source": source if status == "verified" else "missing_or_invalid",
                "verification_status": status,
            }
        )

    return pd.DataFrame(
        rows,
        columns=[
            "market_id",
            "market",
            "district",
            "state",
            "latitude",
            "longitude",
            "coordinate_source",
            "verification_status",
        ],
    )
