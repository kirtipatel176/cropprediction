"""Crop-market coverage and data quality reporting."""

from __future__ import annotations

import argparse
from collections.abc import Collection
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.clean.checks import KEY, validate_prices
from farmprice.clean.markets import (
    normalize_commodity_name,
    normalize_district_name,
    normalize_market_name,
    normalize_state_name,
)
from farmprice.clean.prices_clean import COLUMN_MAP, standardize_columns
from farmprice.config import load_config
from farmprice.ingest.prices import load_raw_prices

COVERAGE_COLUMNS = [
    "state",
    "district",
    "market",
    "commodity",
    "first_available_date",
    "last_available_date",
    "total_records",
    "expected_calendar_days",
    "observed_dates",
    "missing_calendar_dates",
    "sunday_missing_dates",
    "non_sunday_missing_dates",
    "duplicate_records",
    "missing_modal_prices",
    "data_coverage_pct",
]


def _prepare_canonical(df: pd.DataFrame) -> pd.DataFrame:
    work = standardize_columns(df, column_map=COLUMN_MAP)
    if work.empty:
        return work
    normalizers = {
        "state": normalize_state_name,
        "district": normalize_district_name,
        "market": normalize_market_name,
        "commodity": normalize_commodity_name,
    }
    for col, fn in normalizers.items():
        if col not in work.columns:
            work[col] = ""
        else:
            work[col] = work[col].map(fn)
    return work


