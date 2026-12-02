# FarmPrice Advisor – Phase 5 Production Architecture & Operations Guide

## 1. System Architecture

```text
Next.js App Router (frontend/) ──► /api/v1/* proxy ──► FastAPI (src/farmprice/serve/)
                                                           ├── Middleware (Rate Limit, Logging, Security Headers, CORS)
                                                           ├── Auth (PBKDF2-HMAC-SHA256 + HS256 Bearer Tokens + API Key)
                                                           ├── Services (MLModelService, MarketDataService, NotificationService)
                                                           ├── ML Artifacts (models/h{7,14,30}/*.joblib + registry.json)
                                                           ├── Messaging Bots (Telegram Bot API + WhatsApp Cloud API)
                                                           └── PostgreSQL 16 (SQLAlchemy 2.0 + Alembic)
```

## 2. Backend Module Layout (`src/farmprice/serve/`)
- `api.py`: FastAPI application factory (`create_app`), middleware registration, and router mounting.
- `authentication.py`: PBKDF2-HMAC-SHA256 password hashing, HMAC-SHA256 bearer tokens, and `X-API-Key` validation.
- `dependencies.py`: Dependency injection (`get_store`, `get_master_df`, `get_ml_service`, `resolve_request_user_id`).
- `database.py`: Normalized SQLAlchemy 2.0 ORM schema (`17+` entities) and `DatabaseStore` transactional persistence.
- `backup.py`: Gzipped PostgreSQL (`pg_dump`) and SQLite database backup CLI.
- `middleware/`: `RateLimitMiddleware`, `StructuredLoggingMiddleware`, `SecurityHeadersMiddleware`.
- `schemas/`: Pydantic v2 request validation contracts.
- `services/`: `MLModelService` (pre-trained artifact cache + DB forecast cache), `MarketDataService`, `NotificationService`.
- `routers/`: `health`, `crops`, `markets`, `prices`, `forecast`, `intelligence`, `advice`, `farmer`, `notifications`.

## 3. Normalized PostgreSQL Schema (`alembic/versions/`)
1. `users`
2. `farmer_profiles` (FK -> `users.user_id`)
3. `crops` (localized `en`, `gu`, `hi` names + perishability/storage defaults)
4. `crop_varieties` (FK -> `crops.id`, unique `(crop_id, name)`)
5. `markets` (localized APMC names, district, state)
6. `market_coordinates` (FK -> `markets.market_id`, verification status)
7. `historical_prices` (FK -> `markets`, `crops`, `crop_varieties`; unique `(price_date, market_id, crop_id, variety_name, grade)`)
8. `weather_observations` (FK -> `markets.market_id`; unique `(obs_date, market_id)`)
9. `model_versions` (artifact path, `data_version`, validation/holdout metrics, `is_production`)
10. `forecasts` (FK -> `crops.id`, `model_versions.id`; unique `(crop, market_id, horizon_days, data_date, model_version)`)
11. `farmer_preferences` & `farmer_storage_info`
12. `recommendations` (FK -> `risk_analyses.id`, `forecasts.id`; `user_id_hash`, `model_version`, `dataset_version`) & `recommendation_explanations`
13. `mandi_comparisons` & `transportation_estimates`
14. `price_anomalies` (unique `(market, crop, detection_date, anomaly_type)`)
15. `alert_subscriptions` (channel, thresholds, `cooldown_hours`, `consent_given`, `enabled`)
16. `notification_history` (dedup key, channel, delivery status)
17. `user_consents` & `consent_records` (immutable consent audit log)
18. `pipeline_runs` (execution logs for `daily` and `monthly_training`)

## 4. API Endpoints Summary

