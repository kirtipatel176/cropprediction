"""Integration tests against the downloaded Kaggle archive and rebuilt Phase 8 datasets."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

MANIFEST_PATH = Path("data/raw/kaggle_mandi/download_manifest.json")
MASTER_PATH = Path("data/processed/master_dataset.parquet")
PILOT_PATH = Path("data/interim/gujarat_pilot_8_markets.parquet")
GJ_ALL_PATH = Path("data/interim/gujarat_all_markets_3_crops.parquet")
NATIONWIDE_DIR = Path("data/processed/nationwide_mandi")


@pytest.mark.skipif(not MANIFEST_PATH.exists(), reason="Kaggle archive not downloaded locally")
def test_kaggle_manifest_and_outputs_integrity() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "success"
    assert manifest["parquet_files"] == 26
    assert manifest["total_rows"] > 75_000_000
    assert all(f["readable"] for f in manifest["files"] if f["is_parquet"])


@pytest.mark.skipif(not MASTER_PATH.exists(), reason="Master dataset not built locally")
def test_rebuilt_master_dataset_integrity() -> None:
    df = pd.read_parquet(MASTER_PATH)
    assert len(df) >= 90_000
    assert df["market_id"].nunique() == 8
    assert set(df["commodity"].unique()) == {"Onion", "Potato", "Tomato"}
    assert df.duplicated(subset=["date", "market", "commodity", "variety", "grade"]).sum() == 0
    assert df["rain_mm"].isna().sum() == 0
    assert df["temperature_max"].isna().sum() == 0


@pytest.mark.skipif(
    not PILOT_PATH.exists() or not GJ_ALL_PATH.exists(), reason="Interim datasets missing"
)
def test_gujarat_interim_and_nationwide_separation() -> None:
    pilot = pd.read_parquet(PILOT_PATH)
    gj_all = pd.read_parquet(GJ_ALL_PATH)
    assert pilot["market_name"].nunique() == 8
    assert gj_all["market_name"].nunique() > 8
    assert len(gj_all) > len(pilot)
    assert NATIONWIDE_DIR.exists()
    assert any(NATIONWIDE_DIR.rglob("*.parquet"))
