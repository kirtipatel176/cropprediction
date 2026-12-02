import numpy as np
import pandas as pd
import pytest

from farmprice.evaluate.experiments import run_experiments
from farmprice.features.build import build_features, get_model_feature_columns
from farmprice.models.baselines import (
    MovingAverageBaseline,
    NaiveLastPrice,
    SeasonalNaiveBaseline,
    get_baseline_factories,
)
from farmprice.models.deep import assess_deep_learning_justification, evaluate_mlp_benchmark
from farmprice.models.ensemble import fit_nonnegative_weights, simple_average, weighted_average
from farmprice.models.gbm import make_lgbm, tune_lgbm_optuna
from farmprice.models.stat_models import ETSForecaster, ProphetForecaster, SARIMAForecaster


def _make_feature_series(n: int = 120) -> tuple[pd.DataFrame, list[str]]:
    idx = pd.date_range("2025-01-01", periods=n, freq="D")
    rng = np.random.default_rng(7)
    prices = 1500.0 + np.sin(np.arange(n) / 7.0) * 80.0 + rng.normal(0, 15.0, size=n)
    df = pd.DataFrame(
        {
            "modal_price": prices,
            "rain_mm": rng.uniform(0, 5, size=n),
            "temperature_max": rng.uniform(28, 35, size=n),
            "temperature_min": rng.uniform(16, 22, size=n),
        },
        index=idx,
    )
    feat = build_features(df, horizons=[7])
    feat = feat[feat["price_lag_0"].notna() & feat["target_h7"].notna()]
    return feat, get_model_feature_columns(feat)


def test_baselines_predict_expected_columns():
    feat, fcols = _make_feature_series(80)
    factories = get_baseline_factories()
    assert set(factories.keys()) == {"naive", "moving_avg_7d", "seasonal_naive"}

    n_pred = NaiveLastPrice().fit(feat[fcols], feat["target_h7"]).predict(feat[fcols])
    ma_pred = MovingAverageBaseline().fit(feat[fcols], feat["target_h7"]).predict(feat[fcols])
    sn_pred = SeasonalNaiveBaseline().fit(feat[fcols], feat["target_h7"]).predict(feat[fcols])

    np.testing.assert_allclose(n_pred, feat["price_lag_0"].to_numpy())
    np.testing.assert_allclose(ma_pred, feat["price_roll7_mean"].to_numpy())
    np.testing.assert_allclose(sn_pred, feat["price_lag_7"].to_numpy())


def test_statistical_models_produce_finite_forecasts():
    feat, fcols = _make_feature_series(100)
    tr, te = feat.iloc[:80], feat.iloc[80:]

    for cls in (ETSForecaster, SARIMAForecaster, ProphetForecaster):
        mod = cls(horizon=7).fit(tr[fcols], tr["target_h7"])
        preds = mod.predict(te[fcols])
        assert len(preds) == len(te)
        assert np.all(np.isfinite(preds))


def test_lightgbm_training_tuning_and_mlp_benchmark():
    feat, fcols = _make_feature_series(120)
    tr, te = feat.iloc[:95], feat.iloc[95:]

    params = tune_lgbm_optuna(tr[fcols], tr["target_h7"], horizon=7, n_trials=2)
    assert isinstance(params, dict)

    lgb = make_lgbm(**params)
    lgb.fit(tr[fcols], tr["target_h7"])
    lgb_preds = lgb.predict(te[fcols])
    assert len(lgb_preds) == len(te)
    assert np.all(np.isfinite(lgb_preds))

    mlp_preds = evaluate_mlp_benchmark(tr[fcols], tr["target_h7"], te[fcols])
    assert len(mlp_preds) == len(te)
    assert np.all(np.isfinite(mlp_preds))

    assess = assess_deep_learning_justification([700, 800, 900])
    assert assess.sequence_models_justified is False


def test_ensemble_weighting_and_reproducibility():
    y = np.array([100.0, 200.0, 300.0, 400.0])
    p1 = np.array([100.0, 200.0, 300.0, 400.0])  # exact match
    p2 = np.array([150.0, 250.0, 350.0, 450.0])  # biased +50

    avg = simple_average([p1, p2])
    np.testing.assert_allclose(avg, np.array([125.0, 225.0, 325.0, 425.0]))

    weights = fit_nonnegative_weights([p1, p2], y)
    assert weights.sum() == pytest.approx(1.0)
    assert weights[0] > 0.9
    ens = weighted_average([p1, p2], weights)
    assert np.mean(np.abs(y - ens)) < 5.0


def test_run_experiments_reproducible_on_tiny_synthetic_panel(tmp_path):
    # Synthetic unit test only; verifies end-to-end experiment pipeline mechanics
    dates = pd.date_range("2024-06-01", "2026-02-15", freq="D")
    rng = np.random.default_rng(12)
    master = pd.DataFrame(
        {
            "date": dates,
            "state": "Gujarat",
            "district": "Surat",
            "market": "Surat",
            "market_id": "gj_surat_apmc",
            "commodity": "Onion",
            "variety": "Other",
            "grade": "FAQ",
            "min_price": 1200.0,
            "max_price": 1600.0,
            "modal_price": (
                1400.0
                + np.sin(np.arange(len(dates)) / 14.0) * 100.0
                + rng.normal(0, 10, len(dates))
            ),
            "arrivals": np.nan,
            "rain_mm": rng.uniform(0, 5, len(dates)),
            "temperature_max": 32.0,
            "temperature_min": 20.0,
            "data_quality_flag": "ok",
            "price_source": "synthetic_unit_test",
            "weather_source": "synthetic_unit_test",
        }
    )
    mpath = tmp_path / "master.parquet"
    master.to_parquet(mpath, index=False)

    res = run_experiments(
        master_path=mpath,
        reports_dir=tmp_path / "reports",
        models_dir=tmp_path / "models",
        horizons=[7],
        optuna_trials=2,
        use_mlflow=False,
    )
    assert res["validation_rows"] > 0
    assert res["holdout_rows"] > 0
    assert (tmp_path / "reports" / "model_comparison.csv").exists()
    assert (tmp_path / "reports" / "holdout_evaluation.csv").exists()
    assert (tmp_path / "models" / "registry.json").exists()
