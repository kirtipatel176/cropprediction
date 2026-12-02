# Model Card

## Overview
Crop modal price forecasting models for **FarmPrice Advisor** (Gujarat pilot: `Onion`, `Potato`, `Tomato` across `8` APMCs) predicting **7-, 14-, and 30-day** horizons.

- **Dataset**: `data/processed/master_dataset.parquet` (`19,473` rows, `2023-01-01` → `2026-12-01`; continuous modeling span `2023-01-01` → `2026-04-20`, SHA-256 prefix `data_version` recorded in `models/registry.json`).
- **Validation Protocol**: Expanding chronological walk-forward validation across `2025-01-01` → `2025-12-31` (`6` seasonal folds, step `60` days) with an explicit `horizon`-day gap between training and test.
- **Untouched Holdout**: `2026-01-01` → `2026-04-20` (`110` calendar days, `41`–`55` paired observations per crop-horizon across markets), strictly excluded from Optuna tuning and ensemble weight fitting.

---

## Models Evaluated & Rejected

| Family | Models | Status | Decision / Findings |
| --- | --- | --- | --- |
| Baselines | `naive`, `seasonal_naive`, `moving_avg_7d` | Evaluated | Minimum benchmark; `naive` is competitive on 14d stable periods (`Onion`/`Potato`) |
| Statistical | `ETSForecaster`, `SARIMAForecaster`, `ProphetForecaster` | Evaluated (not primary) | Univariate multi-step forecasts without `price_lag_0` at test date `t` underperformed (`MAE = ₹471–₹1,094` on 2026 holdout) |
| Gradient Boosting | `lightgbm`, `lightgbm_tuned` (Optuna), `lightgbm_global` (pooled across 8 markets) | **Selected primary** | Strongest overall MAE, RMSE, MASE, and Directional Accuracy (`49%–74%`) on untouched 2026 holdout |
| Ensemble | `WeightedEnsemble` (non-negative simplex weights on 2025 validation) | **Selected (Onion 30d / Mehsana / Rajkot)** | Competitive MAE and smoother variance (`Onion 30d MAE = ₹149.6`) |
| Deep Learning | `mlp_benchmark`, LSTM / GRU / TFT | **Rejected** | PyTorch absent; `671–1,008` irregular rows/series insufficient for LSTM/TFT; unscaled `MLP` failed to converge stably (`MAE = ₹1,053–₹1,227` on holdout) |

---

## Untouched 2026 Holdout Performance Summary

### Aggregate Across All 8 Markets & 3 Crops
| Horizon | Best Model | Best MAE (₹/q) | Naive MAE (₹/q) | Best Dir. Acc. |
| --- | --- | --- | --- | --- |
| **7 days** | `lightgbm_global` | `193.21` | `220.14` | `58.1%` |
| **14 days** | `lightgbm_global` | `253.39` | `288.09` | `51.7%` |
| **30 days** | `lightgbm_tuned` | `222.00` | `424.05` | `59.7%` |

### Best Model per Crop & Horizon (Untouched 2026 Holdout)
- **Onion**: 7d `lightgbm_global` (`₹168.3`), 14d `naive` (`₹148.5`), 30d `ensemble` (`₹149.6`)
- **Potato**: 7d `lightgbm_global` (`₹100.2`), 14d `naive` (`₹125.5` vs `lightgbm_global` `₹125.8`), 30d `lightgbm_global` (`₹196.0`)
- **Tomato**: 7d `lightgbm_global` (`₹311.1`, `DirAcc=70.4%`), 14d `lightgbm_global` (`₹421.5`, `DirAcc=69.0%`), 30d `lightgbm_tuned` (`₹300.7`, `DirAcc=73.7%`)

---

## Limitations & Failure Cases
- **2026 Holdout Season Coverage**: Holdout covers Jan–Apr 2026 (Rabi/Zaid); monsoon Tomato/Onion shocks (Jul–Nov) were evaluated in 2025 walk-forward folds (`2025` MAE was higher during volatile monsoon/post-2024 price drops).
- **Missing Arrivals**: Source data lacks daily `arrivals` volume, limiting supply-shock signals.
- **No Price Guarantee**: Forecasts reflect historical patterns and cannot predict sudden export bans, MSP changes, or unseasonal extreme weather beyond forecast day `t`.

---

## Phase 8 Re-Evaluation (2002–2026 Reconciled Pilot Master, `93,001` rows)
- **Data Version**: `4fcada7ee3f9` (`2002-04-01` → `2026-12-01`, `93,001` rows, same `2026-01-01`–`2026-04-20` untouched holdout).
- **Aggregate Holdout MAE**: Improved from `₹213.50/q` (baseline) to **`₹191.79/q`** (**`-10.17%`** overall):
  - **7d**: `₹193.21` → **`₹169.49`** (`-12.28%`)
  - **14d**: `₹231.85` → **`₹206.34`** (`-11.00%`)
  - **30d**: `₹215.45` → **`₹199.55`** (`-7.38%`)
- **Notable Per-Crop Improvements**: Potato 30d (`₹196.01` → `₹126.04`, `-35.70%`), Potato 14d (`₹125.51` → `₹93.03`, `-25.88%`), Tomato 7d (`₹311.12` → `₹268.56`, `-13.68%`), Tomato 14d (`₹421.50` → `₹377.44`, `-10.45%`), Onion 7d (`₹168.32` → `₹153.60`, `-8.74%`). See [model_compatibility_report.md](file:///Users/kirtipatel/Downloads/Colleage/farmprice/docs/phase8/model_compatibility_report.md).
