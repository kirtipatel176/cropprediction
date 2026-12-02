# Phase 8 Model Compatibility & Evaluation Report

**Baseline**: Pre-Phase 8 (`19,473` rows, `2023-01-01`–`2026-12-01`), preserved in `data/reports/baseline_phase3/`  
**Phase 8**: Reconciled Pilot (`93,001` rows, `2002-04-01`–`2026-12-01`), promoted to `models/` and `data/reports/`  
**Evaluation Protocol**: Chronological walk-forward validation (`2025-01-01`–`2025-12-31`) + untouched 2026 holdout (`2026-01-01`–`2026-04-20`, `770` paired evaluations across 8 markets × 3 crops × 3 horizons).

---

## 1. Aggregate Untouched 2026 Holdout Comparison

| Horizon | Baseline Best MAE (₹/q) | Phase 8 Best MAE (₹/q) | Change |
| --- | ---: | ---: | ---: |
| **7 days** | 193.21 | **169.49** | **-12.28%** |
| **14 days** | 231.85 | **206.34** | **-11.00%** |
| **30 days** | 215.45 | **199.55** | **-7.38%** |
| **Overall Mean** | **213.50** | **191.79** | **-10.17%** |

---

## 2. Per-Crop & Horizon Breakdown (Untouched 2026 Holdout)

| Crop | Horizon | Baseline Model (MAE ₹/q) | Phase 8 Best Model (MAE ₹/q) | MAE Δ | Dir. Acc. (Base → Phase 8) |
| --- | ---: | --- | --- | ---: | --- |
| Onion | 7d | `lightgbm_global` (168.32) | `ensemble` (**153.60**) | -8.74% | 54.9% → **57.4%** |
| Onion | 14d | `naive` (148.53) | `naive` (148.53) | 0.00% | 23.6% → 23.6% |
| Onion | 30d | `ensemble` (149.62) | `moving_avg_7d` (150.88) | +0.84% | 51.6% → 48.1% |
| Potato | 7d | `lightgbm_global` (100.20) | `lightgbm_global` (**86.31**) | -13.87% | 49.1% → 45.0% |
| Potato | 14d | `naive` (125.51) | `lightgbm_global` (**93.03**) | -25.88% | 21.4% → **70.0%** |
| Potato | 30d | `lightgbm_global` (196.01) | `lightgbm_global` (**126.04**) | -35.70% | 47.0% → **66.0%** |
| Tomato | 7d | `lightgbm_global` (311.12) | `lightgbm` (**268.56**) | -13.68% | 70.4% → 63.4% |
| Tomato | 14d | `lightgbm_global` (421.50) | `ensemble` (**377.44**) | -10.45% | 69.0% → **71.5%** |
| Tomato | 30d | `lightgbm_tuned` (300.71) | `lightgbm` (321.74) | +6.99% | 73.7% → **80.3%** |

## 3. Conclusion

Extending the training history back to 2002 (`93,001` rows vs `19,473` rows) yielded a **-10.17% overall MAE reduction** on the untouched 2026 holdout, with particularly strong gains on Potato 14d/30d (`-25.88%` / `-35.70%`) and Tomato 7d/14d (`-13.68%` / `-10.45%`). The updated models passed the promotion gate and were synced to `models/registry.json` (`data_version = 4fcada7ee3f9`) and `data/farmprice.db`.
