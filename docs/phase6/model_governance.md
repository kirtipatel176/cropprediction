# Monitoring and Model Governance

## 1. Operational Monitoring Signals & Thresholds
| Signal | Source | Warning Threshold | Action |
| --- | --- | --- | --- |
| Price data freshness | `/health/pipeline`, `days_since_update` | `> 3` days | Set `is_stale = True`, surface warning in UI & alerts |
| Weather data freshness | `weather_quality_report.csv` | Coverage `< 95%` | Fall back to last known observed features; log alert |
| Forecast interval coverage | `holdout_evaluation` / conformal calibration | `< 70%` or `> 90%` (for 80% nominal) | Flag `reliability = low`, widen or recalibrate window |
| Forecast error drift | Walk-forward / live realized MAE vs `naive` | Model MAE `> 1.15 * naive_MAE` | Trigger investigation; fall back to baseline if persistent |
| API & Pipeline health | `/health`, `/health/database`, `/health/model` | Non-200 or `artifacts_available < 72` | Page operator; block promotion |

## 2. Model Governance & Promotion Rules
- **Version Tracking**: Every model artifact in `models/registry.json` records `data_version` (SHA-256 prefix of `master_dataset.parquet`), `validation_window`, `holdout_window`, `ensemble_components`, `ensemble_weights`, and MLflow Experiment ID (`965887609176913065`).
- **Promotion Gate (`evaluate_promotion_gate` in `pipelines/train.py`)**: A candidate model is **never** promoted solely for being newer; it must beat the naive baseline on comparable chronological validation folds and pass leakage + calibration checks.
- **Deprecation & Rollback**: Keep previous `models/` snapshot and `registry.json` before overwriting; if live error degrades, revert to prior `models/` snapshot or `naive` fallback.
