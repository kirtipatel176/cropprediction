"""Phase 8 end-to-end integration: validation, reconciliation, reference masters, and coverage."""

from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from farmprice.clean.kaggle_validation import validate_standardized_records
from farmprice.clean.markets import (
    build_market_registry,
    make_market_id,
    normalize_market_name,
    normalize_state_name,
)
from farmprice.clean.schema_mapping import standardize_dataframe_schema
from farmprice.clean.source_reconciliation import reconcile_sources
from farmprice.config import load_config
from farmprice.ingest.prices import load_raw_prices

logger = logging.getLogger(__name__)


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(val).strip().lower()).strip("_") or "unknown"


def build_reference_masters(
    reconciled_gj: pd.DataFrame,
    cfg: dict[str, Any],
    ref_dir: Path = Path("data/reference"),
) -> dict[str, int]:
    """Create market_master, commodity_master, market_aliases, and variety_grade_mapping."""
    ref_dir.mkdir(parents=True, exist_ok=True)
    pilot_reg = build_market_registry(cfg)

    # Map normalized (state, market) -> pilot market_id + coordinates
    pilot_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for _, row in pilot_reg.iterrows():
        key = (str(row["state"]).casefold(), str(row["market"]).casefold())
        pilot_lookup[key] = dict(row)

    # 1. Market Master (all Gujarat markets observed + pilot 8 guaranteed first)
    mkt_rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    for _, row in pilot_reg.iterrows():
        key = (str(row["state"]).casefold(), str(row["market"]).casefold())
        seen_keys.add(key)
        mkt_rows.append(
            {
                "market_id": row["market_id"],
                "original_market_name": row["market"],
                "canonical_market_name": row["market"],
                "district": row["district"],
                "state": row["state"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "mapping_source": row["coordinate_source"],
                "verification_status": row["verification_status"],
            }
        )

    gj_mkts = (
        reconciled_gj[["state_name", "district_name", "market_name", "raw_market_name"]]
        .drop_duplicates(subset=["state_name", "market_name"])
        .sort_values(["state_name", "district_name", "market_name"])
    )
    for _, row in gj_mkts.iterrows():
        st = str(row["state_name"])
        mkt = str(row["market_name"])
        key = (st.casefold(), mkt.casefold())
        if key in seen_keys:
            continue
        seen_keys.add(key)
        mkt_rows.append(
            {
                "market_id": make_market_id(st, mkt),
                "original_market_name": str(row["raw_market_name"] or mkt),
                "canonical_market_name": mkt,
                "district": str(row["district_name"]),
                "state": st,
                "latitude": None,
                "longitude": None,
                "mapping_source": "agmarknet_kaggle_unverified",
                "verification_status": "unverified",
            }
        )

    market_master = pd.DataFrame(mkt_rows)
    market_master.to_csv(ref_dir / "market_master.csv", index=False)

    # 2. Market Aliases (every raw_market_name -> canonical market_name)
    aliases = (
        reconciled_gj[["state_name", "district_name", "raw_market_name", "market_name"]]
        .drop_duplicates()
        .sort_values(["state_name", "market_name", "raw_market_name"])
        .rename(
            columns={
                "state_name": "state",
                "district_name": "district",
                "raw_market_name": "original_market_name",
                "market_name": "canonical_market_name",
            }
        )
    )
    aliases["market_id"] = [
        pilot_lookup.get((s.casefold(), m.casefold()), {}).get(
            "market_id", make_market_id(s, m)
        )
        for s, m in zip(aliases["state"], aliases["canonical_market_name"])
    ]
    aliases["review_status"] = [
        "verified_pilot"
        if (s.casefold(), m.casefold()) in pilot_lookup
        else "auto_normalized_review"
        for s, m in zip(aliases["state"], aliases["canonical_market_name"])
    ]
    aliases.to_csv(ref_dir / "market_aliases.csv", index=False)

    # 3. Commodity Master
    cmdt_master = (
        reconciled_gj[["commodity_id", "commodity_name", "raw_commodity_name"]]
        .drop_duplicates()
        .sort_values(["commodity_name", "commodity_id"])
        .rename(
            columns={
                "commodity_name": "canonical_commodity_name",
                "raw_commodity_name": "original_commodity_name",
            }
        )
    )
    cmdt_master["is_pilot_crop"] = True
    cmdt_master.to_csv(ref_dir / "commodity_master.csv", index=False)

    # 4. Variety & Grade Mapping
    vg_map = (
        reconciled_gj[
            [
                "commodity_name",
                "raw_variety_name",
                "variety_name",
                "raw_grade_name",
                "grade_name",
            ]
        ]
        .value_counts()
        .rename("record_count")
        .reset_index()
        .sort_values(["commodity_name", "record_count"], ascending=[True, False])
    )
    vg_map.to_csv(ref_dir / "variety_grade_mapping.csv", index=False)

    return {
        "market_master_rows": int(len(market_master)),
        "market_aliases_rows": int(len(aliases)),
        "commodity_master_rows": int(len(cmdt_master)),
        "variety_grade_rows": int(len(vg_map)),
    }


def _longest_gap_days(dates: pd.Series) -> int:
    if len(dates) < 2:
        return 0
    sorted_d = pd.to_datetime(dates).sort_values().drop_duplicates()
    if len(sorted_d) < 2:
        return 0
    diffs = sorted_d.diff().dropna().dt.days
    return int(diffs.max())


def build_gujarat_and_national_coverage_reports(
    con: duckdb.DuckDBPyConnection,
    kaggle_glob: str,
    reconciled_gj: pd.DataFrame,
    pilot_df: pd.DataFrame,
    reports_dir: Path = Path("data/reports"),
) -> dict[str, int]:
    """Generate state, market, crop, daily, and missing-period coverage reports."""
    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. Nationwide state_coverage.csv via DuckDB
    state_cov = con.execute(
        f"""
        SELECT
            TRIM(State) AS state,
            MIN(Arrival_Date) AS first_observed_date,
            MAX(Arrival_Date) AS last_observed_date,
            COUNT(*) AS record_count,
            COUNT(DISTINCT Arrival_Date) AS distinct_reporting_dates,
            COUNT(DISTINCT District) AS distinct_districts,
            COUNT(DISTINCT Market) AS distinct_markets,
            COUNT(DISTINCT Commodity) AS distinct_commodities
        FROM read_parquet('{kaggle_glob}', union_by_name=true)
        GROUP BY TRIM(State)
        ORDER BY record_count DESC
        """
    ).df()
    state_cov.to_csv(reports_dir / "state_coverage.csv", index=False)

    # 2. Nationwide crop_coverage.csv via DuckDB
    crop_cov = con.execute(
        f"""
        SELECT
            TRIM(Commodity) AS commodity,
            MIN(Arrival_Date) AS first_observed_date,
            MAX(Arrival_Date) AS last_observed_date,
            COUNT(*) AS record_count,
            COUNT(DISTINCT Arrival_Date) AS distinct_reporting_dates,
            COUNT(DISTINCT State) AS distinct_states,
            COUNT(DISTINCT Market) AS distinct_markets
        FROM read_parquet('{kaggle_glob}', union_by_name=true)
        GROUP BY TRIM(Commodity)
        ORDER BY record_count DESC
        """
    ).df()
    crop_cov.to_csv(reports_dir / "crop_coverage.csv", index=False)

    # 3. Gujarat market_coverage.csv (per state, district, market, commodity, variety, grade)
    mkt_rows: list[dict[str, Any]] = []
    gj_work = reconciled_gj.copy()
    gj_work["_dt"] = pd.to_datetime(gj_work["arrival_date"])
    for keys, grp in gj_work.groupby(
        [
            "state_name",
            "district_name",
            "market_name",
            "commodity_name",
            "variety_name",
            "grade_name",
        ],
        sort=True,
    ):
        st, dist, mkt, cmdt, var, grd = keys
        n_dates = int(grp["_dt"].nunique())
        first_d = grp["_dt"].min()
        last_d = grp["_dt"].max()
        span_days = int((last_d - first_d).days) + 1
        mkt_rows.append(
            {
                "state": st,
                "district": dist,
                "market": mkt,
                "commodity": cmdt,
                "variety": var,
                "grade": grd,
                "first_observed_date": first_d.date().isoformat(),
                "last_observed_date": last_d.date().isoformat(),
                "record_count": int(len(grp)),
                "distinct_reporting_dates": n_dates,
                "longest_gap_days": _longest_gap_days(grp["_dt"]),
                "calendar_span_days": span_days,
                "continuity_pct": round(n_dates / span_days * 100.0, 2) if span_days else 0.0,
            }
        )
    mkt_cov = pd.DataFrame(mkt_rows)
    mkt_cov.to_csv(reports_dir / "market_coverage.csv", index=False)

    # 4. Daily coverage for 8 pilot markets (2001-2026)
    p_work = pilot_df.copy()
    p_work["_dt"] = pd.to_datetime(p_work["arrival_date"])
    daily_cov = (
        p_work.groupby(["arrival_date", "commodity_name"], as_index=False)
        .agg(markets_reporting=("market_name", "nunique"), record_count=("modal_price", "count"))
        .sort_values(["arrival_date", "commodity_name"])
    )
    daily_cov.to_csv(reports_dir / "daily_coverage.csv", index=False)

    # 5. Missing periods >= 7 days in 8 pilot markets (per market, commodity)
    gap_rows: list[dict[str, Any]] = []
    for (mkt, cmdt), grp in p_work.groupby(["market_name", "commodity_name"], sort=True):
        dates = grp["_dt"].sort_values().drop_duplicates().reset_index(drop=True)
        for i in range(1, len(dates)):
            gap = int((dates.iloc[i] - dates.iloc[i - 1]).days) - 1
            if gap >= 7:
                gap_rows.append(
                    {
                        "market": mkt,
                        "commodity": cmdt,
                        "gap_start": (dates.iloc[i - 1] + pd.Timedelta(days=1)).date().isoformat(),
                        "gap_end": (dates.iloc[i] - pd.Timedelta(days=1)).date().isoformat(),
                        "missing_calendar_days": gap,
                    }
                )
    missing_df = pd.DataFrame(gap_rows)
    missing_df.to_csv(reports_dir / "missing_periods.csv", index=False)

    return {
        "state_coverage_rows": int(len(state_cov)),
        "crop_coverage_rows": int(len(crop_cov)),
        "market_coverage_rows": int(len(mkt_cov)),
        "daily_coverage_rows": int(len(daily_cov)),
        "missing_periods_rows": int(len(missing_df)),
    }


def export_nationwide_partitioned_archive(
    con: duckdb.DuckDBPyConnection,
    kaggle_glob: str,
    out_dir: Path = Path("data/processed/nationwide_mandi"),
) -> None:
    """Export standardized nationwide archive partitioned by state_slug and year via DuckDB."""
    out_dir.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"""
        COPY (
            SELECT
                TRIM(State) AS state_name,
                TRIM(District) AS district_name,
                TRIM(Market) AS market_name,
                TRIM(Commodity) AS commodity_name,
                COALESCE(NULLIF(TRIM(Variety), ''), 'Unknown') AS variety_name,
                COALESCE(TRIM(Grade), '') AS grade_name,
                TRY_CAST(Arrival_Date AS DATE) AS arrival_date,
                CAST(Min_Price AS DOUBLE) AS min_price,
                CAST(Max_Price AS DOUBLE) AS max_price,
                CAST(Modal_Price AS DOUBLE) AS modal_price,
                Commodity_Code AS commodity_code,
                'Rs./Quintal' AS price_unit,
                'kaggle_mandi' AS source_name,
                CASE
                    WHEN TRY_CAST(Arrival_Date AS DATE) IS NULL
                        OR Modal_Price IS NULL OR Modal_Price <= 0
                        OR Min_Price < 0 OR Max_Price < 0 OR Max_Price < Min_Price THEN 'invalid'
                    WHEN Modal_Price < Min_Price OR Modal_Price > Max_Price THEN 'suspicious_bounds'
                    ELSE 'valid'
                END AS validation_status,
                LOWER(REGEXP_REPLACE(TRIM(State), '[^a-zA-Z0-9]+', '_', 'g')) AS state_slug,
                EXTRACT(YEAR FROM TRY_CAST(Arrival_Date AS DATE))::INT AS year
            FROM read_parquet('{kaggle_glob}', union_by_name=true)
            WHERE TRY_CAST(Arrival_Date AS DATE) IS NOT NULL
        ) TO '{out_dir}' (
            FORMAT PARQUET,
            PARTITION_BY (state_slug, year),
            COMPRESSION ZSTD,
            OVERWRITE_OR_IGNORE true
        )
        """
    )


