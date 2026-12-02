from fastapi.testclient import TestClient

from farmprice.serve.api import InMemoryAdviceStore, create_app
from farmprice.serve.bot import handle_bot_message


def test_api_health_advice_and_consent():
    store = InMemoryAdviceStore()
    store.set_latest_price_date("2026-12-01")
    store.put_advice(
        {
            "crop": "Groundnut",
            "market": "Rajkot",
            "horizon": 7,
            "action": "wait",
            "confidence": "high",
            "expected_change_pct": 4.5,
            "data_date": "2026-12-01",
        }
    )
    client = TestClient(create_app(store=store))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "latest_price_date": "2026-12-01"}

    missing = client.get("/advice", params={"crop": "Wheat", "market": "Rajkot"})
    assert missing.status_code == 404

    found = client.get("/advice", params={"crop": "Groundnut", "market": "Rajkot", "lang": "en"})
    assert found.status_code == 200
    assert found.json()["action"] == "wait"

    bad_consent = client.post("/consent", json={"user_id": "u1", "consented": False})
    assert bad_consent.status_code == 400

    ok_consent = client.post("/consent", json={"user_id": "u1", "consented": True, "lang": "gu"})
    assert ok_consent.status_code == 200
    assert store.get_consent("u1") is True


def test_bot_enforces_consent_before_advice():
    store = InMemoryAdviceStore()
    store.put_advice(
        {
            "crop": "Groundnut",
            "market": "Rajkot",
            "horizon": 7,
            "action": "sell_soon",
            "confidence": "medium",
            "expected_change_pct": -4.0,
            "data_date": "2026-12-01",
        }
    )

    blocked = handle_bot_message("farmer_1", "price?", store, crop="Groundnut", market="Rajkot")
    assert "AGREE" in blocked

    agreed = handle_bot_message("farmer_1", "AGREE", store)
    assert "Consent recorded" in agreed

    reply = handle_bot_message(
        "farmer_1", "price?", store, crop="Groundnut", market="Rajkot", lang="en"
    )
    assert "prices may fall" in reply.lower()
