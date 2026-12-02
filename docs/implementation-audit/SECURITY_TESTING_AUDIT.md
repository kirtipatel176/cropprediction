# Report 8 — Security, Testing & Deployment Status Audit

---

## 1. Security Audit Findings

| Severity | Finding | Evidence | Impact |
|---|---|---|---|
| **CRITICAL** | **Ephemeral JWT Secret Fallback** | `src/farmprice/serve/authentication.py:18-24` | Unset `FARMPRICE_SECRET_KEY` generates a random secret per worker, breaking JWTs across `gunicorn --workers 2` |
| **CRITICAL** | **Account Takeover on `/register`** | `src/farmprice/serve/routers/farmer.py:32-62`, `database.py:824-851` | `create_or_update_user()` overwrites `password_hash` and profile if `user_id` exists, with no auth check |
| **CRITICAL** | **Unauthenticated Admin Endpoints** | `src/farmprice/serve/routers/nationwide.py:249-313` | `/api/v1/admin/overview`, `/sources`, `/reconciliation`, `/export` have zero auth or `role == "admin"` checks |
| **HIGH** | **IDOR Auth Bypass in `resolve_request_user_id`** | `src/farmprice/serve/dependencies.py:48-75` | Falls back to `?user_id=` or `X-User-Id` when `Authorization: Bearer` is omitted |
| **HIGH** | **Unauthenticated Preference Mutation** | `src/farmprice/serve/routers/notifications.py:162,181` | `PUT /notifications/preferences` and `POST /alerts/preferences` omit `resolve_request_user_id` |
| **HIGH** | **Unverified Bot Webhooks** | `src/farmprice/serve/routers/notifications.py:191,215` | Telegram POST skips `X-Telegram-Bot-Api-Secret-Token`; WhatsApp POST skips `X-Hub-Signature-256` |
| **MEDIUM** | **No-op API Key When Unset** | `src/farmprice/serve/authentication.py:110-116`, `.env.example:9` | `verify_api_key` allows all requests if `FARMPRICE_API_KEY` is empty |
| **MEDIUM** | **In-Memory Rate Limiter Memory Leak** | `src/farmprice/serve/middleware/rate_limit.py:15-47` | Per-worker `defaultdict(deque)` grows unboundedly, ignores `X-Forwarded-For`, not shared across workers |

---

## 2. Testing & QA Verification Results

| Check | Command / Scope | Observed Result |
|---|---|---|
| **Backend `pytest`** | `.venv/bin/pytest -q --tb=short` | **72 passed**, 23 warnings in 41.42s |
| **Frontend `vitest`** | `cd frontend && npm test -- --run` | **6 passed** (1 test file: `src/test/app.test.tsx`) |
| **Frontend TypeScript** | `cd frontend && npx tsc --noEmit` | **0 errors** |
| **Backend `ruff` Lint** | `.venv/bin/ruff check src tests` | **53 errors** (e.g., E501 line length) |
| **Nationwide API / DuckDB Tests** | `tests/` inspection | **0 tests** covering `routers/nationwide.py` or `NationwidePriceEngine` |
| **E2E Browser Tests** | Repository inspection | **0 E2E tests** (Playwright/Cypress not configured) |

---

## 3. Deployment & Production Readiness Gaps

- **Broken Docker Dependencies (`FAILED / BROKEN`):**
  - `docker-compose.prod.yml:4-16` runs `gunicorn`, which is **missing** from `pyproject.toml`.
  - `src/farmprice/serve/api.py:41` imports `NationwidePriceEngine` (`import duckdb`), which is **missing** from `pyproject.toml`.
  - `Dockerfile:20` installs `.[db]`, omitting `[models]` (`lightgbm`, `statsmodels`, `prophet`, `optuna`, `mlflow`).
  - No `.dockerignore` file exists in the repository root.
- **Backup Risks (`src/farmprice/serve/backup.py`):**
  - SQLite backup uses `shutil.copyfileobj()` on the live DB file instead of `sqlite3.Connection.backup()`.
  - `pg_dump` receives `DATABASE_URL` (including password) via CLI arguments.
- **CI/CD (`.github/workflows/ci.yml`):** Runs `ruff`, `alembic upgrade head`, `pytest`, and frontend typecheck/test/build; lacks Docker build verification, dependency vulnerability scanning, and deployment automation.
