# Phase 8 Weather Join Validation Report

**Weather Source**: Open-Meteo Archive API (`archive-api.open-meteo.com/v1/archive`)  
**Weather Data Type**: Historical Reanalysis (`open_meteo_archive`), **not** direct ground-station observations.  
**Timezone**: `Asia/Kolkata`  
**Variables**: `rain_mm` (mm), `temperature_max` (°C), `temperature_min` (°C), `temperature_mean` (°C)

---

## 1. Provenance & Separation

- Existing `2023-01-01`–`2026-12-01` weather records (`11,448` rows across 8 pilot markets) were preserved untouched.
- Historical `2002-01-01`–`2022-12-31` reanalysis records were fetched for the 8 verified pilot market coordinates and combined into `data/interim/weather_clean/weather_clean_2002_2026.parquet` (`72,808` rows, `0` missing `rain_mm`, `0` missing `temperature_max`).
- Price and weather datasets remain separately traceable and are joined via `many_to_one` on `(date, market_id)` so weather records never multiply price rows.
- For historical forecast simulation and walk-forward evaluation, only weather information up to forecast origin `t` is used (no realized future weather leakage).

---

## 2. Join Validation Results

| Metric | Value |
| --- | ---: |
| Price input rows (8 pilot markets) | 93,001 |
| Master output rows | 93,001 |
| Rows with matched weather | 93,001 |
| Rows missing weather | 0 |
| Weather match coverage | **100.0%** |
| Unmatched markets | 0 |
| Duplicate rows after merge | 0 |
