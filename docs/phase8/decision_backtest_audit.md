# Phase 8 — Historical Farmer Decision Backtest Audit

## 1. Leakage & Integrity Verification (`1,794` Simulated Decisions)

Audited `src/farmprice/evaluate/decision_backtest.py` and `data/reports/decision_backtest_details.csv` (`598` decision dates × `3` horizons = `1,794` decisions across `2025-03-01` → `2026-03-20`):

| Audit Check | Status | Verification Evidence |
|---|---|---|
| **No Future Leakage** | Passed | Models at block `b_start` fit strictly on rows with `t + h <= b_start`; features at `t` use `<= t` only |
| **Actual Sale Date Alignment** | Passed | `_find_available_price` resolves realized sale price on `t + h` or next open market day (`+0..3` days) |
| **Market Availability Accounted** | Passed | Decisions only evaluated on observed trading dates `d in p_map`; missing future windows excluded |
| **Comparable Lot Quantities** | Passed | Baseline (`sell_immediately`) and all alternatives evaluate identical `20.0` quintal lots |
| **Storage & Spoilage Math** | Passed | `_realize_wait_net` applies weekly storage (`₹/q/wk`) + crop-specific spoilage loss (`sellable_frac = 1 - spoilage`) + selling expenses |

---

## 2. Action Breakdown & Realized Outcomes (`data/reports/decision_backtest_details.csv`)

| Recommended Action | Count | Share | Mean Diff vs Sell Now (₹/q) | % Worse Than Sell Now |
|---|---:|---:|---:|---:|
| `CONSIDER_ANOTHER_MANDI` | 905 | 50.4% | **+367.24** | 0.33% (`3` cases) |
| `LOW_CONFIDENCE` | 605 | 33.7% | 0.00 | 0.00% |
| `SELL_NOW` | 283 | 15.8% | 0.00 | 0.00% |
| `CONSIDER_WAITING` | 1 | 0.1% | −44.18 | 100.00% |
| **All Recommended (`1,794`)** | **1,794** | **100.0%** | **+185.23** | **0.22%** |

### Worst Historical Downside Cases
1. `2025-08-16` · **Dahod Tomato** (`7d`, `14d`, `30d`) · `CONSIDER_ANOTHER_MANDI`: `₹3,433.11/q` realized vs `₹3,645.62/q` local (**`−₹212.51/q`**).
2. `2025-06-07` · **Dahod Potato** (`7d`) · `CONSIDER_WAITING`: `₹1,373.94/q` realized vs `₹1,418.12/q` (**`−₹44.18/q`**).

---

## 3. Transport & Handling Cost Sensitivity Analysis (`CONSIDER_ANOTHER_MANDI`)

Because **virtually 100% of simulated upside comes from cross-mandi comparison** (`CONSIDER_ANOTHER_MANDI`, median gain `₹298.34/q`, 25th percentile `₹114.75/q`, 75th percentile `₹495.64/q`), we stress-tested unmodeled extra transport/handling penalties:

| Extra Transport / Handling Shock (₹/q) | Mean Net Diff (₹/q) | % of Alt-Mandi Decisions Still Positive |
|---:|---:|---:|
| `+₹0/q` (baseline) | +367.24 | 84.3% |
| `+₹50/q` | +317.24 | 83.6% |
| `+₹100/q` | +267.24 | 77.2% |
| `+₹150/q` | +217.24 | 71.5% |
| `+₹200/q` | +167.24 | 63.6% |

### Honest Caveat
These numbers are **historical backtest simulations**, not actual farmer income gains. Real-world field verification requires testing actual transport quotes, mandi queue delays, and quality grading differences in the planned Gujarat farmer pilot.