def build_coverage_report(
    df: pd.DataFrame,
    start_date: str | pd.Timestamp | None = None,
    end_date: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Compute per (state, district, market, commodity) temporal coverage metrics.

    Separates Sunday gaps (typical weekly mandi holiday) from non-Sunday missing days.
    """
    work = _prepare_canonical(df)
    if work.empty:
        return pd.DataFrame(columns=COVERAGE_COLUMNS)

    work["parsed_date"] = pd.to_datetime(
        work["date"], dayfirst=True, format="mixed", errors="coerce"
    )
    key_cols = [c for c in KEY if c in work.columns]
    rows: list[dict[str, Any]] = []

    for (state, district, market, commodity), grp in work.groupby(
        ["state", "district", "market", "commodity"], sort=True
    ):
        valid_dates = grp["parsed_date"].dropna()
        if valid_dates.empty:
            rows.append(
                {
                    "state": state,
                    "district": district,
                    "market": market,
                    "commodity": commodity,
                    "first_available_date": None,
                    "last_available_date": None,
                    "total_records": int(len(grp)),
                    "expected_calendar_days": 0,
                    "observed_dates": 0,
                    "missing_calendar_dates": 0,
                    "sunday_missing_dates": 0,
                    "non_sunday_missing_dates": 0,
                    "duplicate_records": int(grp.duplicated(key_cols).sum()) if key_cols else 0,
                    "missing_modal_prices": int(grp["modal_price"].isna().sum())
                    if "modal_price" in grp.columns
                    else int(len(grp)),
                    "data_coverage_pct": 0.0,
                }
            )
            continue

        first_dt = valid_dates.min().normalize()
        last_dt = valid_dates.max().normalize()
        win_start = pd.Timestamp(start_date).normalize() if start_date else first_dt
        win_end = pd.Timestamp(end_date).normalize() if end_date else last_dt
        if win_end < win_start:
            win_start, win_end = first_dt, last_dt

        expected_idx = pd.date_range(win_start, win_end, freq="D")
        observed_set = set(valid_dates.dt.normalize().unique())
        missing_dates = [dt for dt in expected_idx if dt not in observed_set]
        sunday_missing = sum(1 for dt in missing_dates if dt.dayofweek == 6)
        non_sunday_missing = len(missing_dates) - sunday_missing

        expected_days = len(expected_idx)
        observed_in_window = sum(1 for dt in expected_idx if dt in observed_set)
        cov_pct = round(observed_in_window / expected_days * 100.0, 2) if expected_days else 0.0

        rows.append(
            {
                "state": state,
                "district": district,
                "market": market,
                "commodity": commodity,
                "first_available_date": first_dt.date().isoformat(),
                "last_available_date": last_dt.date().isoformat(),
                "total_records": int(len(grp)),
                "expected_calendar_days": int(expected_days),
                "observed_dates": int(observed_in_window),
                "missing_calendar_dates": int(len(missing_dates)),
                "sunday_missing_dates": int(sunday_missing),
                "non_sunday_missing_dates": int(non_sunday_missing),
                "duplicate_records": int(grp.duplicated(key_cols).sum()) if key_cols else 0,
                "missing_modal_prices": int(grp["modal_price"].isna().sum())
                if "modal_price" in grp.columns
                else int(len(grp)),
                "data_coverage_pct": cov_pct,
            }
        )

    return pd.DataFrame(rows, columns=COVERAGE_COLUMNS)


def build_quality_report(
    df: pd.DataFrame,
    expected_markets: Collection[str] | None = None,
    expected_commodities: Collection[str] | None = None,
    expected_unit: str | None = None,
) -> pd.DataFrame:
    """Summarize data-quality flag counts per (state, district, market, commodity)."""
    work = _prepare_canonical(df)
    if work.empty:
        return pd.DataFrame(
            columns=[
                "state",
                "district",
                "market",
                "commodity",
                "total_records",
                "duplicates",
                "invalid_dates",
                "invalid_markets",
                "invalid_commodities",
                "negative_prices",
                "zero_prices",
                "min_gt_modal",
                "modal_gt_max",
                "inconsistent_units",
                "missing_modal",
                "outliers",
            ]
        )

    _, flagged = validate_prices(
        work,
        expected_markets=expected_markets,
        expected_commodities=expected_commodities,
        expected_unit=expected_unit,
    )
    flag_map = {
        "flag_duplicate": "duplicates",
        "flag_invalid_date": "invalid_dates",
        "flag_invalid_market": "invalid_markets",
        "flag_invalid_commodity": "invalid_commodities",
        "flag_negative_price": "negative_prices",
        "flag_zero_price": "zero_prices",
        "flag_min_gt_modal": "min_gt_modal",
        "flag_modal_gt_max": "modal_gt_max",
        "flag_inconsistent_unit": "inconsistent_units",
        "flag_missing_modal": "missing_modal",
        "flag_outlier": "outliers",
    }

    rows: list[dict[str, Any]] = []
    for (state, district, market, commodity), grp in flagged.groupby(
        ["state", "district", "market", "commodity"], sort=True
    ):
        row: dict[str, Any] = {
            "state": state,
            "district": district,
            "market": market,
            "commodity": commodity,
            "total_records": int(len(grp)),
        }
        for flag_col, out_col in flag_map.items():
            row[out_col] = int(grp[flag_col].sum()) if flag_col in grp.columns else 0
        rows.append(row)

    return pd.DataFrame(rows)


def generate_reports(
    raw_path: Path | str,
    reports_dir: Path | str = Path("data/reports"),
    state_filter: str | None = None,
    commodities_filter: Collection[str] | None = None,
    markets_filter: Collection[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    expected_unit: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Path]]:
    """Load raw prices, run coverage + quality validation, and write CSV reports."""
    raw_df = load_raw_prices(raw_path)
    work = _prepare_canonical(raw_df)

    if state_filter and not work.empty:
        target_state = normalize_state_name(state_filter).casefold()
        work = work[work["state"].str.casefold() == target_state]
    if commodities_filter and not work.empty:
        target_crops = {normalize_commodity_name(c).casefold() for c in commodities_filter}
        work = work[work["commodity"].str.casefold().isin(target_crops)]
    if markets_filter and not work.empty:
        target_mkts = {normalize_market_name(m).casefold() for m in markets_filter}
        work = work[work["market"].str.casefold().isin(target_mkts)]

    cov_df = build_coverage_report(work, start_date=start_date, end_date=end_date)
    qual_df = build_quality_report(
        work,
        expected_markets=markets_filter,
        expected_commodities=commodities_filter,
        expected_unit=expected_unit,
    )

    out_dir = Path(reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cov_path = out_dir / "coverage_report.csv"
    qual_path = out_dir / "data_quality_report.csv"
    cov_df.to_csv(cov_path, index=False)
    qual_df.to_csv(qual_path, index=False)

    return cov_df, qual_df, {"coverage_report": cov_path, "data_quality_report": qual_path}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate FarmPrice coverage and quality reports")
    parser.add_argument("--raw", default=None, help="Path to raw price file or directory")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument(
        "--use-window",
        action="store_true",
        help="Evaluate coverage across ingestion.historical_start_date..historical_end_date",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    configured_raw_dir = Path(cfg["project"]["paths"]["raw_dir"])
    raw_target = Path(args.raw) if args.raw else configured_raw_dir
    reports_dir = cfg["project"]["paths"].get("reports_dir", "data/reports")
    ing = cfg.get("ingestion", {})

    if not raw_target.exists():
        print(
            f"Raw price path not found: {raw_target}\n"
            f"Add historical files to {raw_target} or run without --raw to scan "
            f"{configured_raw_dir} (which contains prices_snapshot_20261201.csv.gz)."
        )
        raise SystemExit(1)

    if load_raw_prices(raw_target).empty:
        print(
            f"No raw price files found in: {raw_target}\n"
            f"Run historical ingestion first, or run without --raw to scan "
            f"{configured_raw_dir}."
        )
        raise SystemExit(1)

    cov_df, qual_df, paths = generate_reports(
        raw_path=raw_target,
        reports_dir=reports_dir,
        state_filter=cfg["region"]["state"],
        commodities_filter=[c["name"] for c in cfg.get("crops", [])],
        markets_filter=[m["name"] for m in cfg["region"].get("markets", [])],
        start_date=ing.get("historical_start_date") if args.use_window else None,
        end_date=ing.get("historical_end_date") if args.use_window else None,
        expected_unit=ing.get("expected_unit"),
    )
    print(f"Saved coverage report ({len(cov_df)} rows) -> {paths['coverage_report']}")
    print(f"Saved quality report  ({len(qual_df)} rows) -> {paths['data_quality_report']}")


if __name__ == "__main__":
    main()
