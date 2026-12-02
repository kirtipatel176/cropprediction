# FarmPrice Advisor – Phase 4 API & Database Documentation

## 1. REST API Endpoints (`src/farmprice/serve/api.py`)

### Authentication & Privacy Controls
- **Optional API Key**: When `FARMPRICE_API_KEY` is configured, mutating and user-scoped endpoints require header `X-API-Key`.
- **Consent Gate**: Storing farmer preferences, alert subscriptions, or retrieving `/api/v1/advice/history` requires explicit consent (`POST /consent` or `consent_given: true`).
- **Cross-User Isolation**: If `X-User-Id` header is provided on `GET /api/v1/advice/history`, it must match `user_id` or `403 Forbidden` is returned.
- **Data Minimization**: Private coordinates (`farmer_lat`, `farmer_lon`) and raw `user_id` fields are stripped from recommendation history responses, and persisted records store pseudonymized `user_id_hash`.

### Endpoints

#### `GET /api/v1/intelligence/mandi-comparison`
Compares nearby verified mandis ranked by estimated net selling value (`Modal Price - Transport - Loading - Unloading - Commission - Other`).
- **Query Params**: `crop` (required), `origin_market` or (`farmer_lat`, `farmer_lon`), `variety`, `quantity_quintals` (default `20.0`), `vehicle_type` (`pickup_mini_truck` | `tractor_trolley` | `heavy_truck`), `max_distance_km`, `as_of_date`.
- **Example**:
  `GET /api/v1/intelligence/mandi-comparison?crop=Onion&origin_market=Surat&quantity_quintals=25`

#### `GET /api/v1/intelligence/market-trends`
Returns crop-wise price trends (7d/30d/90d changes), cross-market spreads, monthly seasonal profiles, historical volatility, arrival availability, observational weather summaries, and recent anomalies.
- **Query Params**: `crop`, `market`, `as_of_date`, `anomaly_lookback_days` (default `30`).

#### `GET /api/v1/intelligence/anomalies`
Detects sudden spikes/drops, abnormal volatility, market-specific divergence, seasonal shifts, and structural data-quality issues, distinguishing `data_quality_suspect` from `genuine_market_event`.
- **Query Params**: `crop`, `market`, `lookback_days` (default `60`), `as_of_date`.

#### `GET /api/v1/intelligence/risk-analysis`
Returns LightGBM point forecast, split-conformal prediction bounds, interval width, empirical validation coverage, historical error (`mae`, `rmse`, `smape`), staleness flag, and reliability classification.
- **Query Params**: `crop` (required), `market` (required), `horizon_days` (default `7`), `as_of_date`.

#### `GET /api/v1/intelligence/explanation`
Returns LightGBM TreeSHAP feature contributions grouped into plain-English and farmer-friendly Gujarati explanations without ML jargon, along with an explicit non-causality disclaimer.
- **Query Params**: `crop` (required), `market` (required), `horizon_days` (default `7`), `as_of_date`.

#### `POST /api/v1/advice/recommendation`
Computes a personalized selling recommendation (`SELL_NOW`, `CONSIDER_WAITING`, `CONSIDER_ANOTHER_MANDI`, `NO_CLEAR_FINANCIAL_ADVANTAGE`, `LOW_CONFIDENCE`, `INSUFFICIENT_DATA`) with downside/expected/upside scenarios.
- **Request Body (`RecommendationRequest`)**:
  ```json
  {
    "user_id": "farmer_101",
    "crop": "Onion",
    "current_market": "Surat",
    "horizon_days": 7,
    "harvest_quantity_quintals": 25.0,
    "storage_available": true,
    "storage_capacity_quintals": 40.0,
    "immediate_cash_required": false,
    "consent_given": true
  }
  ```

#### `GET /api/v1/advice/history`
Retrieves sanitized recommendation history for a consented `user_id`.
- **Query Params**: `user_id` (required), `limit` (1–100).

#### `POST /api/v1/alerts/subscribe`
Registers an alert subscription after verifying `consent_given: true`. Supports configurable thresholds (`price_increase_pct`, `price_decrease_pct`, `better_mandi_net_gain_pct`, `high_uncertainty_width_pct`, `stale_days`, `cooldown_hours`).

#### `POST /api/v1/alerts/preferences`
Updates alert thresholds, language (`gu`/`en`), channel (`telegram`/`whatsapp`), or `enabled` status for a consented subscriber.

---

## 2. Database Schema (`src/farmprice/serve/database.py`)

Compatible with PostgreSQL (`DATABASE_URL=postgresql://...`) and SQLite (`sqlite:///...`):

| Table | Purpose | Key Provenance / Constraints |
| --- | --- | --- |
| `user_consents` | Explicit user consent and language preference | PK `user_id` |
| `farmer_preferences` | Crop, market, vehicle, cash urgency, max wait | Unique `user_id`, `location_hash` |
| `farmer_storage_info` | Storage availability, capacity, weekly cost | Unique `user_id` |
| `transportation_estimates` | Cached distance and expense estimates | `origin_market`, `destination_market`, `vehicle_type` |
| `mandi_comparisons` | Ranked nearby mandi net-value snapshots | `crop`, `as_of_date`, `results_json` |
| `price_anomalies` | Persisted anomaly events and classification | Unique `(market, crop, detection_date, anomaly_type)` |
| `risk_analyses` | Forecast + conformal interval + empirical coverage | `model_version`, `dataset_version` |
| `recommendations` | Personalized decision output & scenario values | FK `risk_analysis_id` -> `risk_analyses.id` (avoids duplicate forecasts), `user_id_hash`, `model_version`, `dataset_version` |
| `recommendation_explanations` | Plain English & Gujarati driver explanations | FK `recommendation_id` -> `recommendations.id`, `model_version` |
| `alert_subscriptions` | Thresholds, channel, consent, enabled state | Unique `user_id` |
| `notification_history` | Delivered, failed, or suppressed alerts | `alert_id`, `user_id_hash`, `dedup_key`, `delivery_status` |
