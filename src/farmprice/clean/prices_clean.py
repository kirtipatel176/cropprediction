"""Standardize, deduplicate, normalize units, and align mandi price records."""

from __future__ import annotations

import logging
from collections.abc import Collection
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.clean.checks import KEY, flag_outliers, validate_prices
from farmprice.clean.markets import (
    make_market_id,
    normalize_commodity_name,
    normalize_district_name,
    normalize_market_name,
    normalize_state_name,
    normalize_text,
    normalize_variety_name,
)

logger = logging.getLogger(__name__)

# Centralized source-to-canonical column mapping supporting Agmarknet & data.gov.in exports.
COLUMN_MAP: dict[str, str] = {
    "Arrival_Date": "date",
    "arrival_date": "date",
    "State": "state",
    "state_name": "state",
    "District": "district",
    "district_name": "district",
    "Market": "market",
    "market_name": "market",
    "Commodity": "commodity",
    "cmdt_name": "commodity",
    "Variety": "variety",
    "variety_name": "variety",
    "Grade": "grade",
    "grade_name": "grade",
    "Min_Price": "min_price",
    "Max_Price": "max_price",
    "Modal_Price": "modal_price",
    "model_price": "modal_price",
    "Min_x0020_Price": "min_price",
    "Max_x0020_Price": "max_price",
    "Modal_x0020_Price": "modal_price",
    "Arrivals": "arrivals",
    "arrival_qty": "arrivals",
    "Unit": "unit",
    "unit_name_price": "unit",
}

CANONICAL_COLS = [
    "date",
    "state",
    "district",
    "market",
    "commodity",
    "variety",
    "grade",
    "min_price",
    "max_price",
    "modal_price",
    "arrivals",
    "unit",
]

# Multiplicative factors to normalize price units to Rs./Quintal (100 kg).
UNIT_TO_QUINTAL_FACTOR: dict[str, float] = {
    "rs./quintal": 1.0,
    "rs/quintal": 1.0,
    "inr/quintal": 1.0,
    "quintal": 1.0,
    "rs./100 kg": 1.0,
    "rs./kg": 100.0,
    "rs/kg": 100.0,
    "kg": 100.0,
    "rs./tonne": 0.1,
    "rs/tonne": 0.1,
    "rs./metric tonne": 0.1,
    "tonne": 0.1,
}


