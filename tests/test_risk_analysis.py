import numpy as np
import pandas as pd
import pytest

from farmprice.intelligence.risk_analysis import analyze_forecast_risk, generate_risk_aware_forecast


def test_narrow_vs_wide_interval_and_coverage_calibration():
    narrow = analyze_forecast_risk(
        crop="Onion",
        market="Surat",
        current_price=2000.0,
        predicted_price=2200.0,
        lower_bound=2080.0,
        upper_bound=2320.0,
        forecast_horizon_days=7,
        data_date="2026-12-01",
        as_of_date="2026-12-01",
        nominal_coverage=0.80,
        empirical_holdout_coverage=0.81,
        historical_model_error={"mae": 110.0, "smape": 8.5},
    )
    assert narrow.expected_change_pct == pytest.approx(10.0)
    assert narrow.interval_width_pct == pytest.approx(12.0)
    assert narrow.reliability == "high"
    assert narrow.is_stale is False

    # Wide interval degrades reliability
    wide = analyze_forecast_risk(
        crop="Onion",
        market="Surat",
        current_price=2000.0,
        predicted_price=2200.0,
        lower_bound=1800.0,
        upper_bound=2600.0,
        forecast_horizon_days=7,
        data_date="2026-12-01",
        as_of_date="2026-12-01",
        nominal_coverage=0.80,
        empirical_holdout_coverage=0.80,
    )
    assert wide.interval_width_pct == pytest.approx(40.0)
    assert wide.reliability == "low"

    # Narrow interval with poor empirical coverage MUST NOT be classified high reliability
    miscalibrated = analyze_forecast_risk(
        crop="Onion",
        market="Surat",
        current_price=2000.0,
        predicted_price=2200.0,
        lower_bound=2100.0,
        upper_bound=2300.0,
        forecast_horizon_days=7,
        data_date="2026-12-01",
        as_of_date="2026-12-01",
        nominal_coverage=0.80,
        empirical_holdout_coverage=0.55,
    )
    assert miscalibrated.reliability == "low"
    assert any("coverage" in w.lower() for w in miscalibrated.warnings)


def test_stale_forecast_and_invalid_bounds():
    stale = analyze_forecast_risk(
        crop="Potato",
        market="Padra",
        current_price=1500.0,
        predicted_price=1550.0,
        lower_bound=1480.0,
        upper_bound=1620.0,
        forecast_horizon_days=7,
        data_date="2026-11-20",
        as_of_date="2026-12-01",
    )
    assert stale.is_stale is True
    assert stale.days_since_update == 11
    assert stale.reliability == "low"

    with pytest.raises(ValueError, match="Invalid prediction interval: lower"):
        analyze_forecast_risk(
            crop="Potato",
            market="Padra",
            current_price=1500.0,
            predicted_price=1550.0,
            lower_bound=1700.0,
            upper_bound=1600.0,
            forecast_horizon_days=7,
            data_date="2026-12-01",
        )

    with pytest.raises(ValueError, match="must lie within"):
        analyze_forecast_risk(
            crop="Potato",
            market="Padra",
            current_price=1500.0,
            predicted_price=1800.0,
            lower_bound=1400.0,
            upper_bound=1600.0,
            forecast_horizon_days=7,
            data_date="2026-12-01",
        )


def test_missing_forecast_returns_none_when_insufficient_rows():
    tiny_df = pd.DataFrame(
        {
            "date": pd.date_range("2026-11-20", periods=10, freq="D"),
            "market": "Surat",
            "market_id": "gj_surat_apmc",
            "commodity": "Onion",
            "modal_price": np.linspace(1500, 1600, 10),
        }
    )
    res, ctx = generate_risk_aware_forecast(tiny_df, crop="Onion", market="Surat", horizon_days=7)
    assert res is None
    assert "Insufficient" in ctx["reason"]
