# Security Audit Report

**Audit Date:** 2026-12-02  
**Scope:** Backend FastAPI service (`src/farmprice/serve/`), database layer, frontend (`frontend/src/`), environment configuration, and logs.

## 1. Checks Actually Executed
| Check | Method | Result |
| --- | --- | --- |
| Hardcoded secrets scan | `grep` scan across `src/` & `frontend/src/` + `.env.example` review | **Passed** — no hardcoded API keys or passwords found in source code; `.env` is gitignored. |
| Security headers | `TestClient` inspection on `/health` | **Verified** — `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` present via `SecurityHeadersMiddleware`. |
| Input validation | `TestClient` invalid `horizon_days=999` & unknown crop | **Verified** — returns HTTP `422` (Pydantic/FastAPI validation) and `404`. |
| Consent & data isolation | `TestClient` `/api/v1/advice/history` & `/consent` | **Verified** — returns `403` without consent; strips `farmer_lat`, `farmer_lon`, `user_id` from history responses. |
| Password hashing & JWT | `pytest tests/test_phase5_platform.py` | **Verified** — PBKDF2/hash verification + JWT create/decode pass. |
| Linter & static checks | `ruff check .` & `tsc --noEmit` | **Verified** — `0` errors across Python and TypeScript. |

## 2. Configuration & Pending Production Hardening
- **Authentication Enforcement**: `FARMPRICE_REQUIRE_AUTH` defaults to disabled for local dev; **must be set to `true`** with a strong `FARMPRICE_JWT_SECRET` and `FARMPRICE_API_KEY` before public internet deployment.
- **HTTPS / TLS**: Terminate TLS via reverse proxy (Nginx / Caddy / Cloud Load Balancer) in production; local dev uses HTTP `127.0.0.1`.
- **Database Permissions**: Production deployment must use a dedicated least-privilege PostgreSQL role (`DATABASE_URL`) rather than SQLite.
- **Dependency Vulnerability Scan (`pip-audit` / `npm audit`)**: Not executed in offline sandbox; run before public release.