| Category | Method & Path | Purpose |
| --- | --- | --- |
| Health | `GET /health`, `/health/database`, `/health/model`, `/health/pipeline` | System, DB, model artifact, and data freshness probes |
| Crops | `GET /api/v1/crops`, `GET /api/v1/crops/{crop_id}` | Localized crop catalog and varieties |
| Markets | `GET /api/v1/markets`, `GET /api/v1/markets/{market_id}` | Verified APMC mandis and coordinates |
| Prices | `GET /api/v1/prices`, `GET /api/v1/prices/history` | Latest prices and date-filtered historical series |
| Forecasts | `GET /api/v1/forecast`, `GET /api/v1/forecast/history` | Cached 7/14/30d LightGBM + conformal intervals |
| Intelligence | `GET /api/v1/intelligence/{mandi-comparison,market-trends,anomalies,risk-analysis,explanation}` | Net mandi comparison, seasonality, anomalies, TreeSHAP XAI |
| Advice | `POST /api/v1/advice/recommendation`, `GET /api/v1/advice/history` | Personalized decision support and history |
| Farmer | `POST /api/v1/farmer/{register,login}`, `GET/PUT /api/v1/farmer/profile` | Onboarding, auth token, profile updates |
| Notifications | `POST /api/v1/notifications/subscribe`, `GET /api/v1/notifications/history`, `GET/PUT /api/v1/notifications/preferences` | Alert thresholds, cooldown dedup, history |
| Bots | `POST /api/v1/bot/telegram/webhook`, `GET/POST /api/v1/bot/whatsapp/webhook` | Telegram & WhatsApp Cloud API webhooks |

## 5. Deployment Instructions

### Local Development
1. Copy `.env.example` to `.env` and configure `DATABASE_URL` and `FARMPRICE_SECRET_KEY`.
2. Install backend & run migrations:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e ".[dev,db]"
   alembic upgrade head
   python -m farmprice.pipelines.daily --stage forecast --skip-ingest
   uvicorn farmprice.serve.api:app --host 0.0.0.0 --port 8000 --reload
   ```
3. Run Next.js frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:3000`.

### Docker Compose Deployment
- **Development / Standard**:
  ```bash
  cp .env.example .env
  docker compose up --build
  ```
- **Production** (multi-worker Gunicorn + `FARMPRICE_STRICT_PRETRAINED=true`, behind HTTPS reverse proxy):
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
  ```

### Database Backup
```bash
python -m farmprice.serve.backup --output-dir backups
```

## 6. Security Assessment & Controls
- **No Hardcoded Credentials**: All secrets (`DATABASE_URL`, `FARMPRICE_SECRET_KEY`, `FARMPRICE_API_KEY`, Telegram/WhatsApp tokens) are read from environment variables.
- **Password & Token Security**: Passwords hashed via PBKDF2-HMAC-SHA256 (`120,000` iterations + per-user random salt); bearer tokens signed with HS256 and verified via `hmac.compare_digest`.
- **Consent & Data Minimization**: Registration, alert subscription, and personalized history strictly enforce explicit consent; logs and history tables store pseudonymized `user_id_hash` and strip farmer coordinates.
- **Rate Limiting & Headers**: Per-IP sliding-window rate limiter (`FARMPRICE_RATE_LIMIT_PER_MIN`) and `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Cache-Control: no-store` headers on sensitive routes.
- **SQL Injection Protection**: All database reads/writes use SQLAlchemy ORM parameterized queries.

## 7. Known Limitations
- Historical archive (`data/processed/master_dataset.parquet`) spans `2023-01-01` to `2026-12-01` with an upstream archive gap between `2026-04-21` and `2026-11-30`; daily `arrivals` volume is unavailable in the Hugging Face archive.
- Transport costs use Haversine straight-line distance multiplied by a `1.25` road detour factor rather than live turn-by-turn routing.
- In-memory sliding-window rate limiting is per-worker; multi-instance horizontal scaling should place rate limiting at the API gateway/reverse proxy (or Redis).
- Live Telegram/WhatsApp delivery requires setting valid `TELEGRAM_BOT_TOKEN` or `WHATSAPP_TOKEN` + `WHATSAPP_PHONE_NUMBER_ID` credentials; without them, the dispatcher runs in safe dry-run mode.
