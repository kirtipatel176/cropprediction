# Report 7 — ML & Forecasting Status Audit

**ML Stack:** LightGBM, Optuna, Statsmodels (`ExponentialSmoothing`, `SARIMAX`), Prophet, Scikit-learn (`MLPRegressor`, `IsolationForest`), SciPy (`minimize` SLSQP), MLflow, Joblib.

---

## 1. Pipeline & Model Implementation

| Component | Implementation | Status | Evidence |
|---|---|---|---|
| **Feature Engineering** | Leak-free past-only lags (`0,1,2,3,7,14,30`), rolling stats (`7,14,30`), momentum, calendar/season, weather lags/rolls | `IMPLEMENTED AND VERIFIED` | `src/farmprice/features/build.py`, `tests/test_features.py` |
| **Baselines** | `NaiveLastPrice`, `MovingAverageBaseline`, `SeasonalNaiveBaseline` | `IMPLEMENTED AND VERIFIED` | `src/farmprice/models/baselines.py` |
| **Statistical Models** | `ETSForecaster`, `SARIMAForecaster`, `ProphetForecaster` with contiguous daily grid prep | `IMPLEMENTED AND VERIFIED` | `src/farmprice/models/stat_models.py` |
| **LightGBM + Optuna** | `make_lgbm()`, `make_lgbm_quantile()`, `tune_lgbm_optuna()` (TPESampler, chronological inner split with horizon gap) | `IMPLEMENTED AND VERIFIED` | `src/farmprice/models/gbm.py`, `tests/test_models.py` |
| **Deep Learning Benchmark** | `assess_deep_learning_justification()` (`torch_available=false`, `sequence_models_justified=false`), `MLPRegressor` benchmark | `IMPLEMENTED AND VERIFIED` | `src/farmprice/models/deep.py`, `models/registry.json` |
| **Ensembling** | Non-negative simplex weights (`fit_nonnegative_weights`) combining best stat + best LightGBM | `PARTIALLY IMPLEMENTED` | `src/farmprice/models/ensemble.py`, `experiments.py` |
| **Conformal Prediction** | Symmetric split-conformal intervals `[pred - q, pred + q]` + empirical coverage check | `IMPLEMENTED AND VERIFIED` | `src/farmprice/models/conformal.py`, `risk_analysis.py` |
| **SHAP Explanations** | LightGBM native `pred_contrib=True` TreeSHAP + `shap.TreeExplainer` fallback + EN/GU templates | `IMPLEMENTED AND VERIFIED` | `src/farmprice/intelligence/explanations.py`, `test_explanations.py` |
| **Walk-Forward & Holdout** | Expanding-window CV (`val: 2025-01-01..2025-12-31`, `holdout: 2026-01-01..2026-04-20`) with `horizon`-day gap | `IMPLEMENTED AND VERIFIED` | `src/farmprice/evaluate/walk_forward.py`, `experiments.py` |
| **Decision Engine & Backtest** | Financial scenario modeling (storage, spoilage, transport) + strategy backtest | `IMPLEMENTED AND VERIFIED` | `src/farmprice/advice/decision_engine.py`, `decision_backtest.py` |
| **Promotion Gate & Registry** | Staging -> `evaluate_promotion_gate()` (<=2% MAE regression) -> `models/registry.json` + DB sync | `IMPLEMENTED AND VERIFIED` | `src/farmprice/pipelines/train.py` |

---

## 2. Critical ML Findings & Gaps

1. **Ensemble Persistence & Serving Mismatch (`FAILED / BROKEN`):**  
   `models/registry.json` records `72` entries with `ensemble_components` (e.g., `ets + lightgbm_global`, `sarima + lightgbm_tuned`) and `ensemble_weights`. However, `src/farmprice/evaluate/experiments.py` (lines 428–436) always fits and saves a single `make_lgbm()` to `models/h{h}/{market_id}_{commodity}_lgbm.joblib`. Statistical models, tuned/global LightGBM models, and calibration residuals are not saved, and `risk_analysis.py` only runs the single LightGBM model.
2. **Scope Limitation:**  
   All `72` trained artifacts cover only the **8 Gujarat pilot markets × 3 crops × 3 horizons**. `models_phase8_staging/` is empty (`0` files).
3. **Eligibility & Monitoring:**  
   `NationwidePriceEngine.get_forecast_eligibility()` enforces `>= 500` records and `>= 180` distinct dates, but there is **no automated live forecast-vs-actual accuracy/drift monitoring** over time.
