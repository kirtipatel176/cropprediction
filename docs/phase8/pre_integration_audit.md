# Phase 8 Pre-Integration Audit

**Date**: 2026-12-02  
**Scope**: Complete repository, data, pipeline, model, database, and test-suite audit prior to integrating the Kaggle historical Indian mandi-price archive (`khandelwalmanas/daily-commodity-prices-india`).

---

## 1. Environment & Dependency Findings

- **System & Production Venv**: `.venv/bin/python` is **Python 3.9.6** (`requires-python = ">=3.9"` in `pyproject.toml`).
- **Installed Core Packages in `.venv`**:
  - `pandas 2.3.3`
  - `pyarrow 20.0.0`
  - `pydantic 2.13.5`
  - `lightgbm 4.6.0`
  - `optuna 5.0.0`
  - `pytest`, `ruff`, `fastapi`, `sqlalchemy`, `alembic`, `statsmodels`, `prophet`, `mlflow`
- **Missing Ingestion Tools in `.venv`**: `kagglehub`, `duckdb`, and `polars` are not currently installed in `.venv`.
- **Compatibility Note**: We must preserve `.venv` (Python 3.9.6) for existing production compatibility and either use a dedicated ingestion environment or install compatible `kagglehub` / `duckdb` packages without breaking existing `.venv` dependencies.

---

## 2. Existing Raw & Processed Data Inventory

### A. Historical Gujarat Raw Parquet (`data/raw/prices/`)
12 yearly per-crop Parquet files from `Devapriyaraja/mandi-india-daily-prices-2001-2026` (Hugging Face):
- **Onion**: 2023 (`5,682`), 2024 (`6,646`), 2025 (`6,037`), 2026 (`627`) -> `18,992` rows
- **Potato**: 2023 (`4,602`), 2024 (`6,503`), 2025 (`6,520`), 2026 (`601`) -> `18,226` rows
- **Tomato**: 2023 (`5,320`), 2024 (`6,951`), 2025 (`7,031`), 2026 (`687`) -> `19,989` rows
- **Total Historical Gujarat Raw**: `57,207`? Wait — let's check exact sum: `18,992 + 18,226 + 19,989 = 57,207`? Wait: let's check `5682+6646+6037+627 + 4602+6503+6520+601 + 5320+6951+7031+687`:
  - `5682+6646+6037+627 = 18992`
  - `4602+6503+6520+601 = 18226`
  - `5320+6951+7031+687 = 19989`
  - `18992 + 18226 + 19989 = 57207`! (Notice `data_card.md` reported `57,206` — we observed `57,207` raw rows across the 12 files!).
- **Schema**: `['State', 'District', 'Market', 'Commodity', 'Variety', 'Grade', 'Arrival_Date', 'Min_Price', 'Max_Price', 'Modal_Price', 'Commodity_Code']`.

### B. All-India Daily Snapshot (`data/raw/prices_snapshot_20261201.csv.gz`)
- **Rows**: `17,340`
- **Date**: `2026-12-01`
- **Schema**: `['State', 'District', 'Market', 'Commodity', 'Variety', 'Grade', 'Arrival_Date', 'Min_x0020_Price', 'Max_x0020_Price', 'Modal_x0020_Price']` (`DD/MM/YYYY` format).

### C. Existing Master Dataset (`data/processed/master_dataset.parquet`)
- **Rows**: `19,473`
- **Columns (18)**: `['date', 'state', 'district', 'market', 'market_id', 'commodity', 'variety', 'grade', 'min_price', 'max_price', 'modal_price', 'arrivals', 'rain_mm', 'temperature_max', 'temperature_min', 'data_quality_flag', 'price_source', 'weather_source']`
- **Date Range**: `2023-01-01` to `2026-12-01` (`1,146` distinct dates), with a gap from `2026-04-21` through `2026-11-30`.
- **Pilot Markets (8)**:
  - `gj_dahod_veg_market_apmc` (`Dahod (Veg. Market)`)
  - `gj_deesa_veg_yard_apmc` (`Deesa (Deesa Veg Yard)`)
  - `gj_kapadvanj_apmc` (`Kapadvanj`)
  - `gj_mehsana_veg_apmc` (`Mehsana (Mehsana Veg)`)
  - `gj_padra_apmc` (`Padra`)
  - `gj_porbandar_apmc` (`Porbandar`)
  - `gj_rajkot_veg_sub_yard_apmc` (`Rajkot (Veg.Sub Yard)`)
  - `gj_surat_apmc` (`Surat`)
