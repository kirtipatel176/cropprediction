"""Comprehensive record-level and DuckDB-scaled validation for Kaggle mandi archives."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SUPPORTED_CROPS = frozenset({"onion", "potato", "tomato"})

COMMODITY_ALIAS_MAP: dict[str, str] = {
    "onion": "Onion",
    "onion green": "Onion Green",
    "potato": "Potato",
    "tomato": "Tomato",
}


def standardize_pilot_commodity(name: Any) -> tuple[str, bool]:
    """Return (canonical_commodity_name, is_supported_pilot_crop) without merging distinct crops."""
    raw = "" if name is None or pd.isna(name) else str(name).strip()
    lowered = raw.lower()
    if lowered in {"onion", "potato", "tomato"}:
        return COMMODITY_ALIAS_MAP[lowered], True
    return raw, False


def classify_statistical_outliers(
    df: pd.DataFrame,
    group_cols: tuple[str, ...] = ("market_name", "commodity_name"),
    date_col: str = "arrival_date",
    price_col: str = "modal_price",
    window: int = 30,
    mad_k: float = 6.0,
) -> pd.Series:
    """Classify each row's outlier status without deleting records.

    Categories:
    - 'normal'
    - 'data_quality_error'
    - 'genuine_market_shock'
    - 'unusual_valid_observation'
    - 'uncertain_review'
    """
    if df.empty:
        return pd.Series(dtype="object", index=df.index)

    work = df.copy()
    work["_dt"] = pd.to_datetime(work[date_col], errors="coerce")
    work["_p"] = pd.to_numeric(work[price_col], errors="coerce")
    work["_min"] = (
        pd.to_numeric(work["min_price"], errors="coerce")
        if "min_price" in work.columns
        else np.nan
    )
    work["_max"] = (
        pd.to_numeric(work["max_price"], errors="coerce")
        if "max_price" in work.columns
        else np.nan
    )

    labels = pd.Series("normal", index=work.index, dtype="object")

    # Rule 1: Structural / impossible values -> data_quality_error
    bad_bounds = (
        work["_p"].isna()
        | (work["_p"] <= 0)
        | (work["_min"] < 0)
        | (work["_max"] < 0)
        | (work["_max"] < work["_min"])
    )
    labels.loc[bad_bounds] = "data_quality_error"

    # Rule 2: Rolling median + MAD + IQR + seasonal comparison per group
    valid_groups = [c for c in group_cols if c in work.columns]
    if valid_groups:
        work = work.sort_values(valid_groups + ["_dt"])
        grp = work.groupby(valid_groups, sort=False)["_p"]
    else:
        work = work.sort_values("_dt")
        grp = work["_p"]

    if valid_groups:
        roll_med = grp.transform(lambda s: s.rolling(window, min_periods=7).median())
        roll_mad = grp.transform(
            lambda s: (s - s.rolling(window, min_periods=7).median())
            .abs()
            .rolling(window, min_periods=7)
            .median()
        )
        q25 = grp.transform(lambda s: s.rolling(window, min_periods=7).quantile(0.25))
        q75 = grp.transform(lambda s: s.rolling(window, min_periods=7).quantile(0.75))
    else:
        roll_med = grp.rolling(window, min_periods=7).median()
        roll_mad = (grp - roll_med).abs().rolling(window, min_periods=7).median()
        q25 = grp.rolling(window, min_periods=7).quantile(0.25)
        q75 = grp.rolling(window, min_periods=7).quantile(0.75)

    iqr = (q75 - q25).where((q75 - q25) > 0)
    mad_thresh = mad_k * 1.4826 * roll_mad.where(roll_mad > 0)
    mad_outlier = ((work["_p"] - roll_med).abs() > mad_thresh).fillna(False)
    iqr_outlier = (
        (work["_p"] < (q25 - 3.0 * iqr)) | (work["_p"] > (q75 + 3.0 * iqr))
    ).fillna(False)

    # Seasonal median check (same calendar month across history)
    work["_month"] = work["_dt"].dt.month
    if valid_groups:
        seas_med = work.groupby(valid_groups + ["_month"], sort=False)["_p"].transform("median")
    else:
        seas_med = work.groupby("_month", sort=False)["_p"].transform("median")

    extreme_ratio = ((work["_p"] > 10.0 * seas_med) | (work["_p"] < 0.1 * seas_med)).fillna(False)
    consistent_bounds = (
        work["_min"].notna()
        & work["_max"].notna()
        & (work["_p"] >= work["_min"])
        & (work["_p"] <= work["_max"])
    )

    is_stat_outlier = (mad_outlier | iqr_outlier) & (~bad_bounds)
    labels.loc[is_stat_outlier & extreme_ratio & (~consistent_bounds)] = "data_quality_error"
    labels.loc[is_stat_outlier & (~extreme_ratio) & consistent_bounds & mad_outlier] = (
        "genuine_market_shock"
    )
    labels.loc[is_stat_outlier & (~extreme_ratio) & consistent_bounds & (~mad_outlier)] = (
        "unusual_valid_observation"
    )
    labels.loc[
        is_stat_outlier & (~consistent_bounds) & (~extreme_ratio)
    ] = "uncertain_review"

    return labels.reindex(df.index)


def validate_standardized_records(
    df: pd.DataFrame,
    min_valid_date: str = "2001-01-01",
    max_valid_date: str = "2026-12-31",
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Run non-destructive required-field, price, date, and outlier validation."""
    out = df.copy()
    if out.empty:
        return out, {
            "total_records": 0,
            "missing_required_fields": 0,
            "invalid_dates": 0,
            "out_of_range_dates": 0,
            "negative_prices": 0,
            "zero_modal_prices": 0,
            "max_lt_min": 0,
            "modal_outside_bounds": 0,
            "valid_records": 0,
        }

    # A. Required fields
    req_cols = [
        c
        for c in ("state_name", "district_name", "market_name", "commodity_name", "arrival_date")
        if c in out.columns
    ]
    missing_req = pd.Series(False, index=out.index)
    for col in req_cols:
        missing_req = missing_req | out[col].isna() | (out[col].astype(str).str.strip() == "")

    modal = pd.to_numeric(out["modal_price"], errors="coerce")
    min_p = pd.to_numeric(out["min_price"], errors="coerce")
    max_p = pd.to_numeric(out["max_price"], errors="coerce")

    missing_modal = modal.isna()
    out["flag_missing_required"] = missing_req | missing_modal

    # Explicit optional variety/grade defaults
    if "variety_name" in out.columns:
        out["variety_name"] = out["variety_name"].fillna("Unknown").replace("", "Unknown")
    if "grade_name" in out.columns:
        out["grade_name"] = out["grade_name"].fillna("")

    # B. Price validation
    out["flag_negative_price"] = (
        (modal < 0).fillna(False) | (min_p < 0).fillna(False) | (max_p < 0).fillna(False)
    )
    out["flag_zero_modal"] = (modal == 0).fillna(False)
    out["flag_max_lt_min"] = (max_p < min_p).fillna(False)
    out["flag_modal_outside_bounds"] = (
        ((modal < min_p) | (modal > max_p)).fillna(False)
    )

    # C. Date validation
    parsed_dt = pd.to_datetime(out["arrival_date"], errors="coerce")
    min_ts = pd.Timestamp(min_valid_date)
    max_ts = pd.Timestamp(max_valid_date)
    out["flag_invalid_date"] = parsed_dt.isna()
    out["flag_out_of_range_date"] = (
        (parsed_dt < min_ts) | (parsed_dt > max_ts)
    ).fillna(False)

    # D. Commodity pilot classification
    if "commodity_name" in out.columns:
        out["is_pilot_crop"] = (
            out["commodity_name"].astype(str).str.strip().str.lower().isin(SUPPORTED_CROPS)
        )

    # E. Outlier classification
    out["outlier_class"] = classify_statistical_outliers(out)

    is_invalid = (
        out["flag_missing_required"]
        | out["flag_negative_price"]
        | out["flag_zero_modal"]
        | out["flag_max_lt_min"]
        | out["flag_invalid_date"]
        | out["flag_out_of_range_date"]
    )
    out["validation_status"] = np.where(
        is_invalid,
        "invalid",
        np.where(out["flag_modal_outside_bounds"], "suspicious_bounds", "valid"),
    )

    summary = {
        "total_records": int(len(out)),
        "missing_required_fields": int(out["flag_missing_required"].sum()),
        "invalid_dates": int(out["flag_invalid_date"].sum()),
        "out_of_range_dates": int(out["flag_out_of_range_date"].sum()),
        "negative_prices": int(out["flag_negative_price"].sum()),
        "zero_modal_prices": int(out["flag_zero_modal"].sum()),
        "max_lt_min": int(out["flag_max_lt_min"].sum()),
        "modal_outside_bounds": int(out["flag_modal_outside_bounds"].sum()),
        "valid_records": int((out["validation_status"] == "valid").sum()),
    }
    return out, summary


