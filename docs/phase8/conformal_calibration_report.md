# Phase 8 — Conformal Uncertainty Calibration Report

## 1. Chronological Calibration Window Comparison (`90d` vs `180d` vs `365d`)

Evaluated using strictly chronological residuals from `2025` validation predictions (model trained strictly `< 2025-01-01 - h`) applied to the untouched `2026-01-01` → `2026-04-20` holdout at **80% target coverage** (`alpha = 0.20`):

| Horizon | Calibration Window | Calib Sample `n` | Target Coverage | Actual Coverage | Mean Width (₹/q) | Holdout `n` | Reliability Status |
|---:|---:|---:|---:|---:|---:|---:|---|
| **7d** | `90 days` (Oct–Dec 2025) | 212 | 80.0% | 94.6% | 1,157.74 | 148 | `medium` (over-wide) |
| **7d** | `180 days` (Jul–Dec 2025) | 1,552 | 80.0% | 93.2% | 994.48 | 148 | `medium` (over-wide) |
| **7d** | **`365 days` (Jan–Dec 2025)** | **4,748** | **80.0%** | **81.8%** | **698.72** | **148** | **`high` (well-calibrated)** |
| **14d** | `90 days` (Oct–Dec 2025) | 151 | 80.0% | 98.6% | 2,790.40 | 142 | `medium` (over-wide) |
| **14d** | `180 days` (Jul–Dec 2025) | 1,466 | 80.0% | 95.8% | 1,659.79 | 142 | `medium` (over-wide) |
| **14d** | **`365 days` (Jan–Dec 2025)** | **4,699** | **80.0%** | **85.9%** | **1,022.90** | **142** | **`medium` (best trade-off)** |
| **30d** | `90 days` (Oct–Dec 2025) | 89 | 80.0% | 100.0% | 1,914.65 | 116 | `medium` (over-wide) |
| **30d** | `180 days` (Jul–Dec 2025) | 1,105 | 80.0% | 99.1% | 1,900.87 | 116 | `medium` (over-wide) |
| **30d** | **`365 days` (Jan–Dec 2025)** | **3,973** | **80.0%** | **95.7%** | **1,526.66** | **116** | **`medium` (sharpest)** |

---

## 2. Key Calibration Findings

1. **Why 90-Day Windows Underperform Here**: The 90-day window preceding Jan 2026 (`Oct–Dec 2025`) reflects high post-monsoon price volatility and small sample counts (`89–212` rows), inflating 14-day interval width to `₹2,790/q` (`98.6%` actual coverage vs `80%` target).
2. **Why 365-Day Full-Cycle Calibration Wins**: Including a full 12-month agricultural cycle (`3,973–4,748` calibration rows) covers both Rabi stability and Kharif/monsoon shocks, bringing 7-day coverage to **`81.8%`** (within `1.8%` of the `80%` target) while cutting interval width by **40%–63%**.
3. **Reliability Policy**: Empirical coverage, calibration sample size, and recent MAE are exposed explicitly on `/api/v1/forecast` and never presented as probability guarantees.
