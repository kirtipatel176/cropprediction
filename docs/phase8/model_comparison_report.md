# Phase 8 — Model Evaluation & Horizon Diagnosis Report

## 1. Benchmark & Upgraded Model Performance (Untouched 2026 Holdout)

Results from [holdout_evaluation.csv](file:///Users/kirtipatel/Downloads/Colleage/farmprice/data/reports/holdout_evaluation.csv) and Phase 8 controlled experiments (`data/reports/phase8/ablation_summary.csv`):

| Horizon | Benchmark / Variant | MAE (₹/q) | RMSE (₹/q) | MASE | Dir. Acc. (%) |
|---:|---|---:|---:|---:|---:|
| **7d** | `Naive` | 220.14–224.02 | 336.08 | 1.000 | — |
| **7d** | `lightgbm_global` (Phase 3) | **193.21** | **224.83** | **0.638** | **58.1%** |
| **7d** | `A1_price_plus_weather` (Phase 8 lean) | 202.08 | 275.52 | 0.749 | 54.7% |
| **14d** | `Naive` | 288.09–331.69 | 528.16 | 1.000 | — |
| **14d** | `lightgbm_global` (Phase 3) | **253.39** | **294.97** | **0.592** | 51.7% |
| **14d** | `A4_cross_market_spread` (Phase 8) | 268.33 | 390.96 | 0.751 | **55.6%** |
| **30d** | `Naive` | 424.05–438.32 | 740.52 | 1.000 | — |
| **30d** | `lightgbm_tuned` (Phase 3) | **222.00** | **255.25** | **0.500** | 59.7% |
| **30d** | `A5_regional_weather_anom` (Phase 8) | 235.57 | 291.42 | 0.509 | **62.1%** |

*(Note: Phase 3 `lightgbm_global` / `lightgbm_tuned` numbers reflect unweighted mean across 24 series with Optuna tuning, whereas Phase 8 ablation rows report sample-weighted pooled LightGBM with fixed default hyperparameters so feature deltas are isolated cleanly.)*

---

## 2. Per-Crop & Per-Market Holdout Breakdown (`A1` vs `A5`, Sample-Matched MAE ₹/q)

### By Crop × Horizon
| Horizon | Crop | `A0_price_only` | `A1_price_plus_weather` | `A4_cross_market_spread` | `A5_regional_weather_anom` |
|---:|---|---:|---:|---:|---:|
| **7d** | Onion | 161.46 | 163.90 | 162.42 | **160.55** |
| **7d** | Potato | 115.30 | 117.99 | **111.39** | 114.77 |
| **7d** | Tomato | 318.96 | **310.60** | 367.33 | 340.73 |
| **14d** | Onion | 156.14 | 159.04 | 154.76 | **151.36** |
| **14d** | Potato | 140.31 | **133.74** | 211.86 | 216.84 |
| **14d** | Tomato | 464.99 | 451.28 | **420.31** | 431.93 |
| **30d** | Onion | 130.27 | **120.59** | 123.59 | 125.44 |
| **30d** | Potato | 229.19 | 238.91 | **203.19** | 214.07 |
| **30d** | Tomato | 432.83 | 426.88 | 353.24 | **333.87** |

### By Market (30-day Horizon MAE ₹/q)
- **Dahod**: `249.40` (`A1`) → **`203.43`** (`A5`)
- **Deesa**: `279.26` (`A1`) → **`242.53`** (`A5`)
- **Kapadvanj**: **`130.59`** (`A1`) vs `146.06` (`A5`)
- **Mehsana**: `288.69` (`A1`) → **`229.84`** (`A5`)
- **Padra**: `326.06` (`A1`) → **`262.38`** (`A5`)
- **Porbandar**: `209.93` (`A1`) → **`184.63`** (`A5`)
- **Rajkot**: `289.81` (`A1`) → **`246.02`** (`A5`)
- **Surat**: `277.38` (`A1`) → **`257.21`** (`A5`)

---

## 3. Why 30-Day LightGBM Beats Naive Much More Than 7-Day and 14-Day

Measured horizon move dispersion (`data/reports/phase8/horizon_diagnosis.csv`):

| Horizon | Naive MAE (₹/q) | Std. Dev. of Price Move (₹/q) | LightGBM Gain vs Naive |
|---:|---:|---:|---:|
| **7 days** | `224.02` | `315.48` | `−21.94/q` (`9.8%` reduction) |
| **14 days** | `331.69` | `485.40` | `−54.86/q` (`16.5%` reduction) |
| **30 days** | **`438.32`** | **`672.61`** | **`−202.75/q` (`46.3%` reduction)** |

**Explanation**:
1. Over **7 days**, mandi prices behave close to a short-memory random walk (`σ = ₹315/q`), so last-observed price (`Naive`) is already a strong anchor.
2. Over **30 days**, agricultural prices cross harvest transitions (e.g., Rabi Onion/Potato supply peaks and early-summer Tomato shifts), causing `Naive` error to double (`₹224` → `₹438/q`). Tree models exploit seasonal calendar position, harvest flags, lag-1 cross-market spreads, and regional weather anomalies to anticipate medium-term seasonal shifts—especially for volatile **Tomato** (`₹426.88` → `₹333.87/q`).
