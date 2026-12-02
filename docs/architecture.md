# System Architecture — FarmPrice Advisor

```text
Agmarknet / data.gov.in / Hugging Face ──▶ ingest/prices.py ──▶ data/raw/prices/
Open-Meteo Archive API                 ──▶ ingest/weather.py ─▶ data/raw/weather/
                                                │
                                                ▼
                                     clean/{checks,markets,prices_clean,master}.py
                                                │
                                                ▼
                                 data/processed/master_dataset.parquet (19,473 rows)
                                                │
                 ┌──────────────────────────────┴──────────────────────────────┐
                 ▼                                                             ▼
       features/build.py                                             intelligence/
       models/{baselines,stat_models,gbm,conformal,ensemble}.py      {mandi_comparison,risk_analysis,
       evaluate/{experiments,decision_backtest}.py                    anomaly_detection,explanations,alerts}.py
                 │                                                             │
                 └──────────────────────────────┬──────────────────────────────┘
                                                ▼
                               FastAPI (src/farmprice/serve/api.py :8000)
                               SQLAlchemy (SQLite / PostgreSQL) + Telegram/WhatsApp Bot
                                                │
                                                ▼
                               Next.js 14 Gujarati-First UI (frontend/ :3000)
```

- **Data Layer**: Immutable raw files -> cleaned Parquet -> `master_dataset.parquet` (`19,473` rows, `8` Gujarat APMCs × `3` crops).
- **ML Layer**: Leak-free calendar features (`build.py`), chronological walk-forward validation (`2025`), untouched holdout (`2026`), LightGBM + Ensemble artifacts (`models/registry.json`), MLflow (`mlruns/`).
- **Intelligence & Advice**: Net-value mandi comparison (`mandi_comparison.py`), conformal intervals (`conformal.py`), TreeSHAP explanations (`explanations.py`), farmer-context decision engine (`decision_engine.py`).
- **Serving & Frontend**: FastAPI routers (`src/farmprice/serve/routers/`) + Next.js 14 proxy (`frontend/next.config.mjs`).
