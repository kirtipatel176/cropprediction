"""Acceptance tests for complete Kaggle dataset integration across DB, API, and Parquet."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from farmprice.clean.geography import LGD_STATES_AND_UTS, resolve_lgd_state
from farmprice.serve.api import create_app


@pytest.fixture(scope="module")
def nationwide_client() -> TestClient:
    db_path = Path("data/farmprice.db")
    if not db_path.exists():
        pytest.skip("data/farmprice.db not present")
    app = create_app(database_url=f"sqlite:///{db_path}")
    return TestClient(app)


def test_lgd_36_states_and_uts_mapping() -> None:
    assert len(LGD_STATES_AND_UTS) == 36
    assert sum(1 for s in LGD_STATES_AND_UTS if s["type"] == "State") == 28
    assert sum(1 for s in LGD_STATES_AND_UTS if s["type"] == "Union Territory") == 8
    assert resolve_lgd_state("Uttrakhand")["name"] == "Uttarakhand"
    assert resolve_lgd_state("Chattisgarh")["name"] == "Chhattisgarh"
    assert resolve_lgd_state("Pondicherry")["name"] == "Puducherry"
    assert resolve_lgd_state("NCT of Delhi")["name"] == "Delhi"


def test_nationwide_commodities_complete_and_searchable(nationwide_client: TestClient) -> None:
    r = nationwide_client.get("/api/v1/commodities?page=1&page_size=50")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 380
    assert len(data["items"]) == 50

    r_rice = nationwide_client.get("/api/v1/commodities?search=rice")
    assert r_rice.status_code == 200
    assert r_rice.json()["total"] >= 1

    r_cats = nationwide_client.get("/api/v1/commodities/categories")
    assert r_cats.status_code == 200
    assert r_cats.json()["total"] >= 5


def test_nationwide_geography_states_and_districts(nationwide_client: TestClient) -> None:
    r_st = nationwide_client.get("/api/v1/geography/states")
    assert r_st.status_code == 200
    st_data = r_st.json()
    assert st_data["total"] == 36
    assert st_data["states_count"] == 28
    assert st_data["ut_count"] == 8
    assert st_data["with_price_data_count"] >= 33

    r_dist = nationwide_client.get("/api/v1/geography/districts?page=1&page_size=100")
    assert r_dist.status_code == 200
    assert r_dist.json()["total"] >= 640


def test_nationwide_markets_and_gujarat_pilot_preserved(nationwide_client: TestClient) -> None:
    r_mkts = nationwide_client.get("/api/v1/markets?page=1&page_size=50")
    assert r_mkts.status_code == 200
    assert r_mkts.json()["total"] >= 4000

    r_mh = nationwide_client.get("/api/v1/markets?state=Maharashtra&page=1&page_size=20")
    assert r_mh.status_code == 200
    assert r_mh.json()["total"] >= 300

    r_pilot = nationwide_client.get("/api/v1/markets/gj_dahod_veg_market_apmc")
    assert r_pilot.status_code == 200
    assert r_pilot.json()["verification_status"] == "verified"


def test_nationwide_historical_prices_and_coverage(nationwide_client: TestClient) -> None:
    r_cov = nationwide_client.get("/api/v1/coverage/india")
    assert r_cov.status_code == 200
    cov = r_cov.json()
    assert cov["total_imported_records"] >= 75_000_000
    assert cov["source_files_count"] == 52

    r_hist = nationwide_client.get(
        "/api/v1/prices/history?state=Punjab&commodity=Wheat&start_date=2024-04-01&end_date=2024-05-31&page_size=10"
    )
    assert r_hist.status_code == 200
    hist = r_hist.json()
    assert hist["total"] > 0
    assert len(hist["items"]) == 10


def test_analytics_ml_eligibility_and_admin(nationwide_client: TestClient) -> None:
    r_trend = nationwide_client.get(
        "/api/v1/analytics/trends?commodity=Onion&state=Maharashtra&granularity=yearly"
    )
    assert r_trend.status_code == 200
    assert len(r_trend.json()["points"]) >= 20

    r_elig = nationwide_client.get("/api/v1/ml/eligibility?state=Gujarat&commodity=Onion&page_size=5")
    assert r_elig.status_code == 200
    assert r_elig.json()["total"] >= 100

    r_src = nationwide_client.get("/api/v1/admin/sources")
    assert r_src.status_code == 200
    assert r_src.json()["total"] == 52
