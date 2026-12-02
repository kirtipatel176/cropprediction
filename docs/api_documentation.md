# API Documentation

Interactive Swagger UI: `http://127.0.0.1:8000/docs`

## Health & Readiness
- `GET /health` — Service status and `latest_price_date`.
- `GET /health/database` — Dialect (`sqlite` / `postgresql`) and table row counts.
- `GET /health/model` — Loaded registry count (`72`), `data_version`, and validation/holdout windows.
- `GET /health/pipeline` — Master dataset row count and freshness.

## Market Data & Forecasting
- `GET /api/v1/crops` & `GET /api/v1/crops/{crop_id}` — Supported crops (`Onion`, `Potato`, `Tomato`) with Gujarati/Hindi names.
- `GET /api/v1/markets` & `GET /api/v1/markets/{market_id}` — Verified APMC markets and coordinates.
- `GET /api/v1/prices?crop=Onion&market=Surat` — Latest observed prices.
- `GET /api/v1/prices/history?crop=Onion&market=Surat&limit=30` — Historical price series & summary stats.
- `GET /api/v1/forecast?crop=Onion&market=Surat&horizon_days=7&include_all_horizons=true` — Point forecast, lower/upper conformal bounds, empirical coverage, reliability, and disclaimers.

## Market Intelligence & Decision Support
- `GET /api/v1/intelligence/mandi-comparison?crop=Onion&origin_market=Surat&quantity_quintals=20&vehicle_type=tempo` — Net selling value comparison across mandis.
- `GET /api/v1/intelligence/explanation?crop=Onion&market=Surat&horizon_days=7` — TreeSHAP positive/negative drivers in EN & GU.
- `GET /api/v1/intelligence/market-trends` & `GET /api/v1/intelligence/anomalies` — Volatility and anomaly detection.
- `POST /api/v1/advice/recommendation` — Farmer-specific recommendation (`SELL_NOW`, `CONSIDER_WAITING`, `CONSIDER_ANOTHER_MANDI`, `NO_CLEAR_GAIN`, `LOW_CONFIDENCE`).
- `GET /api/v1/advice/history?user_id=...` — Consent-gated recommendation history (requires consent; strips coordinates).

## Consent, Farmer Profile & Notifications
- `POST /consent` — Records explicit user consent (`400` if `consented=false`).
- `POST /api/v1/farmer/register` — Registers farmer profile and returns JWT token.
- `POST /api/v1/notifications/subscribe`, `GET /api/v1/notifications/preferences`, `GET /api/v1/notifications/history` — Alert opt-in/opt-out management.
