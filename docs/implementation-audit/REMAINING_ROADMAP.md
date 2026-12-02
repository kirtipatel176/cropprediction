# Report 9 — Remaining Implementation Roadmap

## P0 — Critical (Architecture, Data Integrity, Security, Broken Functionality)

| Task ID | Module | Description | Reason | Dependencies | Complexity | Expected Outcome | Acceptance Criteria |
|---|---|---|---|---|---|---|---|
| P0-01 | Security | Require `FARMPRICE_SECRET_KEY` in non-dev mode (remove ephemeral random fallback) | Multi-worker Gunicorn breaks JWT validation if secret is ephemeral | None | Low | Consistent JWT validation across workers | App refuses to boot in prod mode without `FARMPRICE_SECRET_KEY` |
| P0-02 | Security | Fix `/api/v1/farmer/register` account takeover & enforce Bearer JWT in `resolve_request_user_id` | Anyone can overwrite existing `user_id` passwords or read/write other users via `X-User-Id` | P0-01 | Medium | Strict user ownership on profile, advice, and notification routes | `register` rejects existing `user_id` (409); `X-User-Id` bypass removed; tests pass |
| P0-03 | Security | Add `require_admin` RBAC to `/api/v1/admin/*` and signature checks to Telegram/WhatsApp webhooks | Admin endpoints and bot webhooks are currently unauthenticated | P0-01 | Medium | Protected admin & webhook routes | `/api/v1/admin/*` returns 401/403 for non-admin; webhook tests verify signatures |
| P0-04 | Security | Add `resolve_request_user_id` to `PUT /notifications/preferences` & `POST /alerts/preferences` | Preference mutation endpoints lack user ownership check | P0-02 | Low | Authenticated preference updates | Requests without valid Bearer token return 401 |
| P0-05 | Deployment | Add `gunicorn`, `duckdb` to `pyproject.toml`, install `[models]` in `Dockerfile`, add `.dockerignore` | `api.py` crashes on boot without `duckdb`; `prod` compose fails without `gunicorn` | None | Low | Containers build and start cleanly | `docker compose -f docker-compose.yml -f docker-compose.prod.yml build` & `/health/database` pass |
| P0-06 | Database | Create Alembic migration for the 6 missing Phase 8 tables and stamp `data/farmprice.db` | Alembic only has 23/29 tables; schema drift between `create_all()` and migrations | None | Low | Full 29-table Alembic parity | `alembic check` / `alembic upgrade head` creates all 29 tables cleanly |
| P0-07 | Frontend/API | Fix `POST /consent` path (`/api/v1/consent` or add `/consent` to `next.config.mjs` rewrites) | `saveConsent()` 404s through Next.js proxy | None | Low | Consent submission works via Next.js proxy | `ProfileSettings` consent save returns 200 through Next.js server |
| P0-08 | ML | Persist winning ensemble/tuned/global artifacts + calibration residuals in `experiments.py` | `registry.json` claims ensemble weights, but only single `make_lgbm()` is saved/served | None | High | True ensemble inference matching `registry.json` | Saved `.joblib` bundles match `registry.json` `best_model` & pass holdout parity test |

## P1 — Core Application Functionality & Nationwide Coverage

| Task ID | Module | Description | Reason | Dependencies | Complexity | Expected Outcome | Acceptance Criteria |
|---|---|---|---|---|---|---|---|
| P1-01 | Frontend | Implement `/login` page, store JWT from `/register` & `/login`, send `Authorization: Bearer` in `api.ts` | Frontend currently discards `access_token` and hardcodes `farmer_gujarat_1` | P0-02 | Medium | Real authenticated farmer sessions | Login/register persists JWT; protected API calls succeed with Bearer header |
| P1-02 | Frontend | Add cascading State -> District -> Market selectors wired to `/api/v1/geography/*` | Frontend is locked to Gujarat; `MarketItem.state` is unused | None | Medium | Nationwide geography filtering | Users can browse all 36 states/UTs and 651 districts |
| P1-03 | Frontend | Build Commodity Catalogue (`/crops`), Details (`/crops/[id]`), and Market Directory (`/markets`) | Dedicated catalogue/directory pages are missing | P1-02 | Medium | Full commodity & mandi discovery | Pages render live `/api/v1/commodities` and `/api/v1/markets` data |
| P1-04 | Frontend | Build Coverage Dashboard (`/coverage`) wired to `/api/v1/coverage/*` and `/api/v1/ml/eligibility` | Backend coverage endpoints have no UI | None | Medium | Transparent national & forecast-eligibility visibility | `/coverage` displays state, crop, market, and eligibility metrics |
| P1-05 | Data | Populate `forecast_eligibility` DB table and geocode/verify priority non-Gujarat APMCs | `forecast_eligibility` has 0 rows; 4,131/4,139 markets are unverified without lat/lon | P0-06 | High | Nationwide distance comparison & eligibility table | `forecast_eligibility` populated; top national markets have verified coordinates |