def standardize_columns(df: pd.DataFrame, column_map: dict[str, str] | None = None) -> pd.DataFrame:
    """Rename raw columns to canonical names and parse dates/numerics."""
    if df.empty:
        return pd.DataFrame(columns=CANONICAL_COLS)
    mapping = column_map or COLUMN_MAP
    out = df.rename(columns={k: v for k, v in mapping.items() if k in df.columns}).copy()
    if out.columns.duplicated().any():
        # Coalesce duplicate canonical columns (e.g. if both date and Arrival_Date existed)
        deduped_cols: dict[str, pd.Series] = {}
        for col_name in dict.fromkeys(out.columns):
            col_slice = out.loc[:, out.columns == col_name]
            if col_slice.shape[1] == 1:
                deduped_cols[col_name] = col_slice.iloc[:, 0]
            else:
                deduped_cols[col_name] = col_slice.bfill(axis=1).iloc[:, 0]
        out = pd.DataFrame(deduped_cols, index=out.index)
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"], dayfirst=True, format="mixed", errors="coerce")
    for col in ("min_price", "max_price", "modal_price", "arrivals"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def normalize_units(df: pd.DataFrame, target_unit: str = "Rs./Quintal") -> tuple[pd.DataFrame, int]:
    """Normalize known price units to Rs./Quintal while flagging unknown/missing units."""
    out = df.copy()
    if out.empty:
        out["unit"] = pd.Series(dtype=object)
        out["unit_normalized"] = pd.Series(dtype=bool)
        return out, 0

    if "unit" not in out.columns:
        out["unit"] = "unspecified"
        out["unit_normalized"] = False
        return out, 0

    converted = 0
    unit_norm_flags: list[bool] = []
    new_units: list[str] = []

    for idx, raw_u in out["unit"].items():
        u_clean = normalize_text(raw_u)
        factor = UNIT_TO_QUINTAL_FACTOR.get(u_clean.lower())
        if factor is not None:
            if factor != 1.0:
                for pcol in ("min_price", "max_price", "modal_price"):
                    if pcol in out.columns and pd.notna(out.at[idx, pcol]):
                        out.at[idx, pcol] = float(out.at[idx, pcol]) * factor
                converted += 1
            new_units.append(target_unit)
            unit_norm_flags.append(True)
        else:
            new_units.append(u_clean or "unspecified")
            unit_norm_flags.append(False)

    out["unit"] = new_units
    out["unit_normalized"] = unit_norm_flags
    return out, converted


def _compose_quality_flag(flagged_df: pd.DataFrame) -> pd.Series:
    flag_labels = [
        ("flag_invalid_date", "invalid_date"),
        ("flag_invalid_market", "invalid_market"),
        ("flag_invalid_commodity", "invalid_commodity"),
        ("flag_negative_price", "negative_price"),
        ("flag_zero_price", "zero_price"),
        ("flag_min_gt_modal", "min_gt_modal"),
        ("flag_modal_gt_max", "modal_gt_max"),
        ("flag_inconsistent_unit", "inconsistent_unit"),
        ("flag_missing_modal", "missing_modal"),
        ("flag_outlier", "outlier"),
    ]
    results: list[str] = []
    for idx in flagged_df.index:
        active = [
            label
            for col, label in flag_labels
            if col in flagged_df.columns and bool(flagged_df.at[idx, col])
        ]
        results.append("|".join(active) if active else "ok")
    return pd.Series(results, index=flagged_df.index, dtype=object)


def clean_prices(
    df: pd.DataFrame,
    column_map: dict[str, str] | None = None,
    expected_markets: Collection[str] | None = None,
    expected_commodities: Collection[str] | None = None,
    expected_unit: str = "Rs./Quintal",
) -> pd.DataFrame:
    """Standardize names, dates, and units, deduplicate on KEY, and flag anomalies.

    Abnormal price rows are preserved with `is_outlier` and `data_quality_flag`
    rather than silently deleted.
    """
    out = standardize_columns(df, column_map=column_map)
    if out.empty:
        out["is_outlier"] = pd.Series(dtype=bool)
        out["data_quality_flag"] = pd.Series(dtype=object)
        return out

    if "state" in out.columns:
        out["state"] = out["state"].map(normalize_state_name)
    else:
        out["state"] = ""
    if "district" in out.columns:
        out["district"] = out["district"].map(normalize_district_name)
    else:
        out["district"] = ""
    if "market" in out.columns:
        out["market"] = out["market"].map(normalize_market_name)
    else:
        out["market"] = ""
    if "commodity" in out.columns:
        out["commodity"] = out["commodity"].map(normalize_commodity_name)
    else:
        out["commodity"] = ""
    out["variety"] = (
        out["variety"].map(normalize_variety_name) if "variety" in out.columns else "Unknown"
    )
    out["grade"] = out["grade"].map(normalize_text) if "grade" in out.columns else ""
    if "arrivals" not in out.columns:
        out["arrivals"] = pd.Series(pd.NA, index=out.index, dtype="Float64")

    out, _ = normalize_units(out, target_unit=expected_unit)

    for col in KEY:
        if col not in out.columns:
            out[col] = ""

    out = out.sort_values("date").drop_duplicates(subset=KEY, keep="last").reset_index(drop=True)
    _, flagged = validate_prices(
        out,
        expected_markets=expected_markets,
        expected_commodities=expected_commodities,
        expected_unit=None if (out["unit"] == "unspecified").all() else expected_unit,
    )
    out["is_outlier"] = (
        out.groupby(["market", "commodity"], sort=False)["modal_price"]
        .transform(flag_outliers)
        .astype(bool)
    )
    flagged["flag_outlier"] = out["is_outlier"]
    out["data_quality_flag"] = _compose_quality_flag(flagged)
    out["market_id"] = [
        make_market_id(s, m) for s, m in zip(out["state"], out["market"])
    ]
    return out


def clean_prices_with_audit(
    df: pd.DataFrame,
    expected_markets: Collection[str] | None = None,
    expected_commodities: Collection[str] | None = None,
    expected_unit: str = "Rs./Quintal",
    interim_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run full cleaning pipeline and return (cleaned_df, audit_metrics)."""
    input_rows = int(len(df))
    standardized = standardize_columns(df)
    pre_summary, _ = validate_prices(
        standardized,
        expected_markets=expected_markets,
        expected_commodities=expected_commodities,
    )
    _, unit_conversions = normalize_units(standardized, target_unit=expected_unit)
    cleaned = clean_prices(
        df,
        expected_markets=expected_markets,
        expected_commodities=expected_commodities,
        expected_unit=expected_unit,
    )

    audit: dict[str, Any] = {
        "input_records": input_rows,
        "output_records": int(len(cleaned)),
        "duplicates_removed": max(0, input_rows - int(len(cleaned))),
        "invalid_dates": pre_summary["invalid_dates"],
        "negative_prices": pre_summary["negative_prices"],
        "zero_prices": pre_summary["zero_prices"],
        "min_gt_modal": pre_summary["min_gt_modal"],
        "modal_gt_max": pre_summary["modal_gt_max"],
        "missing_modal": pre_summary["missing_modal"],
        "unit_conversions": unit_conversions,
        "outliers_flagged": int(cleaned["is_outlier"].sum()) if not cleaned.empty else 0,
        "rows_with_quality_flags": int((cleaned["data_quality_flag"] != "ok").sum())
        if not cleaned.empty
        else 0,
    }

    if interim_dir is not None:
        out_dir = Path(interim_dir) / "prices_clean"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "prices_clean.parquet"
        cleaned.to_parquet(out_path, index=False)
        audit["interim_path"] = str(out_path)

    logger.info("Cleaned %d raw price rows -> %d deduplicated rows", input_rows, len(cleaned))
    return cleaned, audit


def build_daily_calendar(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """Reindex a single market-crop series to a contiguous daily calendar, marking gaps.

    Never forward-fills or interpolates target modal_price values.
    """
    if df.empty:
        out = df.copy()
        out["is_gap"] = pd.Series(dtype=bool)
        out["missing_reason"] = pd.Series(dtype=object)
        return out

    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col])
    work = work.sort_values(date_col).set_index(date_col)
    full_idx = pd.date_range(work.index.min(), work.index.max(), freq="D", name=date_col)
    reindexed = work.reindex(full_idx)
    reindexed["is_gap"] = reindexed["modal_price"].isna()

    reasons: list[str] = []
    for dt, is_gap in zip(reindexed.index, reindexed["is_gap"]):
        if not is_gap:
            reasons.append("observed")
        elif dt in work.index:
            reasons.append("missing_price_value")
        elif dt.dayofweek == 6:
            reasons.append("market_holiday")
        else:
            reasons.append("missing_mandi_report")
    reindexed["missing_reason"] = reasons
    return reindexed
