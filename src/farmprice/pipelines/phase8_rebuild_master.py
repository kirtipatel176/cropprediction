"""Phase 8 atomic master dataset rebuilder with backup, checksums, and weather join validation."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.clean.markets import build_market_registry
from farmprice.clean.master import MASTER_COLUMNS, merge_prices_and_weather
from farmprice.config import load_config


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_existing_master(
    master_path: Path = Path("data/processed/master_dataset.parquet"),
    backup_dir: Path = Path("backups"),
) -> dict[str, Any]:
    """Create a verified backup of the existing master dataset before replacement."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    if not master_path.exists():
        return {"backed_up": False, "reason": "No existing master_dataset.parquet"}

    df = pd.read_parquet(master_path)
    backup_path = backup_dir / "master_dataset_pre_phase8.parquet"
    shutil.copy2(master_path, backup_path)

    manifest = {
        "backed_up": True,
        "original_path": str(master_path),
        "backup_path": str(backup_path),
        "sha256": _sha256(backup_path),
        "row_count": int(len(df)),
        "columns": list(df.columns),
        "min_date": str(pd.to_datetime(df["date"]).min().date()) if not df.empty else None,
        "max_date": str(pd.to_datetime(df["date"]).max().date()) if not df.empty else None,
    }
    rep_dir = Path("data/reports/phase8")
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "master_backup_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def _compose_quality_flag(df: pd.DataFrame) -> pd.Series:
    flags: list[str] = []
    for val_stat, out_cls in zip(df["validation_status"], df["outlier_class"]):
        parts: list[str] = []
        if val_stat != "valid":
            parts.append(str(val_stat))
        if out_cls not in ("normal", ""):
            parts.append(str(out_cls))
        flags.append("|".join(parts) if parts else "ok")
    return pd.Series(flags, index=df.index, dtype="object")


def rebuild_pilot_master_atomic(
    cfg_path: str | None = None,
    pilot_parquet: Path = Path("data/interim/gujarat_pilot_8_markets.parquet"),
    weather_parquet: Path = Path("data/interim/weather_clean/weather_clean_2002_2026.parquet"),
    master_path: Path = Path("data/processed/master_dataset.parquet"),
) -> dict[str, Any]:
    """Rebuild the 8-market Gujarat pilot master dataset atomically after validation."""
    cfg = load_config(cfg_path)
    reg = build_market_registry(cfg)
    backup_info = backup_existing_master(master_path)

    pilot_raw = pd.read_parquet(pilot_parquet)
    weather_df = pd.read_parquet(weather_parquet)

    prices_canon = pd.DataFrame(
        {
            "date": pd.to_datetime(pilot_raw["arrival_date"]).dt.normalize(),
            "state": pilot_raw["state_name"],
            "district": pilot_raw["district_name"],
            "market": pilot_raw["market_name"],
            "market_id": pilot_raw["market_id"],
            "commodity": pilot_raw["commodity_name"],
            "variety": pilot_raw["variety_name"],
            "grade": pilot_raw["grade_name"],
            "min_price": pd.to_numeric(pilot_raw["min_price"], errors="coerce"),
            "max_price": pd.to_numeric(pilot_raw["max_price"], errors="coerce"),
            "modal_price": pd.to_numeric(pilot_raw["modal_price"], errors="coerce"),
            "arrivals": pd.Series(pd.NA, index=pilot_raw.index, dtype="Float64"),
            "data_quality_flag": _compose_quality_flag(pilot_raw),
        }
    )

    # Sort & preserve per-row source_name across merge
    prices_canon["_row_source"] = pilot_raw["source_name"].values
    master_df, merge_stats = merge_prices_and_weather(
        prices_df=prices_canon,
        weather_df=weather_df,
        market_registry=reg,
        price_source="reconciled_multi_source",
    )

    # Restore exact per-row price_source provenance
    src_lookup = prices_canon.set_index(
        ["date", "market", "commodity", "variety", "grade"]
    )["_row_source"]
    master_idx = pd.MultiIndex.from_frame(
        master_df[["date", "market", "commodity", "variety", "grade"]]
    )
    master_df["price_source"] = src_lookup.reindex(master_idx).values

    # Validation gates before atomic replacement
    assert list(master_df.columns) == MASTER_COLUMNS, "Master schema mismatch"
    assert merge_stats["duplicate_rows_after_merge"] == 0, "Duplicates detected after merge"
    assert merge_stats["unmatched_markets"] == 0, "Unmatched pilot markets detected"
    assert merge_stats["weather_match_pct"] >= 99.9, (
        f"Weather match too low: {merge_stats['weather_match_pct']}%"
    )

    tmp_path = master_path.with_suffix(".parquet.tmp")
    master_df.to_parquet(tmp_path, index=False)
    os.replace(tmp_path, master_path)

    # Update crop_datasets and market_datasets
    processed_dir = master_path.parent
    crop_dir = processed_dir / "crop_datasets"
    mkt_dir = processed_dir / "market_datasets"
    crop_dir.mkdir(parents=True, exist_ok=True)
    mkt_dir.mkdir(parents=True, exist_ok=True)

    for crop_name, grp in master_df.groupby("commodity"):
        tmp_c = crop_dir / f"{str(crop_name).lower()}.parquet.tmp"
        grp.to_parquet(tmp_c, index=False)
        os.replace(tmp_c, crop_dir / f"{str(crop_name).lower()}.parquet")

    for mkt_id, grp in master_df.groupby("market_id"):
        tmp_m = mkt_dir / f"{mkt_id}.parquet.tmp"
        grp.to_parquet(tmp_m, index=False)
        os.replace(tmp_m, mkt_dir / f"{mkt_id}.parquet")

    return {
        "backup": backup_info,
        "new_master_rows": int(len(master_df)),
        "new_master_sha256": _sha256(master_path),
        "distinct_dates": int(master_df["date"].nunique()),
        "min_date": str(master_df["date"].min().date()),
        "max_date": str(master_df["date"].max().date()),
        "merge_stats": merge_stats,
        "source_counts": master_df["price_source"].value_counts().to_dict(),
    }


if __name__ == "__main__":
    print(json.dumps(rebuild_pilot_master_atomic(), indent=2))
