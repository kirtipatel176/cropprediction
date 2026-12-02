# Production Readiness Checklist

| Category | Check | Status | Notes |
| --- | --- | --- | --- |
| **Reliability** | `/health`, `/health/database`, `/health/model`, `/health/pipeline` | **Verified** | All 4 return HTTP `200` |
| **Reliability** | Duplicate ingestion & merge prevention | **Verified** | `test_ingest.py` & `test_master.py` pass (`0` merge duplicates) |
| **Reliability** | Stale-data detection (`is_stale`, `days_since_update`) | **Verified** | Surfaced in `/api/v1/forecast` and UI warnings |
| **Reliability** | Missing/unavailable forecast handling | **Verified** | Frontend vitest + backend 404/fallback verified |
| **Security** | No hardcoded credentials & `.env` gitignored | **Verified** | Confirmed via source scan |
| **Security** | Input validation, rate limit, security headers, consent gate | **Verified** | `422` / `403` / `nosniff` / `DENY` verified |
| **Security** | `FARMPRICE_REQUIRE_AUTH=true` + HTTPS + `pip-audit` | **Pending prod deploy** | Required before public pilot URL |
| **Backup** | SQLite backup & restore roundtrip | **Verified** | `1.30 MB` `.db.gz` restored & passed `/health/database` |
| **Backup** | PostgreSQL `pg_dump` & Docker Compose live boot | **Pending live env** | `docker` daemon not available in current environment |
| **Frontend** | TypeScript (`tsc --noEmit`), Vitest (`5/5`), `next build` (`11/11`) | **Verified** | Verified on Node `v20.19.0` with clean `.next` |
| **Backend** | `ruff check .` (`0` errors) & `pytest -q` (`62 passed`) | **Verified** | Executed across all 16 test modules |