def run_phase8_integration(
    cfg_path: str | None = None,
    skip_nationwide_export: bool = False,
) -> dict[str, Any]:
    """Execute Phase 8 Gujarat extraction, reconciliation, masters, and nationwide archive."""
    cfg = load_config(cfg_path)
    kaggle_glob = "data/raw/kaggle_mandi/parquet/*.parquet"

    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")

    logger.info("Extracting Gujarat 3-crop records from Kaggle archive via DuckDB...")
    kaggle_gj = con.execute(
        f"""
        SELECT State, District, Market, Commodity, Variety, Grade, Arrival_Date,
               CAST(Min_Price AS DOUBLE) AS Min_Price,
               CAST(Max_Price AS DOUBLE) AS Max_Price,
               CAST(Modal_Price AS DOUBLE) AS Modal_Price,
               Commodity_Code
        FROM read_parquet('{kaggle_glob}', union_by_name=true)
        WHERE lower(trim(State)) = 'gujarat'
          AND lower(trim(Commodity)) IN ('onion', 'potato', 'tomato')
        """
    ).df()
    std_kaggle = standardize_dataframe_schema(
        kaggle_gj, source_name="kaggle_mandi", source_file=kaggle_glob
    )

    hf_raw = load_raw_prices("data/raw/prices")
    std_hf = standardize_dataframe_schema(
        hf_raw, source_name="existing_hf_gujarat", source_file="data/raw/prices"
    )

    snap_raw = pd.read_csv(
        "data/raw/prices_snapshot_20261201.csv.gz", compression="gzip", low_memory=False
    )
    snap_gj = snap_raw[
        snap_raw["State"].astype(str).str.strip().str.lower().eq("gujarat")
        & snap_raw["Commodity"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["onion", "potato", "tomato"])
    ].copy()
    std_snap = standardize_dataframe_schema(
        snap_gj,
        source_name="data_gov_snapshot",
        source_file="data/raw/prices_snapshot_20261201.csv.gz",
    )

    combined = pd.concat([std_kaggle, std_hf, std_snap], ignore_index=True)
    validated, val_summary = validate_standardized_records(combined)
    reconciled_gj, rec_reports = reconcile_sources(validated)

    # Save reconciliation reports
    p8_rep = Path("data/reports/phase8")
    p8_rep.mkdir(parents=True, exist_ok=True)
    for name in (
        "exact_duplicates",
        "conflicts",
        "source_overlap",
        "unresolved_identity",
        "source_precedence",
    ):
        df_rep = rec_reports[name]
        if isinstance(df_rep, pd.DataFrame):
            df_rep.to_csv(p8_rep / f"{name}.csv", index=False)

    # Map pilot 8 market_ids
    pilot_reg = build_market_registry(cfg)
    pilot_id_map = {
        (
            normalize_state_name(r["state"]).casefold(),
            normalize_market_name(r["market"]).casefold(),
        ): r["market_id"]
        for _, r in pilot_reg.iterrows()
    }
    pilot_markets_set = {
        normalize_market_name(m["name"]).casefold() for m in cfg["region"].get("markets", [])
    }

    reconciled_gj["market_id"] = [
        pilot_id_map.get((s.casefold(), m.casefold()), mid)
        for s, m, mid in zip(
            reconciled_gj["state_name"],
            reconciled_gj["market_name"],
            reconciled_gj["market_id"],
        )
    ]

    # Save interim Gujarat datasets (Section 11)
    interim_dir = Path("data/interim")
    interim_dir.mkdir(parents=True, exist_ok=True)
    reconciled_gj.to_parquet(interim_dir / "gujarat_all_markets_3_crops.parquet", index=False)

    pilot_mask = reconciled_gj["market_name"].str.casefold().isin(pilot_markets_set)
    pilot_df = reconciled_gj.loc[pilot_mask].reset_index(drop=True)
    pilot_df.to_parquet(interim_dir / "gujarat_pilot_8_markets.parquet", index=False)

    # Reference masters (Section 10)
    ref_counts = build_reference_masters(reconciled_gj, cfg)

    # Coverage reports (Section 13)
    cov_counts = build_gujarat_and_national_coverage_reports(
        con=con,
        kaggle_glob=kaggle_glob,
        reconciled_gj=reconciled_gj,
        pilot_df=pilot_df,
    )

    # Nationwide partitioned Parquet archive (Section 12)
    if not skip_nationwide_export:
        logger.info("Exporting partitioned nationwide archive via DuckDB...")
        export_nationwide_partitioned_archive(con=con, kaggle_glob=kaggle_glob)

    return {
        "validation_summary": val_summary,
        "reconciliation_summary": rec_reports["summary"],
        "gujarat_all_markets_rows": int(len(reconciled_gj)),
        "gujarat_pilot_8_markets_rows": int(len(pilot_df)),
        "reference_counts": ref_counts,
        "coverage_counts": cov_counts,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Run Phase 8 data integration")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument(
        "--skip-nationwide-export",
        action="store_true",
        help="Skip exporting partitioned nationwide Parquet archive",
    )
    args = parser.parse_args()
    summary = run_phase8_integration(
        cfg_path=args.config, skip_nationwide_export=args.skip_nationwide_export
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
