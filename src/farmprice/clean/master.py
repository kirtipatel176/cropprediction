"""Master dataset builder merging cleaned mandi prices, market coordinates, and weather."""

from __future__ import annotations

import argparse
import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.clean.coverage import build_coverage_report
from farmprice.clean.markets import (
    build_market_registry,
    normalize_commodity_name,
    normalize_market_name,
    normalize_state_name,
)
from farmprice.clean.prices_clean import clean_prices_with_audit
from farmprice.config import load_config
from farmprice.ingest.prices import load_raw_prices
from farmprice.ingest.weather import WEATHER_SOURCE_ID, fetch_weather_for_markets

logger = logging.getLogger(__name__)

MASTER_COLUMNS = [
    "date",
    "state",
    "district",
    "market",
    "market_id",
    "commodity",
    "variety",
    "grade",
    "min_price",
    "max_price",
    "modal_price",
    "arrivals",
    "rain_mm",
    "temperature_max",
    "temperature_min",
    "data_quality_flag",
    "price_source",
    "weather_source",
]


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_") or "unknown"


def merge_prices_and_weather(
    prices_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_registry: pd.DataFrame,
    price_source: str = "agmarknet_data_gov",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Left-join cleaned prices with verified markets and weather on (date, market_id).

    Uses validate='many_to_one' so weather records can never duplicate price rows.
    """
    if prices_df.empty:
        empty_master = pd.DataFrame(columns=MASTER_COLUMNS)
        stats = {
            "price_input_rows": 0,
            "master_output_rows": 0,
            "rows_with_weather": 0,
            "rows_missing_weather": 0,
            "unmatched_markets": 0,
            "duplicate_rows_after_merge": 0,
            "weather_match_pct": 0.0,
        }
        return empty_master, stats

    work = prices_df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work["price_source"] = price_source

    reg = market_registry[["market_id", "state", "market", "verification_status"]].drop_duplicates(
        "market_id"
    ).copy()
    reg["_state_key"] = reg["state"].astype(str).str.strip().str.casefold()
    reg["_market_key"] = reg["market"].astype(str).str.strip().str.casefold()

    work["_state_key"] = work["state"].astype(str).str.strip().str.casefold()
    work["_market_key"] = work["market"].astype(str).str.strip().str.casefold()

    # Resolve canonical market_id from market_registry by (state, market) so custom config IDs match
    merged = work.drop(columns=["market_id"], errors="ignore").merge(
        reg[["_state_key", "_market_key", "market_id", "verification_status"]].drop_duplicates(
            ["_state_key", "_market_key"]
        ),
        on=["_state_key", "_market_key"],
        how="left",
        validate="many_to_one",
    )
    if "market_id" in work.columns:
        merged["market_id"] = merged["market_id"].fillna(work["market_id"])
    merged = merged.drop(columns=["_state_key", "_market_key"])
    unmatched_markets = int(merged["verification_status"].isna().sum())

    if not weather_df.empty:
        w_dedup = (
            weather_df.copy()
            .assign(date=lambda d: pd.to_datetime(d["date"], errors="coerce").dt.normalize())
            .sort_values("date")
            .drop_duplicates(subset=["date", "market_id"], keep="last")
        )
        w_join = w_dedup[
            ["date", "market_id", "rain_mm", "temperature_max", "temperature_min", "weather_source"]
        ]
        merged = merged.merge(w_join, on=["date", "market_id"], how="left", validate="many_to_one")
    else:
        merged["rain_mm"] = pd.Series(pd.NA, index=merged.index, dtype="Float64")
        merged["temperature_max"] = pd.Series(pd.NA, index=merged.index, dtype="Float64")
        merged["temperature_min"] = pd.Series(pd.NA, index=merged.index, dtype="Float64")
        merged["weather_source"] = WEATHER_SOURCE_ID

    merged["weather_source"] = merged["weather_source"].fillna("unavailable")
    if "arrivals" not in merged.columns:
        merged["arrivals"] = pd.Series(pd.NA, index=merged.index, dtype="Float64")

    # Preserve exact schema order
    master = merged[MASTER_COLUMNS].sort_values(["date", "market", "commodity"]).reset_index(
        drop=True
    )

    has_weather = master["temperature_max"].notna() & master["rain_mm"].notna()
    rows_with_weather = int(has_weather.sum())
    total_rows = int(len(master))
    dup_after = int(
        master.duplicated(subset=["date", "market", "commodity", "variety", "grade"]).sum()
    )

    stats = {
        "price_input_rows": int(len(prices_df)),
        "master_output_rows": total_rows,
        "rows_with_weather": rows_with_weather,
        "rows_missing_weather": total_rows - rows_with_weather,
        "unmatched_markets": unmatched_markets,
        "duplicate_rows_after_merge": dup_after,
        "weather_match_pct": (
            round(rows_with_weather / total_rows * 100.0, 2) if total_rows else 0.0
        ),
    }
    return master, stats


def _build_missing_dates_summary(
    master_df: pd.DataFrame,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    if master_df.empty:
        return pd.DataFrame(
            columns=[
                "state",
                "district",
                "market",
                "commodity",
                "first_available_date",
                "last_available_date",
                "expected_calendar_days",
                "observed_dates",
                "market_holiday_sundays",
                "missing_mandi_reports",
                "missing_modal_prices",
                "missing_weather_rows",
                "data_coverage_pct",
            ]
        )

    cov = build_coverage_report(master_df, start_date=start_date, end_date=end_date)
    weather_missing_map = (
        master_df.assign(
            _missing_w=master_df["rain_mm"].isna() | master_df["temperature_max"].isna()
        )
        .groupby(["state", "district", "market", "commodity"], as_index=False)["_missing_w"]
        .sum()
    )
    merged = cov.merge(
        weather_missing_map,
        on=["state", "district", "market", "commodity"],
        how="left",
    ).rename(
        columns={
            "sunday_missing_dates": "market_holiday_sundays",
            "non_sunday_missing_dates": "missing_mandi_reports",
            "_missing_w": "missing_weather_rows",
        }
    )
    return merged[
        [
            "state",
            "district",
            "market",
            "commodity",
            "first_available_date",
            "last_available_date",
            "expected_calendar_days",
            "observed_dates",
            "market_holiday_sundays",
            "missing_mandi_reports",
            "missing_modal_prices",
            "missing_weather_rows",
            "data_coverage_pct",
        ]
    ]


def build_master_dataset(
    cfg: dict[str, Any],
    raw_path: Path | str | None = None,
    weather_df_override: pd.DataFrame | None = None,
    fetch_weather_live: bool = True,
) -> dict[str, Any]:
    """Run end-to-end Phase 2 cleaning, weather integration, master merge, and reporting."""
    paths_cfg = cfg["project"]["paths"]
    raw_dir = Path(paths_cfg["raw_dir"])
    interim_dir = Path(paths_cfg.get("interim_dir", "data/interim"))
    processed_dir = Path(paths_cfg.get("processed_dir", "data/processed"))
    reports_dir = Path(paths_cfg.get("reports_dir", "data/reports"))
    ing_cfg = cfg.get("ingestion", {})

    market_registry = build_market_registry(cfg)
    target_state = normalize_state_name(cfg["region"]["state"])
    target_crops = [normalize_commodity_name(c["name"]) for c in cfg.get("crops", [])]
    target_markets = [normalize_market_name(m["name"]) for m in cfg["region"].get("markets", [])]

    source_path = Path(raw_path) if raw_path else raw_dir
    raw_prices = load_raw_prices(source_path)

    # Filter raw records to configured pilot state, crops, and markets before audit
    if not raw_prices.empty:
        cleaned_all, audit = clean_prices_with_audit(
            raw_prices,
            expected_markets=target_markets,
            expected_commodities=target_crops,
            expected_unit=str(ing_cfg.get("expected_unit", "Rs./Quintal")),
            interim_dir=interim_dir,
        )
        pilot_mask = (
            (cleaned_all["state"].str.casefold() == target_state.strip().casefold())
            & (cleaned_all["commodity"].str.casefold().isin({c.casefold() for c in target_crops}))
            & (cleaned_all["market"].str.casefold().isin({m.casefold() for m in target_markets}))
        )
        cleaned_pilot = cleaned_all.loc[pilot_mask].reset_index(drop=True)
        pilot_clean_dir = interim_dir / "prices_clean"
        pilot_clean_dir.mkdir(parents=True, exist_ok=True)
        cleaned_pilot.to_parquet(pilot_clean_dir / "prices_clean_pilot.parquet", index=False)
    else:
        cleaned_pilot, audit = clean_prices_with_audit(
            pd.DataFrame(),
            expected_markets=target_markets,
            expected_commodities=target_crops,
            interim_dir=interim_dir,
        )

    start_dt = str(ing_cfg.get("historical_start_date", "2023-12-01"))
    # Open-Meteo historical archive lags ~1-2 days behind current wall clock; end_dt is configurable
    end_dt = str(ing_cfg.get("historical_end_date", "2026-12-01"))

    if weather_df_override is not None:
        weather_clean = weather_df_override.copy()
        weather_quality = pd.DataFrame(
            [
                {
                    "market_id": m["market_id"],
                    "market": m["market"],
                    "status": "override",
                    "expected_days": 0,
                    "observed_days": (
                        int(
                            weather_clean.loc[
                                weather_clean["market_id"] == m["market_id"], "date"
                            ].nunique()
                        )
                        if not weather_clean.empty
                        else 0
                    ),
                    "missing_rain_days": 0,
                    "missing_tmax_days": 0,
                    "missing_tmin_days": 0,
                    "coverage_pct": 100.0,
                    "weather_source": "override",
                }
                for _, m in market_registry.iterrows()
            ]
        )
    elif fetch_weather_live:
        weather_clean, weather_quality = fetch_weather_for_markets(
            market_registry=market_registry,
            start=start_dt,
            end=end_dt,
            raw_dir=raw_dir,
            interim_dir=interim_dir,
            timezone=str(cfg["project"].get("timezone", "Asia/Kolkata")),
            retries=int(ing_cfg.get("retries", 3)),
            backoff_seconds=float(ing_cfg.get("backoff_seconds", 1.0)),
        )
    else:
        cached_weather_path = interim_dir / "weather_clean" / "weather_clean.parquet"
        if cached_weather_path.exists():
            weather_clean = pd.read_parquet(cached_weather_path)
            cached_qual_path = reports_dir / "weather_quality_report.csv"
            weather_quality = (
                pd.read_csv(cached_qual_path) if cached_qual_path.exists() else pd.DataFrame()
            )
        else:
            weather_clean = pd.DataFrame()
            weather_quality = pd.DataFrame()

    price_source = str(ing_cfg.get("source", "data_gov_in"))
    master_df, merge_stats = merge_prices_and_weather(
        prices_df=cleaned_pilot,
        weather_df=weather_clean,
        market_registry=market_registry,
        price_source=price_source,
    )

    # Save processed Parquet outputs
    processed_dir.mkdir(parents=True, exist_ok=True)
    crop_dir = processed_dir / "crop_datasets"
    mkt_dir = processed_dir / "market_datasets"
    crop_dir.mkdir(parents=True, exist_ok=True)
    mkt_dir.mkdir(parents=True, exist_ok=True)

    master_path = processed_dir / "master_dataset.parquet"
    master_df.to_parquet(master_path, index=False)

    for old in crop_dir.glob("*.parquet"):
        old.unlink()
    for old in mkt_dir.glob("*.parquet"):
        old.unlink()

    for crop_name, grp in master_df.groupby("commodity"):
        grp.to_parquet(crop_dir / f"{_slugify(str(crop_name))}.parquet", index=False)
    for mkt_id, grp in master_df.groupby("market_id"):
        grp.to_parquet(mkt_dir / f"{_slugify(str(mkt_id))}.parquet", index=False)

    # Write all Phase 2 reports
    reports_dir.mkdir(parents=True, exist_ok=True)
    cleaning_report = pd.DataFrame([{**audit, "pilot_filtered_records": int(len(cleaned_pilot))}])
    cleaning_report.to_csv(reports_dir / "cleaning_report.csv", index=False)
    weather_quality.to_csv(reports_dir / "weather_quality_report.csv", index=False)
    pd.DataFrame([merge_stats]).to_csv(reports_dir / "merge_quality_report.csv", index=False)
    market_registry.to_csv(reports_dir / "market_mapping_report.csv", index=False)

    missing_dates_df = _build_missing_dates_summary(
        master_df, start_date=start_dt, end_date=end_dt
    )
    missing_dates_df.to_csv(reports_dir / "missing_dates_report.csv", index=False)

    summary_row = {
        "master_rows": int(len(master_df)),
        "distinct_dates": int(master_df["date"].nunique()) if not master_df.empty else 0,
        "distinct_markets": int(master_df["market"].nunique()) if not master_df.empty else 0,
        "distinct_commodities": int(master_df["commodity"].nunique()) if not master_df.empty else 0,
        "first_date": str(master_df["date"].min().date()) if not master_df.empty else None,
        "last_date": str(master_df["date"].max().date()) if not master_df.empty else None,
        "rows_with_weather": merge_stats["rows_with_weather"],
        "weather_match_pct": merge_stats["weather_match_pct"],
        "flagged_quality_rows": int((master_df["data_quality_flag"] != "ok").sum())
        if not master_df.empty
        else 0,
        "duplicate_rows_after_merge": merge_stats["duplicate_rows_after_merge"],
    }
    pd.DataFrame([summary_row]).to_csv(reports_dir / "final_dataset_summary.csv", index=False)

    return {
        "master_path": str(master_path),
        "master_rows": len(master_df),
        "audit": audit,
        "merge_stats": merge_stats,
        "summary": summary_row,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build FarmPrice Phase 2 master dataset")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--raw", default=None, help="Path to raw price file or directory")
    parser.add_argument(
        "--skip-weather-fetch",
        action="store_true",
        help="Skip live Open-Meteo API calls during master build",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    result = build_master_dataset(
        cfg=cfg,
        raw_path=args.raw,
        fetch_weather_live=not args.skip_weather_fetch,
    )
    print("Master dataset built:", result["master_path"], "rows=", result["master_rows"])


if __name__ == "__main__":
    main()
