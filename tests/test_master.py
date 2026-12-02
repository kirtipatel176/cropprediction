from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd

from farmprice.clean.markets import build_market_registry
from farmprice.clean.master import MASTER_COLUMNS, build_master_dataset, merge_prices_and_weather
from farmprice.clean.prices_clean import clean_prices
from farmprice.ingest.weather import clean_weather, fetch_weather_for_markets


def _test_cfg(tmp_path: Path) -> dict:
    return {
        "project": {
            "timezone": "Asia/Kolkata",
            "paths": {
                "raw_dir": str(tmp_path / "raw"),
                "interim_dir": str(tmp_path / "interim"),
                "processed_dir": str(tmp_path / "processed"),
                "reports_dir": str(tmp_path / "reports"),
            },
        },
        "region": {
            "state": "Gujarat",
            "markets": [
                {
                    "id": "gj_surat_apmc",
                    "name": "Surat APMC",
                    "district": "Surat",
                    "lat": 21.19594,
                    "lon": 72.83023,
                    "coordinate_source": "open-meteo-geocoding",
                    "verification_status": "verified",
                },
                {
                    "id": "gj_unknown_apmc",
                    "name": "Unknown APMC",
                    "district": "Unknown",
                    "lat": 0.0,
                    "lon": 0.0,
                },
            ],
        },
        "crops": [{"name": "Onion"}, {"name": "Potato"}],
        "ingestion": {
            "source": "mock_source",
            "historical_start_date": "2026-11-30",
            "historical_end_date": "2026-12-01",
            "expected_unit": "Rs./Quintal",
            "retries": 2,
            "backoff_seconds": 0.0,
        },
    }


def test_market_registry_flags_unresolved_coordinates(tmp_path):
    reg = build_market_registry(_test_cfg(tmp_path))
    assert len(reg) == 2
    surat = reg[reg["market_id"] == "gj_surat_apmc"].iloc[0]
    unknown = reg[reg["market_id"] == "gj_unknown_apmc"].iloc[0]
    assert surat["verification_status"] == "verified"
    assert unknown["verification_status"] == "unresolved"
    assert pd.isna(unknown["latitude"])


def test_weather_normalization_and_market_fetch_mocked(tmp_path, monkeypatch):
    def fake_get(url, params=None, timeout=60):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {
            "daily": {
                "time": ["2026-11-30", "2026-12-01"],
                "precipitation_sum": [0.0, 2.4],
                "temperature_2m_max": [31.0, 32.0],
                "temperature_2m_min": [20.0, None],
                "temperature_2m_mean": [25.5, 26.0],
            }
        }
        return resp

    monkeypatch.setattr("farmprice.ingest.weather.requests.get", fake_get)
    reg = build_market_registry(_test_cfg(tmp_path))
    w_clean, w_qual = fetch_weather_for_markets(
        reg,
        start="2026-11-30",
        end="2026-12-01",
        raw_dir=tmp_path / "raw",
        interim_dir=tmp_path / "interim",
    )
    assert len(w_clean) == 2
    assert list(w_clean["weather_type"].unique()) == ["observed"]
    assert w_qual.loc[w_qual["market_id"] == "gj_surat_apmc", "status"].iloc[0] == "ok"
    assert (
        w_qual.loc[w_qual["market_id"] == "gj_unknown_apmc", "status"].iloc[0]
        == "unresolved_coordinates"
    )
    assert w_qual.loc[w_qual["market_id"] == "gj_surat_apmc", "missing_tmin_days"].iloc[0] == 1


def test_merge_prevents_duplicates_even_with_duplicate_weather(tmp_path):
    cfg = _test_cfg(tmp_path)
    reg = build_market_registry(cfg)
    raw_prices = pd.DataFrame(
        {
            "State": ["Gujarat", "Gujarat"],
            "District": ["Surat", "Surat"],
            "Market": ["Surat APMC", "Surat APMC"],
            "Commodity": ["Onion", "Potato"],
            "Variety": ["Other", "Local"],
            "Grade": ["FAQ", "FAQ"],
            "Arrival_Date": ["01/12/2026", "01/12/2026"],
            "Min_x0020_Price": [2000.0, 1000.0],
            "Max_x0020_Price": [2500.0, 1400.0],
            "Modal_x0020_Price": [2200.0, 1200.0],
        }
    )
    cleaned_prices = clean_prices(raw_prices)
    # Intentionally inject duplicate weather rows for the same date & market_id
    dup_weather = pd.concat(
        [
            clean_weather(
                pd.DataFrame(
                    {
                        "date": ["2026-12-01"],
                        "rain_mm": [0.0],
                        "tmax": [31.5],
                        "tmin": [20.5],
                    }
                ),
                market_id="gj_surat_apmc",
                market="Surat APMC",
            ),
            clean_weather(
                pd.DataFrame(
                    {
                        "date": ["2026-12-01"],
                        "rain_mm": [1.2],
                        "tmax": [32.6],
                        "tmin": [21.5],
                    }
                ),
                market_id="gj_surat_apmc",
                market="Surat APMC",
            ),
        ],
        ignore_index=True,
    )
    master, stats = merge_prices_and_weather(cleaned_prices, dup_weather, reg)
    assert len(master) == 2
    assert list(master.columns) == MASTER_COLUMNS
    assert stats["duplicate_rows_after_merge"] == 0
    assert stats["rows_with_weather"] == 2
    assert master["temperature_max"].iloc[0] == 32.6


def test_build_master_dataset_end_to_end_and_reproducible(tmp_path, monkeypatch):
    cfg = _test_cfg(tmp_path)
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "State": ["Gujarat", "Gujarat"],
            "District": ["Surat", "Surat"],
            "Market": ["Surat APMC", "Surat APMC"],
            "Commodity": ["Onion", "Potato"],
            "Variety": ["Other", "Local"],
            "Grade": ["FAQ", "FAQ"],
            "Arrival_Date": ["01/12/2026", "01/12/2026"],
            "Min_x0020_Price": [2000.0, 1000.0],
            "Max_x0020_Price": [2500.0, 1400.0],
            "Modal_x0020_Price": [2200.0, 1200.0],
        }
    ).to_csv(raw_dir / "sample.csv", index=False)

    def fake_get(url, params=None, timeout=60):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {
            "daily": {
                "time": ["2026-11-30", "2026-12-01"],
                "precipitation_sum": [0.0, 0.0],
                "temperature_2m_max": [31.0, 32.6],
                "temperature_2m_min": [20.0, 21.5],
                "temperature_2m_mean": [25.5, 27.0],
            }
        }
        return resp

    monkeypatch.setattr("farmprice.ingest.weather.requests.get", fake_get)

    res1 = build_master_dataset(cfg)
    df1 = pd.read_parquet(res1["master_path"])
    res2 = build_master_dataset(cfg)
    df2 = pd.read_parquet(res2["master_path"])

    pd.testing.assert_frame_equal(df1, df2)
    assert (tmp_path / "processed" / "crop_datasets" / "onion.parquet").exists()
    assert (tmp_path / "processed" / "market_datasets" / "gj_surat_apmc.parquet").exists()
    for rep in (
        "cleaning_report.csv",
        "weather_quality_report.csv",
        "merge_quality_report.csv",
        "missing_dates_report.csv",
        "market_mapping_report.csv",
        "final_dataset_summary.csv",
    ):
        assert (tmp_path / "reports" / rep).exists()
