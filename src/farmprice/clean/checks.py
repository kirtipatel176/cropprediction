"""Quality checks, non-destructive validation, and past-only outlier flagging."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

import pandas as pd

from farmprice.clean.markets import normalize_commodity_name, normalize_market_name

KEY = ["date", "market", "commodity", "variety", "grade"]


def basic_checks(df: pd.DataFrame) -> dict[str, int]:
    """Return counts of common price table anomalies without mutating input."""
    if df.empty:
        return {
            "duplicates": 0,
            "min_gt_modal": 0,
            "modal_gt_max": 0,
            "non_positive": 0,
            "missing_modal": 0,
        }
    key_cols = [c for c in KEY if c in df.columns]
    return {
        "duplicates": int(df.duplicated(key_cols).sum()) if key_cols else 0,
        "min_gt_modal": int((df["min_price"] > df["modal_price"]).sum()),
        "modal_gt_max": int((df["modal_price"] > df["max_price"]).sum()),
        "non_positive": int((df["modal_price"] <= 0).sum()),
        "missing_modal": int(df["modal_price"].isna().sum()),
    }


def flag_outliers(s: pd.Series, window: int = 30, k: float = 6.0) -> pd.Series:
    """Flag outliers using only past/current values via rolling median and MAD."""
    if s.empty:
        return pd.Series(dtype=bool, index=s.index)
    med = s.rolling(window, min_periods=10).median()
    mad = (s - med).abs().rolling(window, min_periods=10).median()
    # Guard mad == 0 so constant plateaus do not flag normal small movements
    threshold = k * 1.4826 * mad.where(mad > 0)
    flagged = (s - med).abs() > threshold
    return flagged.fillna(False)


def validate_prices(
    df: pd.DataFrame,
    expected_markets: Collection[str] | None = None,
    expected_commodities: Collection[str] | None = None,
    expected_unit: str | None = None,
) -> tuple[dict[str, int], pd.DataFrame]:
    """Run comprehensive non-destructive validation and return (summary, flagged_df).

    Abnormal rows are flagged via `flag_*` boolean columns rather than deleted.
    """
    out = df.copy()
    if out.empty:
        summary = {
            "total_records": 0,
            "missing_values": 0,
            "duplicates": 0,
            "invalid_dates": 0,
            "invalid_markets": 0,
            "invalid_commodities": 0,
            "negative_prices": 0,
            "zero_prices": 0,
            "min_gt_modal": 0,
            "modal_gt_max": 0,
            "inconsistent_units": 0,
            "missing_modal": 0,
            "outliers": 0,
        }
        return summary, out

    parsed_dates = (
        pd.to_datetime(out["date"], dayfirst=True, format="mixed", errors="coerce")
        if "date" in out.columns
        else pd.Series(pd.NaT, index=out.index)
    )
    out["flag_invalid_date"] = parsed_dates.isna()

    key_cols = [c for c in KEY if c in out.columns]
    out["flag_duplicate"] = out.duplicated(key_cols, keep="first") if key_cols else False

    if expected_markets is not None and "market" in out.columns:
        valid_mkts = {normalize_market_name(m).casefold() for m in expected_markets}
        actual_mkts = out["market"].map(normalize_market_name).str.casefold()
        out["flag_invalid_market"] = ~actual_mkts.isin(valid_mkts)
    else:
        out["flag_invalid_market"] = (
            out["market"].isna() | (out["market"].astype(str).str.strip() == "")
            if "market" in out.columns
            else True
        )

    if expected_commodities is not None and "commodity" in out.columns:
        valid_crops = {normalize_commodity_name(c).casefold() for c in expected_commodities}
        actual_crops = out["commodity"].map(normalize_commodity_name).str.casefold()
        out["flag_invalid_commodity"] = ~actual_crops.isin(valid_crops)
    else:
        out["flag_invalid_commodity"] = (
            out["commodity"].isna() | (out["commodity"].astype(str).str.strip() == "")
            if "commodity" in out.columns
            else True
        )

    price_cols = [c for c in ("min_price", "max_price", "modal_price") if c in out.columns]
    numeric_prices = {c: pd.to_numeric(out[c], errors="coerce") for c in price_cols}

    if price_cols:
        neg_mask = pd.Series(False, index=out.index)
        zero_mask = pd.Series(False, index=out.index)
        for ser in numeric_prices.values():
            neg_mask = neg_mask | (ser < 0)
            zero_mask = zero_mask | (ser == 0)
        out["flag_negative_price"] = neg_mask.fillna(False)
        out["flag_zero_price"] = zero_mask.fillna(False)
    else:
        out["flag_negative_price"] = False
        out["flag_zero_price"] = False

    if "min_price" in numeric_prices and "modal_price" in numeric_prices:
        out["flag_min_gt_modal"] = (
            numeric_prices["min_price"] > numeric_prices["modal_price"]
        ).fillna(False)
    else:
        out["flag_min_gt_modal"] = False

    if "modal_price" in numeric_prices and "max_price" in numeric_prices:
        out["flag_modal_gt_max"] = (
            numeric_prices["modal_price"] > numeric_prices["max_price"]
        ).fillna(False)
    else:
        out["flag_modal_gt_max"] = False

    if "modal_price" in numeric_prices:
        out["flag_missing_modal"] = numeric_prices["modal_price"].isna()
    else:
        out["flag_missing_modal"] = True

    if expected_unit and "unit" in out.columns:
        unit_ser = out["unit"].dropna().astype(str).str.strip()
        bad_units = pd.Series(False, index=out.index)
        if not unit_ser.empty:
            bad_units.loc[unit_ser.index] = unit_ser != expected_unit
        out["flag_inconsistent_unit"] = bad_units
    elif "unit" in out.columns:
        distinct_units = out["unit"].dropna().astype(str).str.strip().nunique()
        out["flag_inconsistent_unit"] = distinct_units > 1
    else:
        out["flag_inconsistent_unit"] = False

    if "modal_price" in numeric_prices and {"market", "commodity"}.issubset(out.columns):
        work = out.assign(
            _parsed_date=parsed_dates, _modal=numeric_prices["modal_price"]
        ).sort_values("_parsed_date")
        outlier_flags = (
            work.groupby(["market", "commodity"], sort=False)["_modal"]
            .transform(flag_outliers)
            .astype(bool)
        )
        out["flag_outlier"] = outlier_flags.reindex(out.index).fillna(False)
    elif "modal_price" in numeric_prices:
        out["flag_outlier"] = flag_outliers(numeric_prices["modal_price"])
    else:
        out["flag_outlier"] = False

    core_cols = [
        c
        for c in ("date", "state", "district", "market", "commodity", "modal_price")
        if c in out.columns
    ]
    missing_cells = int(out[core_cols].isna().sum().sum()) if core_cols else 0

    summary: dict[str, Any] = {
        "total_records": int(len(out)),
        "missing_values": missing_cells,
        "duplicates": int(out["flag_duplicate"].sum()),
        "invalid_dates": int(out["flag_invalid_date"].sum()),
        "invalid_markets": int(out["flag_invalid_market"].sum()),
        "invalid_commodities": int(out["flag_invalid_commodity"].sum()),
        "negative_prices": int(out["flag_negative_price"].sum()),
        "zero_prices": int(out["flag_zero_price"].sum()),
        "min_gt_modal": int(out["flag_min_gt_modal"].sum()),
        "modal_gt_max": int(out["flag_modal_gt_max"].sum()),
        "inconsistent_units": int(out["flag_inconsistent_unit"].sum()),
        "missing_modal": int(out["flag_missing_modal"].sum()),
        "outliers": int(out["flag_outlier"].sum()),
    }
    return summary, out
