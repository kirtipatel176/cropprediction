# Phase 8 — Weather Provenance & Ablation Report

## 1. Weather Data Taxonomy & Provenance Correction

Prior documentation referred to Open-Meteo Archive records as "observed weather". Phase 8 explicitly separates weather sources by physical provenance:

| Category | API / Source | Physical Meaning | Current Status in FarmPrice |
|---|---|---|---|
| **Historical Weather Reanalysis** | `archive-api.open-meteo.com/v1/archive` (`WEATHER_DATA_TYPE = "historical_reanalysis"`) | Gridded ERA5/reanalysis estimates interpolated to APMC coordinates | **Active** (`19,473 / 19,473` rows, `100.0%` match across `8` markets) |
| **Weather-Station Observations** | IMD / AWS physical rain-gauge & thermometer stations | Direct local sensor measurements | **Not ingested** |
| **Archived Historical Forecast Runs** | `historical-forecast-api.open-meteo.com/v1/forecast`, `previous-runs-api.open-meteo.com/v1/forecast` | Weather forecasts actually issued *on or before* timestamp `t` | **Supported in config/client (`src/farmprice/ingest/weather.py`)**; requires live network |
| **Operational Weather Forecasts** | `api.open-meteo.com/v1/forecast` | Live 7–14 day forecasts for inference | **Endpoint registered**; requires live network |

Updated `src/farmprice/ingest/weather.py` to label `WEATHER_DATA_TYPE = "historical_reanalysis"` and distinguish reanalysis from direct station measurements.

---

## 2. Leakage Control Rule

- Historical price models at forecast origin `t` **never** use realized weather from `t+1 .. t+h`.
- All weather features (`rain_lag_1`, `rain_lag_7`, `rain_7d`, `rain_30d`, `tmax_lag_1`, `tmax_roll7`, `tmin_lag_1`, `tmin_roll7`, `temp_range`, `seasonal_rain_hist`) use only timestamps `<= t`.

---

## 3. Controlled Weather Ablation (`A0_price_only` vs `A1_price_plus_weather`)

Evaluated on identical untouched 2026 holdout observations (`2026-01-01` → `2026-04-20`) with `lightgbm`:

| Horizon | `n_obs` | `A0_price_only` MAE | `A1_price_plus_weather` MAE | MAE Δ | `A0` RMSE | `A1` RMSE | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **7 days** | 148 | ₹203.83 | **₹202.08** | −₹1.75 | ₹281.91 | **₹275.52** | Slight improvement |
| **14 days** | 142 | ₹284.71 | **₹276.83** | −₹7.88 | ₹410.18 | **₹394.95** | Measurable improvement |
| **30 days** | 116 | ₹279.08 | **₹275.36** | −₹3.72 | ₹361.39 | **₹357.26** | Slight improvement |

### Conclusion
Historical reanalysis weather features (`rain_*`, `tmax_*`, `tmin_*`) produce modest but consistent out-of-sample MAE and RMSE reductions across all three horizons (`-₹1.75` to `-₹7.88/q`) and are retained as origin-safe context features.
