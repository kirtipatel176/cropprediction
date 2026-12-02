"""Automated tests for Nationwide Commodity Catalogue, Cascading Geography,
Price Unit Conversion, Location-Aware Market Updates, and Date Ordering."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from farmprice.serve.api import create_app
from farmprice.serve.database import (
    CommodityMasterORM,
    DatabaseStore,
    ForecastEligibilityORM,
    GeoDistrictORM,
    GeoStateORM,
    MarketCoordinateORM,
    MarketMasterMetaORM,
    MarketORM,
)
from farmprice.serve.units import convert_price, convert_price_record


@pytest.fixture()
def upgrade_client(tmp_path: Path):
    db_path = tmp_path / "upgrade_test.db"
    store = DatabaseStore(f"sqlite:///{db_path}")

    with store.transaction() as sess:
        # States
        sess.add_all(
            [
                GeoStateORM(
                    lgd_code="24",
                    name="Gujarat",
                    state_type="State",
                    has_price_data=True,
                    district_count=2,
                    price_district_count=2,
                    market_count=2,
                    commodity_count=3,
                    record_count=100,
                ),
                GeoStateORM(
                    lgd_code="27",
                    name="Maharashtra",
                    state_type="State",
                    has_price_data=True,
                    district_count=1,
                    price_district_count=1,
                    market_count=1,
                    commodity_count=2,
                    record_count=50,
                ),
            ]
        )
        # Districts
        sess.add_all(
            [
                GeoDistrictORM(
                    district_lgd_code="24_surat",
                    state_name="Gujarat",
                    state_lgd_code="24",
                    district_name="Surat",
                    has_price_data=True,
                    record_count=60,
                    market_count=1,
                    commodity_count=2,
                ),
                GeoDistrictORM(
                    district_lgd_code="24_rajkot",
                    state_name="Gujarat",
                    state_lgd_code="24",
                    district_name="Rajkot",
                    has_price_data=True,
                    record_count=40,
                    market_count=1,
                    commodity_count=2,
                ),
                GeoDistrictORM(
                    district_lgd_code="27_nashik",
                    state_name="Maharashtra",
                    state_lgd_code="27",
                    district_name="Nashik",
                    has_price_data=True,
                    record_count=50,
                    market_count=1,
                    commodity_count=2,
                ),
            ]
        )
        # Markets + Coordinates + Meta
        markets = [
            ("gj_surat_apmc", "Surat", "Surat", "Gujarat", "24", "24_surat", 60),
            (
                "gj_rajkot_veg_sub_yard_apmc",
                "Rajkot (Veg.Sub Yard)",
                "Rajkot",
                "Gujarat",
                "24",
                "24_rajkot",
                40,
            ),
            ("mh_lasalgaon_apmc", "Lasalgaon", "Nashik", "Maharashtra", "27", "27_nashik", 50),
        ]
        for mid, name, dist, st, sid, did, cnt in markets:
            sess.add(MarketORM(market_id=mid, name=name, district=dist, state=st))
            sess.add(
                MarketCoordinateORM(
                    market_id=mid, latitude=21.0, longitude=72.0, verification_status="verified"
                )
            )
            sess.add(
                MarketMasterMetaORM(
                    market_id=mid,
                    original_market_name=name,
                    state_lgd_code=sid,
                    district_lgd_code=did,
                    commodity_count=2,
                    reporting_dates=10,
                    record_count=cnt,
                    first_date="2026-01-01",
                    last_date="2026-04-20",
                )
            )
        # Commodities (including one with no market data at Surat)
        sess.add_all(
            [
                CommodityMasterORM(
                    slug="onion",
                    original_name="Onion",
                    canonical_name="Onion",
                    category="Vegetables",
                    alias_names_json=json.dumps(["Kanda", "Pyaz"]),
                    varieties_json=json.dumps(["Red", "Nashik Red"]),
                    grades_json=json.dumps(["FAQ"]),
                    total_records=100,
                    valid_records=100,
                    first_date="2025-01-01",
                    last_date="2026-04-20",
                    state_count=2,
                    district_count=3,
                    market_count=3,
                    available_states_json=json.dumps(["Gujarat", "Maharashtra"]),
                    forecast_eligible=True,
                    is_pilot_crop=True,
                ),
                CommodityMasterORM(
                    slug="jeera",
                    original_name="Cumin Seed(Jeera)",
                    canonical_name="Cumin Seed(Jeera)",
                    category="Spices",
                    alias_names_json=json.dumps(["Jeera"]),
                    varieties_json=json.dumps(["Unjha"]),
                    grades_json=json.dumps(["FAQ"]),
                    total_records=40,
                    valid_records=40,
                    first_date="2025-01-01",
                    last_date="2026-04-18",
                    state_count=1,
                    district_count=1,
                    market_count=1,
                    available_states_json=json.dumps(["Gujarat"]),
                    forecast_eligible=False,
                    is_pilot_crop=False,
                ),
                CommodityMasterORM(
                    slug="coconut",
                    original_name="Coconut",
                    canonical_name="Coconut",
                    category="Fruits",
                    alias_names_json=json.dumps(["Nariyal"]),
                    varieties_json=json.dumps(["Other"]),
                    grades_json=json.dumps(["FAQ"]),
                    total_records=10,
                    valid_records=10,
                    first_date="2025-06-01",
                    last_date="2026-04-10",
                    state_count=1,
                    district_count=1,
                    market_count=1,
                    available_states_json=json.dumps(["Gujarat"]),
                    forecast_eligible=False,
                    is_pilot_crop=False,
                ),
            ]
        )
        sess.add(
            ForecastEligibilityORM(
                commodity_name="Onion",
                market_id="gj_surat_apmc",
                state_name="Gujarat",
                district_name="Surat",
                market_name="Surat",
                record_count=60,
                distinct_dates=60,
                eligible=True,
                status="eligible",
            )
        )

    master_df = pd.DataFrame(
        [
            {
                "date": "2026-04-18",
                "market_id": "gj_surat_apmc",
                "market": "Surat",
                "district": "Surat",
                "state": "Gujarat",
                "commodity": "Onion",
                "variety": "Red",
                "grade": "FAQ",
                "min_price": 1800.0,
                "max_price": 2200.0,
                "modal_price": 2000.0,
                "unit": "Rs./Quintal",
            },
            {
                "date": "2026-04-20",
                "market_id": "gj_surat_apmc",
                "market": "Surat",
                "district": "Surat",
                "state": "Gujarat",
                "commodity": "Onion",
                "variety": "Red",
                "grade": "FAQ",
                "min_price": 2000.0,
                "max_price": 2600.0,
                "modal_price": 2500.0,
                "unit": "Rs./Quintal",
            },
            {
                "date": "2026-04-19",
                "market_id": "gj_rajkot_veg_sub_yard_apmc",
                "market": "Rajkot (Veg.Sub Yard)",
                "district": "Rajkot",
                "state": "Gujarat",
                "commodity": "Onion",
                "variety": "Other",
                "grade": "FAQ",
                "min_price": 1700.0,
                "max_price": 2100.0,
                "modal_price": 1900.0,
                "unit": "Rs./Quintal",
            },
            {
                "date": "2026-04-20",
                "market_id": "mh_lasalgaon_apmc",
                "market": "Lasalgaon",
                "district": "Nashik",
                "state": "Maharashtra",
                "commodity": "Onion",
                "variety": "Nashik Red",
                "grade": "FAQ",
                "min_price": 2100.0,
                "max_price": 2700.0,
                "modal_price": 2400.0,
                "unit": "Rs./Quintal",
            },
            {
                "date": "2026-04-10",
                "market_id": "gj_rajkot_veg_sub_yard_apmc",
                "market": "Rajkot (Veg.Sub Yard)",
                "district": "Rajkot",
                "state": "Gujarat",
                "commodity": "Coconut",
                "variety": "Other",
                "grade": "FAQ",
                "min_price": 15.0,
                "max_price": 25.0,
                "modal_price": 20.0,
                "unit": "Per Number",
            },
        ]
    )

    app = create_app(store=store, master_df=master_df)
    return TestClient(app)


# --- Unit Conversion Tests (8, 9, 10, 11) ---
def test_quintal_to_20kg_and_kg_conversion():
    res_20 = convert_price(2500.0, "Rs./Quintal", "20kg")
    assert res_20.conversion_supported is True
    assert res_20.conversion_applied is True
    assert res_20.value == 500.0
    assert res_20.raw_value == 2500.0
    assert res_20.display_unit == "INR/20 kg"

    res_kg = convert_price(2500.0, "Rs./Quintal", "kg")
    assert res_kg.conversion_supported is True
    assert res_kg.conversion_applied is True
    assert res_kg.value == 25.0
    assert res_kg.raw_value == 2500.0
    assert res_kg.display_unit == "INR/kg"


def test_unsupported_unit_conversion_preserves_raw():
    res = convert_price(120.0, "Per Bag", "kg")
    assert res.conversion_supported is False
    assert res.conversion_applied is False
    assert res.value == 120.0
    assert res.display_unit == "Per Bag"
    assert res.reason is not None and "unsupported" in res.reason.lower()


def test_min_max_modal_record_conversion():
    rec = convert_price_record(
        {
            "min_price": 2000.0,
            "max_price": 2600.0,
            "modal_price": 2500.0,
            "price_unit": "Rs./Quintal",
        },
        target_unit="20kg",
    )
    assert rec["min_price"] == 400.0
    assert rec["max_price"] == 520.0
    assert rec["modal_price"] == 500.0
    assert rec["raw_min_price"] == 2000.0
    assert rec["raw_max_price"] == 2600.0
    assert rec["raw_modal_price"] == 2500.0
    assert rec["source_price_unit"] == "Rs./Quintal"


# --- Commodity Catalogue Tests (1, 2) ---
def test_commodity_catalogue_retrieval_search_and_pagination(upgrade_client: TestClient):
    r_all = upgrade_client.get("/api/v1/commodities", params={"page": 1, "page_size": 2})
    assert r_all.status_code == 200
    body = r_all.json()
    assert body["total"] == 3
    assert body["total_pages"] == 2
    assert len(body["items"]) == 2

    # Search by alias ("Kanda")
    r_search = upgrade_client.get("/api/v1/commodities", params={"search": "Kanda"})
    assert r_search.status_code == 200
    assert r_search.json()["total"] == 1
    assert r_search.json()["items"][0]["canonical_name"] == "Onion"

    # Market filter never hides commodities without market data; sets has_market_data=False
    r_mkt = upgrade_client.get(
        "/api/v1/commodities", params={"market_id": "gj_surat_apmc", "page_size": 50}
    )
    assert r_mkt.status_code == 200
    items = {i["canonical_name"]: i for i in r_mkt.json()["items"]}
    assert len(items) == 3
    assert items["Onion"]["has_market_data"] is True
    assert items["Onion"]["forecast_available"] is True
    assert items["Coconut"]["has_market_data"] is False


# --- Cascading Geography Tests (3, 4, 5, 6, 7) ---
def test_cascading_geography_and_market_id_consistency(upgrade_client: TestClient):
    r_states = upgrade_client.get("/api/v1/geography/states")
    assert r_states.status_code == 200
    assert r_states.json()["total"] == 2

    # Districts by state_id
    r_dist = upgrade_client.get("/api/v1/geography/districts", params={"state_id": "24"})
    assert r_dist.status_code == 200
    assert r_dist.json()["total"] == 2
    assert all(d["state_name"] == "Gujarat" for d in r_dist.json()["items"])

    # Markets by state_id + district_id
    r_mkts = upgrade_client.get(
        "/api/v1/markets", params={"state_id": "24", "district_id": "24_surat"}
    )
    assert r_mkts.status_code == 200
    assert r_mkts.json()["total"] == 1
    assert r_mkts.json()["items"][0]["market_id"] == "gj_surat_apmc"

    # Market detail by ID
    r_detail = upgrade_client.get("/api/v1/markets/gj_surat_apmc")
    assert r_detail.status_code == 200
    assert r_detail.json()["state_id"] == "24"
    assert r_detail.json()["district_id"] == "24_surat"


# --- Location-Aware Recent Updates, Date Ordering & Determinism (12-18) ---
def test_location_aware_recent_updates_and_units(upgrade_client: TestClient):
    # State-specific
    r_mh = upgrade_client.get(
        "/api/v1/prices/latest", params={"crop": "Onion", "state": "Maharashtra", "unit": "kg"}
    )
    assert r_mh.status_code == 200
    mh_items = r_mh.json()["items"]
    assert len(mh_items) == 1
    assert mh_items[0]["market"] == "Lasalgaon"
    assert mh_items[0]["modal_price"] == 24.0
    assert mh_items[0]["raw_modal_price"] == 2400.0

    # District-specific
    r_raj = upgrade_client.get(
        "/api/v1/prices/latest", params={"crop": "Onion", "district": "Rajkot", "unit": "20kg"}
    )
    assert r_raj.status_code == 200
    assert len(r_raj.json()["items"]) == 1
    assert r_raj.json()["items"][0]["market"] == "Rajkot (Veg.Sub Yard)"
    assert r_raj.json()["items"][0]["modal_price"] == 380.0

    # Market-specific with previous-observation price change
    r_surat = upgrade_client.get(
        "/api/v1/prices/latest",
        params={"crop": "Onion", "market_id": "gj_surat_apmc", "unit": "quintal"},
    )
    assert r_surat.status_code == 200
    s_items = r_surat.json()["items"]
    assert len(s_surat := s_items) == 1
    assert s_surat[0]["date"] == "2026-04-20"
    assert s_surat[0]["previous_modal_price"] == 2000.0
    assert s_surat[0]["price_change_pct"] == 25.0

    # Unsupported unit in API response
    r_coco = upgrade_client.get(
        "/api/v1/prices/latest",
        params={"crop": "Coconut", "market": "Rajkot (Veg.Sub Yard)", "unit": "kg"},
    )
    assert r_coco.status_code == 200
    c_item = r_coco.json()["items"][0]
    assert c_item["conversion_supported"] is False
    assert c_item["modal_price"] == 20.0
    assert c_item["display_unit"] == "Per Number"

    # Empty result (no random fallback)
    r_empty = upgrade_client.get(
        "/api/v1/prices/latest", params={"crop": "Jeera", "market_id": "gj_surat_apmc"}
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["total"] == 0
    assert r_empty.json()["items"] == []


def test_historical_date_ordering_missing_dates_and_determinism(upgrade_client: TestClient):
    r1 = upgrade_client.get(
        "/api/v1/prices/history",
        params={
            "crop": "Onion",
            "market_id": "gj_surat_apmc",
            "start_date": "2026-04-01",
            "end_date": "2026-04-30",
            "sort_dir": "asc",
        },
    )
    r2 = upgrade_client.get(
        "/api/v1/prices/history",
        params={
            "crop": "Onion",
            "market_id": "gj_surat_apmc",
            "start_date": "2026-04-01",
            "end_date": "2026-04-30",
            "sort_dir": "asc",
        },
    )
    assert r1.status_code == 200
    assert r1.json() == r2.json()  # Deterministic, no random data
    dates = [i["date"] for i in r1.json()["items"]]
    assert dates == ["2026-04-18", "2026-04-20"]

    # Missing date range returns clean empty result
    r_miss = upgrade_client.get(
        "/api/v1/prices/history",
        params={
            "crop": "Onion",
            "market_id": "gj_surat_apmc",
            "start_date": "2020-01-01",
            "end_date": "2020-01-31",
        },
    )
    assert r_miss.status_code == 200
    assert r_miss.json()["total"] == 0
    assert r_miss.json()["items"] == []
