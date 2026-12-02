from datetime import datetime, timedelta, timezone

import pytest

from farmprice.intelligence.alerts import (
    AlertDispatcher,
    AlertPreferences,
    evaluate_alerts,
)
from farmprice.intelligence.risk_analysis import analyze_forecast_risk


def test_alert_thresholds_consent_dedup_and_failures():
    # Consent validation on subscribe
    no_consent = AlertPreferences(
        user_id="f1", crop="Onion", market="Surat", consent_given=False
    )
    dispatcher = AlertDispatcher()
    with pytest.raises(PermissionError):
        dispatcher.subscribe(no_consent)

    prefs = AlertPreferences.from_config(
        user_id="f1",
        crop="Onion",
        market="Surat",
        consent_given=True,
        price_increase_pct=5.0,
        cooldown_hours=24,
    )
    dispatcher.subscribe(prefs)

    risk = analyze_forecast_risk(
        crop="Onion",
        market="Surat",
        current_price=2000.0,
        predicted_price=2150.0,
        lower_bound=1700.0,
        upper_bound=2600.0,
        forecast_horizon_days=7,
        data_date="2026-11-25",
        as_of_date="2026-12-01",
    )
    now = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    alerts = evaluate_alerts(
        prefs=prefs,
        current_price=2200.0,
        previous_price=2000.0,  # +10% >= 5% threshold
        price_date="2026-12-01",
        risk_result=risk,
        now=now,
    )
    alert_types = {a.alert_type for a in alerts}
    assert "significant_price_increase" in alert_types
    assert "high_forecast_uncertainty" in alert_types
    assert "stale_market_data" in alert_types

    # First dispatch succeeds
    first = dispatcher.dispatch(alerts, prefs, now=now)
    assert all(a.delivery_status == "sent" for a in first)

    # Duplicate dispatch within 24h cooldown is suppressed
    second = dispatcher.dispatch(alerts, prefs, now=now + timedelta(hours=2))
    assert all(a.delivery_status == "suppressed_duplicate" for a in second)

    # Dispatch without consent is blocked
    unconsented_prefs = AlertPreferences(
        user_id="f2", crop="Onion", market="Surat", consent_given=False
    )
    blocked = dispatcher.dispatch(alerts, unconsented_prefs, now=now)
    assert all(a.delivery_status == "blocked_no_consent" for a in blocked)

    # Notification delivery failure recorded cleanly without raising
    def failing_sender(channel: str, user_id: str, text: str) -> bool:
        raise RuntimeError("Telegram gateway timeout")

    fail_dispatcher = AlertDispatcher(sender_fn=failing_sender)
    failed = fail_dispatcher.dispatch(alerts, prefs, now=now)
    assert all(a.delivery_status == "failed" for a in failed)
    assert all("timeout" in (a.delivery_error or "").lower() for a in failed)
