# Final Forecast and Recommendation Validation

## 1. Independent Forecast Validation (Untouched 2026 Holdout: `2026-01-01` → `2026-04-20`)
All models were trained strictly before `2026-01-01 - horizon` with zero tuning or ensemble weight selection on 2026 data.

### Aggregate Holdout Metrics (Across 8 Gujarat Markets × 3 Crops)
| Horizon | Best Model | Best MAE (₹/q) | Best RMSE (₹/q) | Best MASE | Best Dir. Acc. | Naive MAE (₹/q) |
| --- | --- | --- | --- | --- | --- | --- |
| **7 days** | `lightgbm_global` | `193.21` | `224.83` | `0.638` | `58.1%` | `220.14` (`18.5%`) |
| **14 days** | `lightgbm_global` | `253.39` | `294.97` | `0.592` | `51.7%` | `288.09` (`17.1%`) |
| **30 days** | `lightgbm_tuned` | `222.00` | `255.25` | `0.500` | `59.7%` | `424.05` (`22.0%`) |

### Per-Crop & Market Observations
- **Tomato** (`CV = 79.6%`): Strongest ML gains (`7d: ₹311.1`, `14d: ₹421.5`, `30d: ₹300.7`; `DirAcc 69.0%–73.7%`).
- **Onion**: `7d lightgbm_global (₹168.3)`, `14d naive (₹148.5)` during calm Jan–Apr prices, `30d ensemble (₹149.6)`.
- **Potato**: `7d lightgbm_global (₹100.2)`, `14d naive (₹125.5)` vs `lightgbm_global (₹125.8, DirAcc 52.6%)`, `30d lightgbm_global (₹196.0)`.
- **Uncertainty Calibration**: Live `GET /api/v1/forecast` check for `Onion` at `Surat` (`7d`) reported `63.3%` empirical holdout coverage vs `80.0%` nominal target (`reliability = low` + automatic warning).

## 2. Historical Recommendation Simulation (`decision_backtest.py`, `2025–2026`)
Simulated `1,794` historical decisions (`598` per horizon) using only information available at each decision timestamp, accounting for transport, loading/unloading, commission, storage, and crop spoilage:

| Strategy | Decisions | Mean Net (₹/q) | Diff vs Sell Now (₹/q) | % Worse Than Sell Now |
| --- | --- | --- | --- | --- |
| `sell_immediately` | 598 | `1,438.10` | `0.00` | `0.00%` |
| `wait_7d` (blind) | 598 | `1,344.62` | `-93.48` | `68.39%` |
| `wait_14d` (blind) | 598 | `1,276.14` | `-161.96` | `70.74%` |
| `wait_30d` (blind) | 598 | `1,076.24` | `-361.86` | `76.42%` |
| **`recommended_all_horizons`** | **1,794** | **`1,623.34`** | **`+185.23` (`+15.49%`)** | **`0.22%`** |

### Evidence Classification
1. **Historical simulation**: Completed (`+₹185.23/q` simulated mean difference, driven primarily by mandi comparison & avoiding blind waiting losses).
2. **Farmer-reported experience**: **Pending** (real pilot not yet conducted).
3. **Actual observed financial outcomes**: **Not yet demonstrated** (cannot claim real-world farmer income increase without field evidence).
