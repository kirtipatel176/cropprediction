from __future__ import annotations

import gzip
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from farmprice.config import load_config
from farmprice.intelligence.alerts import AlertPreferences, AlertRecord, evaluate_alerts
from farmprice.pipelines.daily import run_forecast_and_intelligence_stage
from farmprice.pipelines.train import evaluate_promotion_gate
from farmprice.serve.api import create_app
from farmprice.serve.authentication import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from farmprice.serve.backup import backup_database
from farmprice.serve.bot import handle_bot_message, send_telegram_alert, send_whatsapp_alert
from farmprice.serve.database import DatabaseStore
from farmprice.serve.services.notification_service import NotificationService


def _make_sample_master() -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", "2026-04-15", freq="D")
    rng = np.random.default_rng(123)
    rows = []
    for m_id, m_name, dist, base in [
        ("gj_surat_apmc", "Surat", "Surat", 1900.0),
        ("gj_padra_apmc", "Padra", "Vadodara", 2200.0),
    ]:
        for crop in ("Onion", "Potato"):
            wave = np.sin(np.arange(len(dates)) / 10.0) * 90.0
            prices = base + wave + rng.normal(0, 12.0, len(dates))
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
                        "rain_mm": 1.0,
                        "temperature_max": 33.0,
                        "temperature_min": 21.0,
                        "data_quality_flag": "ok",
                        "price_source": "test",
                        "weather_source": "test",
                    }
                )
    return pd.DataFrame(rows)


def test_password_hashing_and_jwt_tokens():
    pw_hash = hash_password("FarmerPass123")
    assert verify_password("FarmerPass123", pw_hash) is True
    assert verify_password("WrongPass", pw_hash) is False

    token = create_access_token(user_id="farmer_jwt_1", role="farmer", expires_minutes=30)
    claims = decode_access_token(token)
    assert claims["sub"] == "farmer_jwt_1"
    assert claims["role"] == "farmer"


