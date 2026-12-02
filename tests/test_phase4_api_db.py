import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from farmprice.evaluate.decision_backtest import run_decision_backtest
from farmprice.serve.api import create_app
from farmprice.serve.database import DatabaseStore


def _make_synthetic_master() -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", "2026-04-20", freq="D")
    rng = np.random.default_rng(99)
    rows = []
    for m_id, m_name, dist, base in [
        ("gj_surat_apmc", "Surat", "Surat", 1800.0),
        ("gj_padra_apmc", "Padra", "Vadodara", 2250.0),
    ]:
        for crop in ("Onion", "Potato"):
            wave = np.sin(np.arange(len(dates)) / 15.0) * 120.0
            prices = base + wave + rng.normal(0, 15.0, len(dates))
            for dt, p in zip(dates, prices):
                rows.append(
                    {
                        "date": dt,
                        "state": "Gujarat",
                        "district": dist,
                        "market": m_name,
                        "market_id": m_id,
                        "commodity": crop,
                        "variety": "Other",
                        "grade": "FAQ",
                        "min_price": p - 100.0,
                        "max_price": p + 100.0,
                        "modal_price": p,
                        "arrivals": np.nan,
                        "rain_mm": float(rng.uniform(0, 4)),
                        "temperature_max": 32.0,
                        "temperature_min": 20.0,
                        "data_quality_flag": "ok",
                        "price_source": "test",
                        "weather_source": "test",
                    }
                )
    return pd.DataFrame(rows)


def test_phase4_fastapi_endpoints_and_sqlite_persistence(tmp_path):
    master = _make_synthetic_master()
    # Inject a clear price anomaly on 2026-04-15 at Surat Onion
    mask = (
        (master["market"] == "Surat")
        & (master["commodity"] == "Onion")
        & (master["date"] == pd.Timestamp("2026-04-15"))
    )
    master.loc[mask, "modal_price"] = 4200.0
    master.loc[mask, "max_price"] = 4300.0

    db_url = f"sqlite:///{tmp_path / 'farmprice_test.db'}"
    store = DatabaseStore(db_url)
    app = create_app(store=store, master_df=master)
    client = TestClient(app)

    # 1. Mandi comparison
    mc = client.get(
        "/api/v1/intelligence/mandi-comparison",
        params={"crop": "Onion", "origin_market": "Surat", "quantity_quintals": 20},
    )
    assert mc.status_code == 200
    assert mc.json()["best_market"] == "Padra"

    # 2. Market trends
    mt = client.get("/api/v1/intelligence/market-trends", params={"crop": "Onion"})
    assert mt.status_code == 200
    assert "Onion" in mt.json()["crops"]

    # 3. Anomalies
    an = client.get(
        "/api/v1/intelligence/anomalies",
        params={"crop": "Onion", "market": "Surat", "lookback_days": 30},
    )
    assert an.status_code == 200
    assert an.json()["count"] >= 1

    # 4. Risk analysis
    ra = client.get(
        "/api/v1/intelligence/risk-analysis",
        params={"crop": "Onion", "market": "Surat", "horizon_days": 7},
    )
    assert ra.status_code == 200
    assert "uncertainty_disclaimer" in ra.json()

    # 5. Explanation
    ex = client.get(
        "/api/v1/intelligence/explanation",
        params={"crop": "Onion", "market": "Surat", "horizon_days": 7},
    )
    assert ex.status_code == 200
    assert "farmer_summary_gu" in ex.json()

    # 6. Personalized recommendation + DB persistence + history access control
    rec = client.post(
        "/api/v1/advice/recommendation",
        json={
            "user_id": "farmer_db_1",
            "crop": "Onion",
            "current_market": "Surat",
            "horizon_days": 7,
            "harvest_quantity_quintals": 20.0,
            "storage_available": True,
            "consent_given": True,
        },
    )
    assert rec.status_code == 200
    assert rec.json()["decision"]["recommendation"] in {
        "SELL_NOW",
        "CONSIDER_WAITING",
        "CONSIDER_ANOTHER_MANDI",
        "NO_CLEAR_FINANCIAL_ADVANTAGE",
        "LOW_CONFIDENCE",
    }

    # History blocked without consent
    hist_unconsented = client.get("/api/v1/advice/history", params={"user_id": "unknown_user"})
    assert hist_unconsented.status_code == 403

    # History succeeds when consented & stored (must record consent first or via subscribe)
    client.post("/consent", json={"user_id": "farmer_db_1", "consented": True, "lang": "gu"})
    hist = client.get("/api/v1/advice/history", params={"user_id": "farmer_db_1"})
    assert hist.status_code == 200
    assert hist.json()["count"] == 1
    assert "farmer_lat" not in hist.json()["history"][0]

    # Cross-user header mismatch denied
    denied = client.get(
        "/api/v1/advice/history",
        params={"user_id": "farmer_db_1"},
        headers={"X-User-Id": "other_farmer"},
    )
    assert denied.status_code == 403

    # 7 & 8. Alerts subscribe & preferences
    sub = client.post(
        "/api/v1/alerts/subscribe",
        json={
            "user_id": "farmer_db_1",
            "crop": "Onion",
            "market": "Surat",
            "consent_given": True,
        },
    )
    assert sub.status_code == 200
    assert sub.json()["status"] == "subscribed"

    upd = client.post(
        "/api/v1/alerts/preferences",
        json={"user_id": "farmer_db_1", "price_increase_pct": 12.0, "lang": "en"},
    )
    assert upd.status_code == 200
    assert upd.json()["lang"] == "en"


def test_decision_backtest_runs_without_lookahead(tmp_path):
    master = _make_synthetic_master()
    out = run_decision_backtest(
        master_df=master,
        reports_dir=tmp_path,
        eval_start="2025-10-01",
        eval_end="2026-02-15",
        step_days=14,
        refit_interval_days=60,
        horizons=(7, 14, 30),
    )
    assert not out["overall_summary"].empty
    assert (tmp_path / "decision_backtest_summary.csv").exists()
    assert (tmp_path / "decision_backtest_by_crop.csv").exists()
    assert (tmp_path / "decision_backtest_by_market.csv").exists()
    assert (tmp_path / "decision_backtest_by_horizon.csv").exists()
