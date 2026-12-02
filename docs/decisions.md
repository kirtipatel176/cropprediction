# Decisions Log

Record key design, data, modeling, and AI-assistance decisions here.

| Date | Area | Decision | Rationale |
| --- | --- | --- | --- |
| 2026-12-02 | Repo | Initialized FarmPrice Advisor scaffold | Follows 18-week implementation guide |
| 2026-12-02 | Cleaning | Added `grade` to `KEY` and `dayfirst=True` date parsing | Snapshot `2026-12-01` contains multiple grades per variety (`241` false duplicates without `grade`) and uses `DD/MM/YYYY` + `*_x0020_Price` column names |
| 2026-12-02 | Ingestion | Added `DataGovInClient` + partitioned raw Parquet writer + incremental dedup | `agmarknet` PyPI package requires Python >= 3.10 (local env is 3.9.6), whereas `data.gov.in` REST API works on Python 3.9+ with an API key |
| 2026-12-02 | Config | Configured 6 Gujarat candidate markets with Open-Meteo verified coordinates | All 6 markets reported Onion, Potato, and Tomato in the `2026-12-01` snapshot across Saurashtra, North, Central, and South Gujarat |
| 2026-12-02 | Validation | Implemented non-destructive `flag_*` columns and Sunday vs non-Sunday gap separation | Preserves raw anomalies for inspection and distinguishes weekly market holidays from true missing data |
| 2026-12-02 | Phase 2 Merge | Resolved canonical `market_id` from `market_registry` by `(state, market)` before `many_to_one` weather join | Prevents mismatch between custom config market IDs (e.g. `gj_surat_apmc`) and auto-generated slug IDs; enforces zero duplicate rows on merge |
| 2026-12-02 | Missing Policy | Prohibited forward-filling/interpolating target `modal_price` in `build_daily_calendar` | Avoids synthetic target observations that distort forecast accuracy and interval calibration |
| 2026-12-02 | Historical Data | Acquired 2023–2026 Gujarat Onion/Potato/Tomato partitions from Hugging Face `Devapriyaraja/mandi-india-daily-prices-2001-2026` | Unblocked multi-year historical coverage (`19,473` pilot rows across `8` Gujarat APMCs) while `api.data.gov.in` timed out |
| 2026-12-02 | Name Norm | Stripped trailing `APMC` suffix and normalized parenthesis spacing in `normalize_market_name` | Agmarknet renamed markets in late 2025 (e.g. `Surat` -> `Surat APMC`); normalization unifies 2023–2026 history into continuous series |
| 2026-12-02 | Phase 3 Features | Forward-filled prior observed prices only for lag/rolling inputs while preserving un-filled `price_lag_0` and `target_h*` | Prevents dropping Monday rows after Sunday market closures while keeping targets 100% real and leak-free |
| 2026-12-02 | Phase 3 Modeling | Selected pooled `lightgbm_global`, `lightgbm_tuned`, and `WeightedEnsemble` over `ETS`/`SARIMA`/`Prophet`/`MLP`/deep sequence models | `lightgbm_global` & `lightgbm_tuned` achieved lowest holdout MAE across 7d/14d/30d (`₹193.2`, `₹253.4`, `₹222.0`); 671–1,008 irregular rows per series do not justify LSTM/TFT |
| 2026-12-02 | Phase 4 XAI | Used LightGBM native TreeSHAP (`pred_contrib=True`) with optional `shap.TreeExplainer` fallback | Computes exact additive feature contributions without requiring `shap` compilation on Python 3.9; translated to jargon-free Gujarati/English |
| 2026-12-02 | Phase 4 DB & API | Added SQLAlchemy 2.0 schema (`risk_analyses` linked via FK to `recommendations`) and FastAPI `/api/v1/*` routes | Supports PostgreSQL and SQLite, avoids duplicating forecast payloads, and enforces consent + `user_id_hash` pseudonymization |
| 2026-12-02 | Phase 3 Fix | Fixed 3-tuple unpack bug on `experiments.py:425` (`_build_series_calendar` -> `series_cache`) | Unblocked `test_run_experiments_reproducible_on_tiny_synthetic_panel` and artifact saving |
| 2026-12-02 | Phase 5 DB & Auth | Normalized 17-entity PostgreSQL/SQLite schema with Alembic migrations, PBKDF2-HMAC-SHA256 passwords, and HS256 bearer tokens | Replaced `InMemoryAdviceStore` default, added transactional persistence, forecast caching, and zero-dependency cryptographic auth |
| 2026-12-02 | Phase 5 ML Serving | Cached pre-trained `.joblib` artifacts in `MLModelService` + DB `forecasts` cache, with `FARMPRICE_STRICT_PRETRAINED` guard | Eliminated per-request model training when artifacts exist and returned explicit `503` if pre-trained models are missing in strict mode |
| 2026-12-02 | Phase 5 Frontend | Built Next.js 14 + TypeScript + Tailwind + Recharts + RHF/Zod app with Gujarati first-class localization (`gu`/`hi`/`en`) and offline-safe system fonts | Ensures mobile-first farmer usability and reproducible Docker/CI builds without external Google Fonts dependency |