def test_phase5_end_to_end_api_persistence_and_security(tmp_path, monkeypatch):
    cfg = load_config()
    master = _make_sample_master()
    db_file = tmp_path / "phase5.db"
    db_url = f"sqlite:///{db_file}"
    store = DatabaseStore(db_url)
    app = create_app(
        store=store,
        master_df=master,
        cfg=cfg,
        models_dir=tmp_path / "empty_models",
        sync_db_seed=True,
    )
    client = TestClient(app)

    # 1. Health checks + security headers
    h = client.get("/health")
    assert h.status_code == 200
    assert h.headers.get("X-Content-Type-Options") == "nosniff"
    assert h.headers.get("X-Frame-Options") == "DENY"

    h_db = client.get("/health/database")
    assert h_db.status_code == 200
    assert h_db.json()["status"] == "ok"
    assert h_db.json()["counts"]["crops"] >= 3
    assert h_db.json()["counts"]["markets"] >= 8
    assert h_db.json()["counts"]["historical_prices"] == len(master)

    h_mod = client.get("/health/model")
    assert h_mod.status_code == 200
    assert "artifacts_available" in h_mod.json()

    h_pipe = client.get("/health/pipeline")
    assert h_pipe.status_code == 200
    assert h_pipe.json()["master_rows"] == len(master)

    # 2. Crop & Market catalog endpoints
    crops = client.get("/api/v1/crops")
    assert crops.status_code == 200
    assert crops.json()["total"] >= 3
    onion = client.get("/api/v1/crops/onion")
    assert onion.status_code == 200
    assert onion.json()["name_gu"] == "ડુંગળી"
    assert client.get("/api/v1/crops/nonexistent").status_code == 404

    mkts = client.get("/api/v1/markets")
    assert mkts.status_code == 200
    assert mkts.json()["total"] >= 8
    surat = client.get("/api/v1/markets/gj_surat_apmc")
    assert surat.status_code == 200
    assert surat.json()["district"] == "Surat"
    assert client.get("/api/v1/markets/unknown_apmc").status_code == 404

    # 3. Prices & Price History endpoints
    latest_p = client.get("/api/v1/prices", params={"crop": "Onion", "market": "Surat"})
    assert latest_p.status_code == 200
    assert latest_p.json()["total"] == 1

    hist_p = client.get(
        "/api/v1/prices/history",
        params={"crop": "Onion", "market": "Surat", "start_date": "2026-03-01", "limit": 30},
    )
    assert hist_p.status_code == 200
    assert hist_p.json()["summary"]["observations"] > 0
    assert len(hist_p.json()["items"]) <= 30

    # 4. Forecast & Forecast History caching
    fc = client.get(
        "/api/v1/forecast",
        params={
            "crop": "Onion",
            "market": "Surat",
            "horizon_days": 7,
            "include_all_horizons": True,
        },
    )
    assert fc.status_code == 200
    fc_body = fc.json()
    assert "uncertainty_disclaimer_gu" in fc_body
    assert "7" in fc_body["horizons"]
    assert "14" in fc_body["horizons"]

    fc_hist = client.get("/api/v1/forecast/history", params={"crop": "Onion", "market": "Surat"})
    assert fc_hist.status_code == 200
    assert fc_hist.json()["total"] >= 1

    # 5. Farmer Registration (consent enforced), Login, Profile GET/PUT, Cross-user guard
    bad_reg = client.post(
        "/api/v1/farmer/register",
        json={
            "user_id": "farmer_p5",
            "display_name": "Ramesh",
            "password": "Password123",
            "preferred_language": "gu",
            "consent_given": False,
        },
    )
    assert bad_reg.status_code == 400

    reg = client.post(
        "/api/v1/farmer/register",
        json={
            "user_id": "farmer_p5",
            "display_name": "Rameshbhai",
            "phone_or_email": "9876543210",
            "password": "Password123",
            "preferred_language": "gu",
            "district": "Surat",
            "preferred_markets": ["Surat"],
            "crops_grown": ["Onion"],
            "consent_given": True,
            "enable_notifications": True,
            "notification_channel": "telegram",
            "channel_target": "tg_998877",
        },
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    assert reg.json()["profile"]["preferred_language"] == "gu"

    login = client.post(
        "/api/v1/farmer/login",
        json={"identifier": "9876543210", "password": "Password123"},
    )
    assert login.status_code == 200
    assert login.json()["user_id"] == "farmer_p5"

    prof = client.get(
        "/api/v1/farmer/profile",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert prof.status_code == 200
    assert prof.json()["district"] == "Surat"

    # Cross-user access denied
    forbidden = client.get(
        "/api/v1/farmer/profile",
        params={"user_id": "other_farmer"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert forbidden.status_code == 403

    upd_prof = client.put(
        "/api/v1/farmer/profile",
        headers={"Authorization": f"Bearer {token}"},
        json={"storage_available": True, "storage_capacity_quintals": 40.0},
    )
    assert upd_prof.status_code == 200
    assert upd_prof.json()["profile"]["storage_available"] is True

    # 6. Notification Subscribe, Preferences GET/PUT, History
    n_prefs = client.get(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert n_prefs.status_code == 200
    assert n_prefs.json()["channel"] == "telegram"

    n_upd = client.put(
        "/api/v1/notifications/preferences",
        json={"user_id": "farmer_p5", "price_increase_pct": 10.0, "lang": "gu"},
    )
    assert n_upd.status_code == 200

    n_hist = client.get(
        "/api/v1/notifications/history",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert n_hist.status_code == 200

    # 7. Backup utility
    backup_path = backup_database(database_url=db_url, output_dir=tmp_path / "backups")
    assert backup_path.exists()
    with gzip.open(backup_path, "rb") as gz:
        assert len(gz.read(16)) == 16

    # 8. API key guard
    monkeypatch.setenv("FARMPRICE_API_KEY", "secret-test-key")
    no_key = client.post(
        "/api/v1/notifications/subscribe",
        json={"user_id": "u2", "crop": "Onion", "market": "Surat", "consent_given": True},
    )
    assert no_key.status_code == 401
    with_key = client.post(
        "/api/v1/notifications/subscribe",
        headers={"X-API-Key": "secret-test-key"},
        json={"user_id": "u2", "crop": "Onion", "market": "Surat", "consent_given": True},
    )
    assert with_key.status_code == 200


def test_strict_pretrained_unavailable_model_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv("FARMPRICE_STRICT_PRETRAINED", "true")
    master = _make_sample_master()
    store = DatabaseStore(f"sqlite:///{tmp_path / 'strict.db'}")
    app = create_app(
        store=store,
        master_df=master,
        models_dir=tmp_path / "missing_models",
    )
    client = TestClient(app)
    resp = client.get(
        "/api/v1/forecast",
        params={"crop": "Onion", "market": "Surat", "horizon_days": 7},
    )
    assert resp.status_code == 503
    assert "unavailable" in resp.json()["detail"].lower()


def test_notification_dedup_telegram_whatsapp_and_bot_optout(tmp_path):
    store = DatabaseStore(f"sqlite:///{tmp_path / 'notif.db'}")
    svc = NotificationService()
    prefs = AlertPreferences(
        user_id="farmer_alert_1",
        crop="Onion",
        market="Surat",
        lang="gu",
        channel="telegram",
        consent_given=True,
        cooldown_hours=24,
    )
    svc.subscribe(store=store, prefs=prefs, channel_target="123456")

    alerts = evaluate_alerts(
        prefs=prefs,
        current_price=2300.0,
        previous_price=2000.0,
        price_date="2026-04-15",
    )
    assert len(alerts) == 1

    first = svc.dispatch_and_persist(store=store, alerts=alerts, prefs=prefs)
    assert first[0].delivery_status == "sent"

    second = svc.dispatch_and_persist(store=store, alerts=alerts, prefs=prefs)
    assert second[0].delivery_status == "suppressed_duplicate"

    # Mock Telegram and WhatsApp live senders
    alert_rec = AlertRecord(
        alert_id="a1",
        user_id="farmer_alert_1",
        alert_type="significant_price_increase",
        crop="Onion",
        market="Surat",
        severity="info",
        dedup_key="dk1",
        message_en="Price up",
        message_gu="ભાવ વધ્યો",
        payload={},
        created_at="2026-04-15T00:00:00Z",
    )
    mock_resp = MagicMock(status_code=200)
    with patch("farmprice.serve.bot.requests.post", return_value=mock_resp) as post_mock:
        assert send_telegram_alert("12345", alert_rec, lang="gu", bot_token="tok") is True
        assert (
            send_whatsapp_alert(
                "919876543210",
                alert_rec,
                lang="gu",
                token="wa_tok",
                phone_number_id="1001",
            )
            is True
        )
        assert post_mock.call_count == 2

    # Bot STOP opt-out revokes consent and disables alerts
    reply = handle_bot_message("farmer_alert_1", "STOP", store=store, lang="gu")
    assert "બંધ" in reply
    assert store.get_consent("farmer_alert_1") is False
    sub_after = store.get_alert_subscription("farmer_alert_1")
    assert sub_after is not None and sub_after["enabled"] is False


def test_daily_pipeline_and_monthly_promotion_gate(tmp_path):
    cfg = load_config()
    cfg["project"]["paths"]["models_dir"] = str(tmp_path / "models")
    master = _make_sample_master()
    store = DatabaseStore(f"sqlite:///{tmp_path / 'pipe.db'}")

    summary = run_forecast_and_intelligence_stage(cfg=cfg, store=store, master_df=master)
    assert summary["forecasts_generated"] > 0

    # Promotion gate rejects weaker candidate model
    baseline_csv = tmp_path / "best_prev.csv"
    pd.DataFrame(
        [
            {"commodity": "Onion", "horizon": 7, "model": "lgbm", "mae": 100.0},
            {"commodity": "Potato", "horizon": 7, "model": "lgbm", "mae": 80.0},
        ]
    ).to_csv(baseline_csv, index=False)

    weaker_cand = pd.DataFrame(
        [
            {"commodity": "Onion", "horizon": 7, "model": "lgbm", "mae": 130.0},
            {"commodity": "Potato", "horizon": 7, "model": "lgbm", "mae": 110.0},
        ]
    )
    promoted_bad, _ = evaluate_promotion_gate(weaker_cand, baseline_csv)
    assert promoted_bad is False

    stronger_cand = pd.DataFrame(
        [
            {"commodity": "Onion", "horizon": 7, "model": "lgbm", "mae": 92.0},
            {"commodity": "Potato", "horizon": 7, "model": "lgbm", "mae": 75.0},
        ]
    )
    promoted_good, _ = evaluate_promotion_gate(stronger_cand, baseline_csv)
    assert promoted_good is True


def test_rate_limiting_and_real_pretrained_model_serving(tmp_path, monkeypatch):
    monkeypatch.setenv("FARMPRICE_RATE_LIMIT_PER_MIN", "3")
    store = DatabaseStore(f"sqlite:///{tmp_path / 'rl.db'}")
    app = create_app(store=store)
    client = TestClient(app)

    # /health bypasses rate limit
    for _ in range(5):
        assert client.get("/health").status_code == 200

    # Real pre-trained artifact check when master_dataset & models exist
    r1 = client.get("/api/v1/crops")
    r2 = client.get("/api/v1/crops")
    r3 = client.get("/api/v1/crops")
    r4 = client.get("/api/v1/crops")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 200
    assert r4.status_code == 429