- **Pilot Crops (3)**: `Onion`, `Potato`, `Tomato`.

### D. Existing Weather Data (`data/raw/weather/` & `data/interim/weather_clean/weather_clean.parquet`)
- 14 Parquet files in `data/raw/weather/` from Open-Meteo Archive API (`open_meteo_archive`, `historical_reanalysis`), covering `2023-01-01` to `2026-12-01` for the 8 pilot markets (plus earlier `2023-12-01`–`2026-12-01` fetches).

---

## 3. Codebase & Pipeline Audit

### A. Canonical Column Names & Normalization (`src/farmprice/clean/`)
- `prices_clean.py`: `COLUMN_MAP` maps `Arrival_Date`/`arrival_date` -> `date`, `State`/`state_name` -> `state`, `District`/`district_name` -> `district`, `Market`/`market_name` -> `market`, `Commodity`/`cmdt_name` -> `commodity`, `Variety`/`variety_name` -> `variety`, `Grade`/`grade_name` -> `grade`, `Min_Price`/`Min_x0020_Price` -> `min_price`, `Max_Price`/`Max_x0020_Price` -> `max_price`, `Modal_Price`/`model_price`/`Modal_x0020_Price` -> `modal_price`, `Arrivals`/`arrival_qty` -> `arrivals`, `Unit`/`unit_name_price` -> `unit`.
- `checks.py`: Deduplication key `KEY = ["date", "market", "commodity", "variety", "grade"]`. Non-destructive `flag_*` columns + past-only rolling median/MAD outlier detection (`window=30, k=6.0`).
- `markets.py`: `normalize_market_name` normalizes parenthesis spacing and strips trailing `APMC` suffix. `make_market_id` generates `<state>_<market>` slug; `master.py` overrides `market_id` from `config/config.yaml` registry by `(state, market)` before `many_to_one` weather join.
- `master.py`: `build_master_dataset` loads all files in `data/raw` via `load_raw_prices` (currently loads all into Pandas in-memory — **critical**: must NOT load the 76M-row Kaggle archive via `load_raw_prices`!).

### B. Feature Engineering & Modeling (`src/farmprice/features/build.py`, `evaluate/`, `models/`, `pipelines/`)
- `build_features(df, horizons)` requires a `DatetimeIndex` on a single market-crop series. It forward-fills `modal_price` **only** for input lag/rolling features (`obs_price = raw_price.ffill()`), while keeping `price_lag_0` and `target_h{h}` strictly un-filled.
- `walk_forward.py`: Expanding-window walk-forward with `horizon`-day gap between train end and test start to prevent target leakage.
- `train.py`: `run_training` runs `run_experiments`, evaluates promotion gate against `data/reports/best_model_per_crop_horizon.csv` (rejects if candidate mean MAE regresses > 2%), and syncs `models/registry.json` + DB.
- `serve/database.py`: 17-entity SQLAlchemy 2.0 schema with Alembic (`alembic/versions/625eb23db1de_initial_phase5_schema.py`).

### C. Baseline Test & Lint Status
- `ruff check src tests`: **All checks passed**.
- `pytest -q`: **62 passed** in `28.64s`.

---

## 4. Key Risks & Constraints Identified for Phase 8

1. **In-Memory Loading Risk**: `load_raw_prices(data/raw)` recursively reads every `.parquet`, `.csv`, `.csv.gz` under `data/raw` into Pandas. Placing `data/raw/kaggle_mandi/` under `data/raw/` would cause `load_raw_prices("data/raw")` to attempt loading 76M rows into Pandas and OOM! We must either exclude `kaggle_mandi` from `load_raw_prices` default recursive scan or handle it cleanly so existing `build_master_dataset` calls don't OOM.
2. **Row Count Discrepancy**: `data_card.md` states 57,206 rows in `data/raw/prices/`, whereas actual count across the 12 Parquet files is `57,207` rows.
3. **Python 3.9.6 Environment**: Existing `.venv` is Python 3.9.6; we need to set up a clean ingestion environment (or install `duckdb` & `kagglehub`) and verify Kaggle API credentials.
