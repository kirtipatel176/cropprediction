from unittest.mock import MagicMock

import pandas as pd
import pytest
import requests

from farmprice.ingest.prices import (
    DataGovInClient,
    fetch_prices,
    ingest_historical,
    load_raw_prices,
)


def _sample_config(raw_dir):
    return {
        "project": {"timezone": "Asia/Kolkata", "paths": {"raw_dir": str(raw_dir)}},
        "region": {
            "state": "Gujarat",
            "markets": [
                {"name": "Surat APMC", "district": "Surat"},
                {"name": "Rajkot(Veg.Sub Yard) APMC", "district": "Rajkot"},
            ],
        },
        "crops": [{"name": "Onion"}, {"name": "Potato"}],
        "ingestion": {
            "source": "mock",
            "historical_start_date": "2026-11-28",
            "historical_end_date": "2026-12-01",
            "retries": 3,
            "backoff_seconds": 0.0,
        },
    }


def test_historical_ingestion_multiple_crops_and_markets(tmp_path):
    cfg = _sample_config(tmp_path)
    calls = []

    class FakeClient:
        def report(self, start, end, commodity, state, district=None, market=None, progress=True):
            calls.append((commodity, market, str(start), str(end)))
            return pd.DataFrame(
                {
                    "State": [state],
                    "District": [district],
                    "Market": [market],
                    "Commodity": [commodity],
                    "Variety": ["Other"],
                    "Grade": ["FAQ"],
                    "Arrival_Date": ["01/12/2026"],
                    "Min_x0020_Price": [1000.0],
                    "Max_x0020_Price": [1500.0],
                    "Modal_x0020_Price": [1200.0],
                }
            )

    summary = ingest_historical(cfg, client=FakeClient(), incremental=True)
    assert len(calls) == 4  # 2 crops x 2 markets
    assert summary["total_rows"] == 4
    assert len(summary["saved_files"]) == 2
    onion_df = load_raw_prices(tmp_path / "prices" / "onion")
    assert len(onion_df) == 2
    assert set(onion_df["Market"]) == {"Surat APMC", "Rajkot(Veg.Sub Yard) APMC"}


def test_historical_ingestion_handles_empty_api_response(tmp_path):
    cfg = _sample_config(tmp_path)

    class EmptyClient:
        def report(self, **kwargs):
            return pd.DataFrame()

    summary = ingest_historical(cfg, client=EmptyClient(), incremental=True)
    assert summary["total_rows"] == 0
    assert summary["saved_files"] == []


def test_fetch_prices_retries_then_succeeds():
    attempts = {"count": 0}

    class FlakyClient:
        def report(self, **kwargs):
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise requests.Timeout("temporary timeout")
            return pd.DataFrame({"Modal_x0020_Price": [1250.0]})

    df = fetch_prices(
        commodity="Onion",
        state="Gujarat",
        start="2026-11-30",
        end="2026-12-01",
        client=FlakyClient(),
        retries=3,
        backoff_seconds=0.0,
    )
    assert attempts["count"] == 3
    assert len(df) == 1


def test_fetch_prices_raises_after_exhausting_retries():
    class BrokenClient:
        def report(self, **kwargs):
            raise RuntimeError("API down")

    with pytest.raises(RuntimeError, match="Failed to fetch prices"):
        fetch_prices(
            commodity="Onion",
            state="Gujarat",
            start="2026-11-30",
            end="2026-12-01",
            client=BrokenClient(),
            retries=2,
            backoff_seconds=0.0,
        )


def test_incremental_ingestion_prevents_duplicates(tmp_path):
    cfg = _sample_config(tmp_path)

    class IncrementalClient:
        def __init__(self, date_str):
            self.date_str = date_str

        def report(self, start, end, commodity, state, district=None, market=None, progress=True):
            return pd.DataFrame(
                {
                    "State": [state],
                    "District": [district],
                    "Market": [market],
                    "Commodity": [commodity],
                    "Variety": ["Other"],
                    "Grade": ["FAQ"],
                    "Arrival_Date": [self.date_str],
                    "Modal_x0020_Price": [1200.0],
                }
            )

    # First run loads up to 2026-11-30
    cfg["ingestion"]["historical_end_date"] = "2026-11-30"
    ingest_historical(cfg, client=IncrementalClient("30/11/2026"), incremental=True)

    # Second run advances to 2026-12-01 without duplicating 30/11/2026
    cfg["ingestion"]["historical_end_date"] = "2026-12-01"
    ingest_historical(cfg, client=IncrementalClient("01/12/2026"), incremental=True)

    # Third run on the same end date skips because data is already up to date
    third = ingest_historical(cfg, client=IncrementalClient("01/12/2026"), incremental=True)
    assert third["crops"]["Onion"]["skipped_up_to_date"] is True

    all_onion = load_raw_prices(tmp_path / "prices" / "onion")
    assert len(all_onion) == 4  # 2 markets x 2 unique days


def test_data_gov_in_client_pagination_and_date_filter(monkeypatch):
    pages = [
        {
            "total": 2,
            "records": [
                {
                    "State": "Gujarat",
                    "District": "Surat",
                    "Market": "Surat APMC",
                    "Commodity": "Onion",
                    "Arrival_Date": "01/12/2026",
                    "Modal_x0020_Price": "3250",
                }
            ],
        },
        {
            "total": 2,
            "records": [
                {
                    "State": "Gujarat",
                    "District": "Surat",
                    "Market": "Surat APMC",
                    "Commodity": "Onion",
                    "Arrival_Date": "01/01/2020",  # outside requested window
                    "Modal_x0020_Price": "1100",
                }
            ],
        },
    ]

    def fake_get(url, params=None, timeout=30):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = pages[params["offset"]]
        return resp

    monkeypatch.setattr("farmprice.ingest.prices.requests.get", fake_get)
    client = DataGovInClient(api_key="test-key", page_size=1, backoff_seconds=0.0)
    df = client.report(
        start="2026-11-01",
        end="2026-12-01",
        commodity="Onion",
        state="Gujarat",
        district="Surat",
        market="Surat APMC",
    )
    assert len(df) == 1
    assert df.iloc[0]["Arrival_Date"] == "01/12/2026"
