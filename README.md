# FarmPrice Advisor

AI-powered agricultural market intelligence, crop-price forecasting, and farmer decision-support platform for Indian agricultural markets (Gujarat pilot: **Onion**, **Potato**, **Tomato** across **8** APMC markets).

> **Disclaimer:** FarmPrice Advisor provides estimates and decision-support information based on available market data. Actual prices may differ. Farmers should consider local market conditions, quality, transportation costs, storage costs, and their individual circumstances before making selling decisions.

## Key Capabilities

- **Data Pipeline (Phases 1–2)**: Multi-year historical price ingestion (`data.gov.in`, AGMARKNET, Hugging Face `Devapriyaraja/mandi-india-daily-prices-2001-2026`), Open-Meteo observed weather integration (`Weather data by Open-Meteo.com`), non-destructive quality checks, and Parquet master dataset (`19,473` rows, `2023-01-01` → `2026-12-01`).
- **Forecasting Engine (Phase 3)**: Leak-free calendar/lag/rolling/weather features, chronological walk-forward validation (`2025`), untouched holdout evaluation (`2026-01-01` → `2026-04-20`), LightGBM (`global`, `tuned`, local) + statistical baselines + validation-weighted ensembles (`72` model artifacts), and MLflow tracking.
- **Market Intelligence & Decision Engine (Phase 4)**: Nearby mandi net-value comparison (transport, loading/unloading, commission), conformal prediction intervals, anomaly detection, TreeSHAP explanations, and perishability/storage-aware recommendations.
- **Backend & Gujarati-First Frontend (Phase 5)**: FastAPI service (`src/farmprice/serve/`) with SQLAlchemy persistence (`SQLite` / `PostgreSQL`), Next.js 14 Gujarati-first dashboard (`frontend/`), and Telegram/WhatsApp bot handlers.

## Quick Start (Two Terminals)

1. **Terminal 1 — Start FastAPI Backend (`:8000`)**:
   ```bash
   source .venv/bin/activate
   uvicorn farmprice.serve.api:app --host 127.0.0.1 --port 8000
   ```
2. **Terminal 2 — Start Next.js Frontend (`:3000`)**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. Open **`http://localhost:3000`** (or backend Swagger docs at **`http://127.0.0.1:8000/docs`**).

## Running Tests & Quality Checks

- **Backend**:
  ```bash
  .venv/bin/ruff check .
  .venv/bin/pytest -q
  ```
- **Frontend**:
  ```bash
  cd frontend
  npm run typecheck && npm test
  rm -rf .next && npm run build
  ```

## Documentation Index
- [Architecture](docs/architecture.md) | [API Documentation](docs/api_documentation.md) | [Deployment Guide](docs/deployment_guide.md)
- [Data Card](docs/data_card.md) | [Model Card](docs/model_card.md) | [Decisions Log](docs/decisions.md)
- [Farmer User Guide (GU)](docs/farmer_user_guide_gu.md) | [Farmer User Guide (EN)](docs/farmer_user_guide_en.md)
- UI/UX Design System & Specs: `docs/design/` ([design_system.md](docs/design/design_system.md), [component_inventory.md](docs/design/component_inventory.md), [mobile_ux.md](docs/design/mobile_ux.md), [visual_qa_report.md](docs/design/visual_qa_report.md))
- Phase 6 Audit, Pilot & Governance Reports: `docs/phase6/`
# cropprediction
