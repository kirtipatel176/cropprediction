import numpy as np
import pandas as pd

from farmprice.evaluate.walk_forward import walk_forward
from farmprice.features.build import build_features
from farmprice.models.baselines import NaiveLastPrice


def test_walk_forward_respects_horizon_gap_and_no_overlap():
    idx = pd.date_range("2025-01-01", periods=120, freq="D")
    df = pd.DataFrame(
        {
            "modal_price": np.arange(100.0, 220.0),
            "arrivals": np.ones(120) * 50.0,
            "rain_mm": np.zeros(120),
        },
        index=idx,
    )
    feat_df = build_features(df, horizons=[7])
    feature_cols = ["price_lag_0", "price_lag_7", "price_roll7_mean"]

    recorded_train_max_dates = []
    recorded_test_min_dates = []

    class TrackingNaive(NaiveLastPrice):
        def fit(self, X, y=None):
            recorded_train_max_dates.append(X.index.max())
            return super().fit(X, y)

        def predict(self, X):
            recorded_test_min_dates.append(X.index.min())
            return super().predict(X)

    res = walk_forward(
        feat_df,
        feature_cols=feature_cols,
        target_col="target_h7",
        model_factory=TrackingNaive,
        horizon=7,
        initial_train=40,
        test_window=10,
        step=10,
    )

    assert not res.empty
    assert res["date"].is_unique
    for train_max, test_min in zip(recorded_train_max_dates, recorded_test_min_dates):
        # Gap of 7 days means at least 8 calendar days between last train row and first test row
        assert (test_min - train_max).days >= 8
