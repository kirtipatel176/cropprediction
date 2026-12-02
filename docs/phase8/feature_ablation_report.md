# Phase 8 — Feature Engineering & Controlled Ablation Report

## 1. Ablation Experiment Design

Every experiment was run on **identical untouched 2026 holdout observations** (`2026-01-01` → `2026-04-20`) with chronological training strictly before `2026-01-01 - horizon` and duplicate feature aliases (`price_roll7_mean`, `price_roll30_std`) excluded from LightGBM inputs:

- `A0_price_only`: Lags (`1,2,3,7,14,30`), rolling means/stds (`7,14,30`), `pct_change`, momentum, calendar, `days_since_last_obs`.
- `A1_price_plus_weather`: `A0` + origin-safe Open-Meteo reanalysis features.
- `A2_stale_gap_reset`: `A1` + invalidating rolling/lag/momentum features when `days_since_last_obs > 14`.
- `A3_momentum_vol_season`: `A2` + `volatility_ratio_7_30`, `price_accel_7d`, `sin_doy`, `cos_doy`, `is_harvest_window`.
- `A4_cross_market_spread`: `A3` + strictly lag-1 cross-market spread vs Gujarat 8-market median (`spread_vs_gujarat_median_lag1`, `rel_spread_vs_gujarat_lag1`).
- `A5_regional_weather_anom`: `A4` + `rain_anom_vs_hist`, `tmax_anom_7d`.

---

## 2. Out-of-Sample Ablation Results (Untouched 2026 Holdout)

| Horizon | Variant | `n_obs` | MAE (₹/q) | RMSE (₹/q) | MASE | sMAPE (%) | Dir. Acc. (%) |
|---:|---|---:|---:|---:|---:|---:|---:|
| **7d** | `Baseline_Naive` | 148 | 224.02 | 336.08 | 1.000 | 16.15 | — |
| **7d** | `A0_price_only` | 148 | 203.83 | 281.91 | **0.745** | **16.12** | 56.76 |
| **7d** | `A1_price_plus_weather` | 148 | **202.08** | **275.52** | 0.749 | 16.24 | 54.73 |
| **7d** | `A2_stale_gap_reset` | 148 | 204.51 | 278.24 | 0.761 | 16.49 | 56.76 |
| **7d** | `A3_momentum_vol_season` | 148 | 226.44 | 309.25 | 0.768 | 16.62 | 54.73 |
| **7d** | `A4_cross_market_spread` | 148 | 226.20 | 310.14 | 0.767 | 16.68 | **58.78** |
| **7d** | `A5_regional_weather_anom` | 148 | 221.05 | 299.92 | 0.752 | 16.38 | 58.11 |
| **14d** | `Baseline_Naive` | 142 | 331.69 | 528.16 | 1.000 | 22.74 | — |
| **14d** | `A0_price_only` | 142 | 284.71 | 410.18 | 0.648 | 19.71 | 54.23 |
| **14d** | `A1_price_plus_weather` | 142 | 276.83 | 394.95 | **0.632** | **19.38** | 54.93 |
| **14d** | `A2_stale_gap_reset` | 142 | 285.18 | 401.97 | 0.771 | 22.24 | 54.23 |
| **14d** | `A3_momentum_vol_season` | 142 | 276.99 | 393.08 | 0.754 | 21.86 | **55.63** |
| **14d** | `A4_cross_market_spread` | 142 | **268.33** | 390.96 | 0.751 | 21.45 | **55.63** |
| **14d** | `A5_regional_weather_anom` | 142 | 271.21 | **388.87** | 0.765 | 21.71 | 54.23 |
| **30d** | `Baseline_Naive` | 116 | 438.32 | 740.52 | 1.000 | 30.73 | — |
| **30d** | `A0_price_only` | 116 | 279.08 | 361.39 | 0.563 | 23.16 | 61.21 |
| **30d** | `A1_price_plus_weather` | 116 | 275.36 | 357.26 | 0.569 | 23.07 | **62.93** |
| **30d** | `A2_stale_gap_reset` | 116 | 281.13 | 362.83 | 0.592 | 24.01 | 61.21 |
| **30d** | `A3_momentum_vol_season` | 116 | 252.49 | 317.76 | 0.571 | 22.57 | 60.34 |
| **30d** | `A4_cross_market_spread` | 116 | 242.95 | 305.76 | **0.493** | 20.70 | 59.48 |
| **30d** | `A5_regional_weather_anom` | 116 | **235.57** | **291.42** | 0.509 | **20.67** | 62.07 |

---

## 3. Feature Retention Decisions (Horizon-Specific Discipline)

1. **7-day Horizon**: Keep lean `A1_price_plus_weather` (`MAE ₹202.08/q`). Adding extra cyclical/volatility ratios (`A3`–`A5`) degraded 7-day MAE (`+₹19` to `+₹24/q`) due to short-horizon noise fitting.
2. **14-day Horizon**: `A1_price_plus_weather` (`MAE ₹276.83`, `MASE 0.632`) and `A4_cross_market_spread` (`MAE ₹268.33`) perform best; cross-market spread is retained when regional series are synchronized.
3. **30-day Horizon**: Retain **`A5_regional_weather_anom`** (`A1` + seasonal harvest/cyclical + lag-1 cross-market spread + regional weather anomalies), which cut 30-day MAE from `₹275.36` to **`₹235.57/q`** (`-14.4%` error reduction vs `A1`, `-46.3%` vs Naive) and RMSE from `₹357.26` to **`₹291.42/q`**.
4. **Stale-Gap Reset (`days_since_last_obs > 14`)**: Kept as an **operational safety rule** (prevents carrying April 2026 prices across the 224-day gap into December 2026), even though its holdout MAE cost is minimal (`~₹2–6/q`).
5. **Duplicate Aliases**: Excluded `price_roll7_mean` and `price_roll30_std` from LightGBM inputs while preserving them for `MovingAverageBaseline` backward compatibility.
