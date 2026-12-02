import numpy as np
import pandas as pd
import pytest

from farmprice.intelligence.explanations import explain_lgbm_forecast
from farmprice.models.gbm import make_lgbm


def test_lgbm_explanation_contribution_consistency_and_no_jargon():
    rng = np.random.default_rng(42)
    n = 80
    X = pd.DataFrame(
        {
            "price_lag_0": np.linspace(1400, 1800, n) + rng.normal(0, 10, n),
            "pct_change_7d": rng.normal(2.0, 3.0, n),
            "month": np.tile(np.arange(1, 9), 10),
            "rain_7d": rng.uniform(0, 20, n),
        }
    )
    y = 0.9 * X["price_lag_0"] + 25.0 * X["pct_change_7d"] + 100.0
    model = make_lgbm(n_estimators=25).fit(X, y)

    row = X.iloc[[-1]].copy()
    pred = float(model.predict(row)[0])
    exp = explain_lgbm_forecast(
        model=model,
        feature_row=row,
        crop="Onion",
        market="Surat",
        horizon_days=7,
        model_version="lgbm_h7_v1",
        expected_model_version="lgbm_h7_v1",
        reliability="medium",
    )

    total_sum = exp.base_value + sum(c.contribution for c in exp.all_contributions)
    assert total_sum == pytest.approx(pred, abs=1.5)
    assert "caus" in exp.causality_note.lower()

    # Must avoid technical jargon in farmer-facing text
    forbidden = [
        "shap",
        "gradient boosting",
        "autoregressive",
        "feature attribution",
    ]
    combined = (exp.farmer_summary_en + " " + exp.farmer_summary_gu).lower()
    for term in forbidden:
        assert term not in combined


def test_explanation_missing_values_and_version_mismatch():
    X = pd.DataFrame({"price_lag_0": np.linspace(1000, 1200, 40), "rain_7d": np.nan})
    y = X["price_lag_0"] * 1.05
    model = make_lgbm(n_estimators=10).fit(X, y)

    exp = explain_lgbm_forecast(
        model=model,
        feature_row=X.iloc[[-1]],
        crop="Potato",
        market="Padra",
        horizon_days=7,
        model_version="v2",
    )
    assert "rain_7d" in exp.missing_explanation_features

    with pytest.raises(ValueError, match="Model version mismatch"):
        explain_lgbm_forecast(
            model=model,
            feature_row=X.iloc[[-1]],
            crop="Potato",
            market="Padra",
            horizon_days=7,
            model_version="v1",
            expected_model_version="v2",
        )

    none_exp = explain_lgbm_forecast(
        model=None,
        feature_row=pd.DataFrame(),
        crop="Potato",
        market="Padra",
        horizon_days=7,
        model_version="v1",
    )
    assert "unavailable" in none_exp.farmer_summary_en.lower()
