# Pilot Metrics Dictionary

## A. Technical & Reliability Metrics
- `api_availability_pct`: Share of `/health` and `/health/database` probes returning HTTP `200`.
- `api_latency_p50_ms` / `api_latency_p95_ms`: Request duration logged by `StructuredLoggingMiddleware`.
- `pipeline_success_rate`: Share of scheduled `farmprice.pipelines.daily` runs completing without unhandled exceptions.
- `data_freshness_days`: `today - latest_price_date` (`is_stale = True` when > 3 days).
- `model_version`: Artifact identifier from `models/registry.json` (e.g. `lgbm_h7_artifact`).

## B. Forecast Quality Metrics
- `mae`, `rmse`, `smape`, `mase`, `directional_accuracy`: Evaluated per `(crop, market, horizon)` against `naive` and `seasonal_naive` baselines.
- `empirical_coverage`: Fraction of realized outcomes falling inside `[lower_prediction_bound, upper_prediction_bound]` (target `0.80`).
- `interval_width_pct`: `(upper - lower) / current_price * 100`.

## C. User & Decision Metrics (Consented Only — Distinguished from Surveys)
- **Usage Logs**: `onboarding_completions`, `price_searches`, `forecast_views`, `mandi_comparisons`, `recommendation_views`, `notification_opt_ins`, `notification_opt_outs`, `repeat_sessions`.
- **Survey / Interview Metrics**: `unassisted_task_completion_rate`, `clarity_score`, `uncertainty_comprehension_rate`, `reported_usefulness`, `missing_info_themes`.
- *Note*: Historical backtest net outcomes are **simulation estimates**, never reported as observed farmer income gains.
