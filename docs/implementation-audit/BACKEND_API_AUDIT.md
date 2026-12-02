# Report 4 — Backend & API Status Audit

**Entry Point:** `src/farmprice/serve/api.py` (`create_app()`, registering 10 routers).  
**Business Logic:** Backed by `DatabaseStore`, `MarketDataService`, `MLModelService`, `NotificationService`, `NationwidePriceEngine` (DuckDB), and `farmprice.intelligence`/`advice` modules.

---

## 1. Discovered Endpoints Inventory

| Router File | Endpoint | Auth / Dependencies | DB / Engine | Status & Notes |
|---|---|---|---|---|
| `health.py` | `GET /health` | None | `store.latest_price_date()` | `IMPLEMENTED AND VERIFIED` |
| `health.py` | `GET /health/database` | None | `store` (`SELECT 1` + counts) | `IMPLEMENTED AND VERIFIED` |
| `health.py` | `GET /health/model` | None | `MLModelService` (disk `.joblib` + `registry.json`) | `IMPLEMENTED AND VERIFIED` |
| `health.py` | `GET /health/pipeline` | None | `store` + `master_df` | `IMPLEMENTED AND VERIFIED` |
| `crops.py` | `GET /api/v1/crops`, `/{crop_id}` | None | `store`, `master_df`, `market_service` | `IMPLEMENTED AND VERIFIED` |
| `markets.py` | `GET /api/v1/markets`, `/{market_id}` | None | `store`, `market_service` | `IMPLEMENTED AND VERIFIED` |
| `prices.py` | `GET /api/v1/prices`, `/latest`, `/history` | None | `master_df` or `NationwidePriceEngine` | `IMPLEMENTED AND VERIFIED` |
| `prices.py` | `GET /api/v1/prices/search`, `/export` | None | `NationwidePriceEngine` (DuckDB, 50k CSV cap) | `IMPLEMENTED BUT NOT TESTED` |
| `forecast.py` | `GET /api/v1/forecast`, `/history` | None | `store`, `master_df`, `MLModelService` | `IMPLEMENTED AND VERIFIED` |
| `intelligence.py` | `GET /api/v1/intelligence/mandi-comparison`, `/market-trends`, `/anomalies`, `/risk-analysis`, `/explanation` | None | `master_df`, `store`, `MLModelService` | `IMPLEMENTED AND VERIFIED` (Gujarat 8-market pilot scope) |
| `advice.py` | `GET /advice` | None | `store._advice_cache` (in-memory dict) | `PARTIALLY IMPLEMENTED` (in-memory cache only) |
| `advice.py` | `POST /consent` | None | `store.save_consent()` | `PARTIALLY IMPLEMENTED` (lacks `/api/v1` prefix for Next.js proxy) |
| `advice.py` | `POST /api/v1/advice/recommendation` | `verify_api_key` (no-op if unset) | `master_df`, `store`, `ml_service` | `IMPLEMENTED AND VERIFIED` |
| `advice.py` | `GET /api/v1/advice/history` | `verify_api_key` + `resolve_request_user_id` + consent | `store` | `PARTIALLY IMPLEMENTED` (`resolve_request_user_id` allows header/query bypass) |
| `farmer.py` | `POST /api/v1/farmer/register` | `verify_api_key` | `store.create_or_update_user()` | `FAILED / BROKEN` (allows unauthenticated password/profile overwrite of existing `user_id`) |
| `farmer.py` | `POST /api/v1/farmer/login` | None | `store` (PBKDF2 + JWT) | `IMPLEMENTED AND VERIFIED` |
| `farmer.py` | `GET /api/v1/farmer/profile`, `PUT /api/v1/farmer/profile` | `verify_api_key` + `resolve_request_user_id` + consent | `store` | `PARTIALLY IMPLEMENTED` (IDOR fallback when Bearer token omitted) |
| `notifications.py` | `POST /api/v1/notifications/subscribe`, `POST /api/v1/alerts/subscribe` | `verify_api_key` | `store`, `notification_service` | `IMPLEMENTED AND VERIFIED` |
| `notifications.py` | `GET /api/v1/notifications/history`, `/preferences` | `verify_api_key` + `resolve_request_user_id` + consent | `store` | `PARTIALLY IMPLEMENTED` (IDOR fallback) |
| `notifications.py` | `PUT /api/v1/notifications/preferences`, `POST /api/v1/alerts/preferences` | `verify_api_key` (no `resolve_request_user_id`) | `store`, `notification_service` | `FAILED / BROKEN` (unauthenticated preference mutation) |
| `notifications.py` | `POST /api/v1/bot/telegram/webhook` | None | `store` (`handle_bot_message`) | `PARTIALLY IMPLEMENTED` (no `X-Telegram-Bot-Api-Secret-Token` check) |
| `notifications.py` | `GET /api/v1/bot/whatsapp/webhook`, `POST /api/v1/bot/whatsapp/webhook` | GET checks verify token; POST has no auth | `store` (`handle_bot_message`) | `PARTIALLY IMPLEMENTED` (POST lacks `X-Hub-Signature-256` check) |
| `nationwide.py` | `GET /api/v1/commodities`, `/categories`, `/{commodity_id}` | None | `store` (`commodity_masters`) | `IMPLEMENTED BUT NOT TESTED` |
| `nationwide.py` | `GET /api/v1/geography/states`, `/districts` | None | `store` (`geo_states`, `geo_districts`) | `IMPLEMENTED BUT NOT TESTED` |
| `nationwide.py` | `GET /api/v1/coverage/india`, `/commodities`, `/states`, `/markets` | None | `store`, `NationwidePriceEngine` | `IMPLEMENTED BUT NOT TESTED` |
| `nationwide.py` | `GET /api/v1/analytics/trends`, `/seasonal`, `/volatility`, `/market-comparison` | None | `NationwidePriceEngine` (DuckDB) | `IMPLEMENTED BUT NOT TESTED` |
| `nationwide.py` | `GET /api/v1/ml/eligibility` | None | `NationwidePriceEngine` / `forecast_eligibility` | `IMPLEMENTED BUT NOT TESTED` |
| `nationwide.py` | `GET /api/v1/admin/overview`, `/sources`, `/reconciliation`, `/export` | **None (NO AUTH / NO RBAC)** | `store`, `NationwidePriceEngine`, local CSVs | `FAILED / BROKEN` (unauthenticated admin access) |

---

## 2. Key Backend Gaps
- **No-op `bot.py` senders (`src/farmprice/serve/bot.py:163-174`):** `make_channel_sender()` returns `True` when `TELEGRAM_BOT_TOKEN` or `WHATSAPP_TOKEN` are unset, reporting delivery success without sending.
- **Pilot vs Nationwide Split:** `intelligence.py` and `advice.py` rely on `app.state.master_df` (`master_dataset.parquet`), which only has 8 Gujarat markets and 3 crops.
- **No tests for `nationwide.py`:** None of the 72 `pytest` tests exercise `routers/nationwide.py` or `NationwidePriceEngine`.