## P2 — Analytics, Farmer Experience & Admin Functionality

| Task ID | Module | Description | Reason | Dependencies | Complexity | Expected Outcome | Acceptance Criteria |
|---|---|---|---|---|---|---|---|
| P2-01 | Frontend | Build authenticated Admin Dashboard (`/admin`) for `/api/v1/admin/*` | Admin overview, sources, reconciliation, and export have no UI | P0-03, P1-01 | Medium | Admin observability UI | Admin users can view pipeline status, sources, and reconciliation reports |
| P2-02 | Frontend/BE | Persist `storageCapacity`, `defaultVehicle`, and alert `readIds` in DB (`farmer_storage_info` / `notification_history`) | Currently stored only in `localStorage` or ephemeral React state | P1-01 | Low | Cross-device state persistence | Profile & alert read state survive browser/device changes |
| P2-03 | Frontend | Add Next.js `loading.tsx`, `error.tsx`, `not-found.tsx` and CSV export button in `PriceExplorer` | Missing App Router error/loading boundaries and export trigger | None | Low | Resilient navigation & data export | Error/loading boundaries render; CSV export downloads `/api/v1/prices/export` |
| P2-04 | Backend/QA | Add integration tests for `routers/nationwide.py` & `NationwidePriceEngine`, and fix 53 `ruff` errors | Nationwide endpoints have 0 test coverage; lint fails with 53 errors | None | Medium | Clean lint & tested nationwide APIs | `ruff check` = 0 errors; nationwide API tests pass in `pytest` |

## P3 — Advanced Forecasting & Intelligence

| Task ID | Module | Description | Reason | Dependencies | Complexity | Expected Outcome | Acceptance Criteria |
|---|---|---|---|---|---|---|---|
| P3-01 | ML | Scale training pipeline to eligible nationwide `(commodity, market)` pairs (291 eligible commodities) | Only 24 Gujarat pilot pairs are trained | P0-08, P1-05 | High | Nationwide forecast coverage for eligible pairs | Models trained & gated for eligible national pairs in `registry.json` |
| P3-02 | ML | Add automated post-deployment actuals-vs-forecast accuracy & drift monitoring | No live drift tracking exists after deployment | P3-01 | Medium | Automated model degradation alerts | Scheduled evaluation logs live MAE/sMAPE and flags drift in `/health/model` |
| P3-03 | Backend/FE | Wire `/assistant` (`MarketAssistant`) to a backend RAG/tool-calling endpoint (or document deterministic mode) | Currently client-side keyword matching only | None | Medium | Reliable conversational market assistant | Assistant answers multi-turn queries using verified backend data |

## P4 — Production Deployment, Performance & Scalability

| Task ID | Module | Description | Reason | Dependencies | Complexity | Expected Outcome | Acceptance Criteria |
|---|---|---|---|---|---|---|---|
| P4-01 | Deployment | Add automated scheduler/cron for `daily.py` ingestion & forecast pipeline | `daily.py` is currently manual CLI-only | P0-05 | Low | Automated daily data & forecast refresh | Scheduled worker runs daily and logs to `pipeline_runs` |
| P4-02 | Security/Scale | Replace in-memory `RateLimitMiddleware` with Redis-backed limiter & trusted `X-Forwarded-For` | Current limiter leaks memory and is per-worker | P0-05 | Medium | Shared, bounded rate limiting | Rate limits enforced consistently across all Gunicorn workers |
| P4-03 | Deployment | Fix `backup.py` (`sqlite3.Connection.backup()`, `PGPASSFILE`/env auth) and add Docker build + vuln scan to CI | Live file copy risks SQLite corruption; `pg_dump` exposes password on CLI | P0-05 | Low | Safe automated backups & hardened CI | Backup tests pass; CI builds Docker image and scans dependencies |
