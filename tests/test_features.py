import numpy as np
import pandas as pd
import pytest

from farmprice.features.build import build_features, build_features_panel


def _make_toy_df(n: int = 200) -> pd.DataFrame:
    idx = pd.date_range("2025-01-01", periods=n, freq="D")
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "modal_price": 2000.0 + np.cumsum(rng.normal(0, 10, size=n)),
            "arrivals": rng.uniform(50, 150, size=n),
            "rain_mm": rng.uniform(0, 20, size=n),
            "temperature_max": rng.uniform(28, 36, size=n),
            "temperature_min": rng.uniform(16, 24, size=n),
        },
        index=idx,
    )


def test_features_do_not_use_future():
    df = _make_toy_df(200)
    f1 = build_features(df, [7, 14, 30])

    df2 = df.copy()
    for col in ("modal_price", "arrivals", "rain_mm", "temperature_max", "temperature_min"):
        df2.iloc[100:, df2.columns.get_loc(col)] = 99999.0
    f2 = build_features(df2, [7, 14, 30])

    cols = [c for c in f1.columns if not c.startswith("target_")]
    pd.testing.assert_frame_equal(f1.iloc[:100][cols], f2.iloc[:100][cols])


def test_lags_rolling_and_horizon_targets_match_exact_math():
    idx = pd.date_range("2025-01-01", periods=10, freq="D")
    df = pd.DataFrame(
        {
            "modal_price": [100.0 + i * 10.0 for i in range(10)],
            "rain_mm": [float(i) for i in range(10)],
            "temperature_max": [30.0] * 10,
            "temperature_min": [20.0] * 10,
        },
        index=idx,
    )
    feat = build_features(df, [7])
    assert feat.loc["2025-01-08", "price_lag_1"] == pytest.approx(160.0)
    assert feat.loc["2025-01-08", "price_lag_7"] == pytest.approx(100.0)
    assert feat.loc["2025-01-08", "rolling_mean_7"] == pytest.approx(140.0)
    assert feat.loc["2025-01-08", "rolling_min_7"] == pytest.approx(110.0)
    assert feat.loc["2025-01-08", "rolling_max_7"] == pytest.approx(170.0)
    assert feat.loc["2025-01-01", "target_h7"] == pytest.approx(170.0)
    assert feat.loc["2025-01-08", "rain_7d"] == pytest.approx(sum(range(1, 8)))


def test_missing_dates_do_not_corrupt_target_horizon_alignment():
    # Gap on Jan 3 (missing trading day); target_h7 from Jan 1 must still be Jan 8, not 7 rows ahead
    dates = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-04", "2025-01-08"])
    master = pd.DataFrame(
        {
            "date": dates,
            "state": ["Gujarat"] * 4,
            "district": ["Surat"] * 4,
            "market": ["Surat"] * 4,
            "market_id": ["gj_surat_apmc"] * 4,
            "commodity": ["Onion"] * 4,
            "modal_price": [1000.0, 1020.0, 1040.0, 1200.0],
            "rain_mm": [0.0, 1.0, 0.0, 2.0],
            "temperature_max": [30.0] * 4,
            "temperature_min": [20.0] * 4,
        }
    )
    panel = build_features_panel(master, horizons=[7], max_continuous_date=None)
    jan1 = panel[panel["date"] == pd.Timestamp("2025-01-01")].iloc[0]
    jan2 = panel[panel["date"] == pd.Timestamp("2025-01-02")].iloc[0]
    assert jan1["target_h7"] == pytest.approx(1200.0)
    assert pd.isna(jan2["target_h7"])


def test_multi_market_isolation_prevents_cross_market_leakage():
    dates = pd.date_range("2025-01-01", periods=10, freq="D")
    m1 = pd.DataFrame(
        {
            "date": dates,
            "state": "Gujarat",
            "district": "Surat",
            "market": "Surat",
            "market_id": "gj_surat_apmc",
            "commodity": "Onion",
            "modal_price": 1000.0,
            "rain_mm": 0.0,
            "temperature_max": 30.0,
            "temperature_min": 20.0,
        }
    )
    m2 = m1.copy()
    m2["market"] = "Rajkot"
    m2["market_id"] = "gj_rajkot"
    m2["modal_price"] = 5000.0
    panel = build_features_panel(pd.concat([m1, m2], ignore_index=True), horizons=[7])

    surat_rows = panel[panel["market_id"] == "gj_surat_apmc"]
    rajkot_rows = panel[panel["market_id"] == "gj_rajkot"]
    assert (surat_rows["rolling_mean_7"] == 1000.0).all()
    assert (rajkot_rows["rolling_mean_7"] == 5000.0).all()


def test_features_empty_input():
    empty_df = pd.DataFrame(
        {
            "modal_price": pd.Series(dtype=float),
            "arrivals": pd.Series(dtype=float),
            "rain_mm": pd.Series(dtype=float),
        },
        index=pd.DatetimeIndex([], dtype="datetime64[ns]"),
    )
    out = build_features(empty_df, [7, 14])
    assert out.empty
    assert "target_h7" in out.columns
    assert "target_h14" in out.columns
