import numpy as np
import pandas as pd

from farmprice.intelligence.anomaly_detection import detect_market_anomalies, detect_price_anomalies


def _make_normal_series(n: int = 80, base: float = 1500.0, seed: int = 10) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-01-01", periods=n, freq="D")
    prices = base + np.sin(np.arange(n) / 10.0) * 40.0 + rng.normal(0, 12.0, n)
    return pd.DataFrame(
        {
            "date": dates,
            "market": "Surat",
            "commodity": "Onion",
            "min_price": prices - 100.0,
            "max_price": prices + 100.0,
            "modal_price": prices,
            "rain_mm": 0.0,
        }
    )


def test_detects_sudden_spike_and_drop_and_distinguishes_corroboration():
    df = _make_normal_series(80, base=1500.0)
    # Inject an isolated 1-day glitch spike at day 50
    df.loc[50, "modal_price"] = 3600.0
    df.loc[50, "max_price"] = 3700.0
    # Inject a sudden drop at day 70 that persists and is peer-corroborated
    df.loc[70:, "modal_price"] = 700.0
    df.loc[70:, "min_price"] = 600.0

    peer = _make_normal_series(80, base=1500.0, seed=20)
    peer["market"] = "Rajkot"
    peer.loc[70:, "modal_price"] = 750.0  # Peer also dropped

    recs = detect_price_anomalies(
        df, market="Surat", crop="Onion", peer_prices_df=peer, use_isolation_forest=False
    )
    types = {r.detection_date: r for r in recs}

    spike_dt = str(df.loc[50, "date"].date())
    drop_dt = str(df.loc[70, "date"].date())

    assert spike_dt in types
    assert types[spike_dt].anomaly_type == "sudden_spike"
    assert types[spike_dt].classification == "data_quality_suspect"

    assert drop_dt in types
    assert types[drop_dt].anomaly_type == "sudden_drop"
    assert types[drop_dt].classification == "genuine_market_event"


def test_normal_fluctuation_has_no_high_severity_anomalies_and_handles_missing():
    df = _make_normal_series(70, base=1600.0)
    # Drop Sunday rows to simulate missing observations
    df = df[df["date"].dt.dayofweek != 6].reset_index(drop=True)
    recs = detect_price_anomalies(df, market="Surat", crop="Onion", use_isolation_forest=True)
    high_or_crit = [r for r in recs if r.severity in {"high", "critical"}]
    assert len(high_or_crit) == 0


def test_structural_bad_record_flagged_critical():
    df = _make_normal_series(50, base=1500.0)
    df.loc[45, "min_price"] = 2000.0
    df.loc[45, "modal_price"] = 1500.0  # min > modal
    recs = detect_market_anomalies(df, crop="Onion", market="Surat")
    assert any(r.anomaly_type == "suspicious_record" and r.severity == "critical" for r in recs)
