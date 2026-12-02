# Phase 1–5 Audit Report (Pre-Pilot Verification)

**Audit Date:** 2026-12-02  
**Auditor Scope:** Full codebase, automated tests, linter, dataset, models, backend API, database, frontend build, and deployment configuration.

## 1. Component Status Matrix

| Phase | Component | Classification | Verification Evidence |
| --- | --- | --- | --- |
| 1 | Historical Data Acquisition & Coverage | **Verified complete** | `data/raw/prices/{onion,potato,tomato}` (`2023–2026` from Hugging Face + `2026-12-01` snapshot); `coverage_report.csv` (`24` pairs); `test_ingest.py` passes. *(Note: `2026-04-21..2026-11-30` gap exists.)* |
| 2 | Data Cleaning, Weather Integration & Master Dataset | **Verified complete** | `master_dataset.parquet` (`19,473` rows, `100%` Open-Meteo weather match, `0` merge duplicates); `test_clean.py` & `test_master.py` pass. |
| 3 | EDA, Feature Engineering & Forecasting Models | **Verified complete** | `6` EDA notebooks + charts; `model_comparison.csv` & `holdout_evaluation.csv` (`2026` holdout `lightgbm_global` / `lightgbm_tuned` beat `naive` on 7/14/30d); `72` artifacts in `models/`; `test_features.py` & `test_models.py` pass. |
| 4 | Prediction Intervals & Calibration | **Partially complete** | Conformal intervals operational (`models/conformal.py`, `risk_analysis.py`), but empirical coverage on holdout for `Onion`/`Surat` (`63.3%`) is below nominal `80%` (correctly surfaced via `uncertainty_disclaimer` & `warnings`). |
| 4 | Mandi Comparison, Explanations & Decision Engine | **Verified complete** | `mandi_comparison.py`, `explanations.py`, `decision_engine.py`, `anomaly_detection.py`, `alerts.py` verified via unit tests and live API `200 OK` checks. |
| 5 | FastAPI Backend & Persistence | **Verified complete (SQLite) / Requires real-world validation (PostgreSQL)** | `ruff check .` (`0` errors), `pytest -q` (`62 passed`), all 10 `/api/v1/*` endpoints return `200 OK`; PostgreSQL live instance not tested in sandbox. |
| 5 | Frontend & Gujarati Localization | **Verified complete (Build/Tests) / Requires real-world validation (Native Speaker & Field UX)** | `tsc --noEmit` (`0` errors), `vitest run` (`5 passed`), clean `next build` on Node 20 (`11/11` pages). Native-speaker review & low-bandwidth field test pending. |
| 5 | Telegram / WhatsApp Notifications | **Partially complete** | Bot handler (`bot.py`) and alert subscription/history persistence tested with mocked senders; live Telegram/WhatsApp tokens not configured or tested externally. |
| 5 | Daily Pipeline, Docker & CI/CD | **Partially complete** | `.github/workflows/ci.yml`, `Dockerfile`, `docker-compose.yml` present; `docker` daemon unavailable in current environment so live container build/run not executed. |
| 6 | Real Farmer Pilot (20–50 Farmers) | **Not implemented / Pending recruitment** | Protocols, consent forms, and surveys prepared; no real farmer recruitment or field deployment conducted yet. |

## 2. Critical Defects Found & Resolved During Audit
1. **Stale `.next` cache collision on `next build`**: Running `next build` over an existing `next dev` `.next/` directory on Node 23 caused `PageNotFoundError: /_document`. **Resolved & verified**: clean `rm -rf .next` + Node 20 (`v20.19.0`) builds `11/11` static pages cleanly.
2. **Frontend `—` / `Insufficient data` symptom**: Confirmed caused by starting Next.js without running FastAPI (`uvicorn` on port `8000`) concurrently; all 10 `/api/v1/*` endpoints verified `200 OK` when backend is active.