def run_nationwide_validation_duckdb(
    parquet_glob: str | Path = "data/raw/kaggle_mandi/parquet/*.parquet",
    memory_limit: str = "2GB",
) -> dict[str, Any]:
    """Run vectorized DuckDB validation summary across the full nationwide Parquet archive."""
    import duckdb

    con = duckdb.connect()
    con.execute(f"SET memory_limit='{memory_limit}'")

    row = con.execute(
        f"""
        WITH base AS (
            SELECT
                State,
                District,
                Market,
                Commodity,
                TRY_CAST(Arrival_Date AS DATE) AS dt,
                CAST(Min_Price AS DOUBLE) AS min_p,
                CAST(Max_Price AS DOUBLE) AS max_p,
                CAST(Modal_Price AS DOUBLE) AS modal_p
            FROM read_parquet('{parquet_glob}', union_by_name=true)
        )
        SELECT
            COUNT(*) AS total_records,
            COUNT(*) FILTER (WHERE State IS NULL OR TRIM(State) = ''
                OR District IS NULL OR TRIM(District) = ''
                OR Market IS NULL OR TRIM(Market) = ''
                OR Commodity IS NULL OR TRIM(Commodity) = ''
                OR dt IS NULL
                OR modal_p IS NULL) AS missing_required_fields,
            COUNT(*) FILTER (WHERE dt IS NULL) AS invalid_dates,
            COUNT(*) FILTER (
                WHERE dt < DATE '2001-01-01' OR dt > DATE '2026-12-31'
            ) AS out_of_range_dates,
            COUNT(*) FILTER (WHERE min_p < 0 OR max_p < 0 OR modal_p < 0) AS negative_prices,
            COUNT(*) FILTER (WHERE modal_p = 0) AS zero_modal_prices,
            COUNT(*) FILTER (WHERE max_p < min_p) AS max_lt_min,
            COUNT(*) FILTER (WHERE modal_p < min_p OR modal_p > max_p) AS modal_outside_bounds,
            COUNT(*) FILTER (
                WHERE State IS NOT NULL AND TRIM(State) <> ''
                  AND District IS NOT NULL AND TRIM(District) <> ''
                  AND Market IS NOT NULL AND TRIM(Market) <> ''
                  AND Commodity IS NOT NULL AND TRIM(Commodity) <> ''
                  AND dt IS NOT NULL AND dt >= DATE '2001-01-01' AND dt <= DATE '2026-12-31'
                  AND modal_p IS NOT NULL AND modal_p > 0
                  AND (min_p IS NULL OR min_p >= 0)
                  AND (max_p IS NULL OR max_p >= 0)
                  AND (min_p IS NULL OR max_p IS NULL OR max_p >= min_p)
            ) AS valid_records
        FROM base
        """
    ).fetchone()

    keys = [
        "total_records",
        "missing_required_fields",
        "invalid_dates",
        "out_of_range_dates",
        "negative_prices",
        "zero_modal_prices",
        "max_lt_min",
        "modal_outside_bounds",
        "valid_records",
    ]
    return dict(zip(keys, [int(v) for v in row]))
