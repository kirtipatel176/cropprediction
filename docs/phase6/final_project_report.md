# Final Project Report — FarmPrice Advisor

## 1. Executive Summary
**FarmPrice Advisor** is an agricultural market intelligence, crop-price forecasting, and farmer decision-support platform built for Gujarat (`Onion`, `Potato`, `Tomato` across `8` APMC markets). All technical phases (Phases 1–5) are implemented and verified by automated tests (`62` backend pytest tests, `5` frontend Vitest tests, `ruff`, `tsc --noEmit`, and `next build`). **Phase 6 field pilot recruitment and execution remain pending.**

## 2. System & Data Summary
- **Data Pipeline**: `19,473` cleaned price rows (`2023-01-01` → `2026-12-01`) merged `100.0%` with Open-Meteo observed weather (`rain_mm`, `temperature_max`, `temperature_min`) into `data/processed/master_dataset.parquet`.
- **Forecasting Engine**: Chronological walk-forward validation (`2025`) and untouched holdout (`2026-01-01` → `2026-04-20`) across baselines, ETS, SARIMA, Prophet, LightGBM (`global`, `tuned`, local), and validation-weighted Ensemble (`72` artifacts in `models/`).
- **Market Intelligence**: Nearby mandi net-value comparison (transport, loading/unloading, commission), conformal uncertainty intervals, anomaly detection, and TreeSHAP explanations (`intelligence/`).
- **Platform**: FastAPI backend (`src/farmprice/serve/`) with SQLAlchemy persistence (`SQLite` / `PostgreSQL`), Next.js 14 Gujarati-first frontend (`frontend/`), and Telegram/WhatsApp bot handlers.

## 3. Pilot Status
- **Completed Offline**: Pilot protocol, Gujarati/English consent forms, privacy policy, Gujarati survey/interview guides, usability checklist, security audit, backup/restore verification, and demonstration script.
- **Pending**: Native-speaker review of Gujarati agricultural terms, live PostgreSQL + Docker Compose staging run, and 20–50 farmer pilot execution.
