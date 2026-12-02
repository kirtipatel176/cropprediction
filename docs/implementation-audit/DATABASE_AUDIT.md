# Report 5 — Database Status Audit

**ORM:** SQLAlchemy 2.0 (`src/farmprice/serve/database.py`)  
**Migrations:** Alembic (`alembic/env.py`, `alembic/versions/625eb23db1de_initial_phase5_schema.py`)  
**Local Configured DB:** SQLite (`data/farmprice.db`, `5,169,152` bytes)

---

## 1. Actual Tables & Row Counts in `data/farmprice.db`

| Table | ORM Class | Row Count | In Alembic Migration? | Notes |
|---|---|---|---|---|
| `users` | `UserORM` | 1 | Yes | `user_id`, `phone_or_email` unique |
| `farmer_profiles` | `FarmerProfileORM` | 1 | Yes | FK -> `users.user_id` (`CASCADE`) |
| `crops` | `CropORM` | 387 | Yes | `slug`, `name_en` unique |
| `crop_varieties` | `CropVarietyORM` | 0 | Yes | FK -> `crops.id` |
| `markets` | `MarketORM` | 4,139 | Yes | `market_id` unique |
| `market_coordinates` | `MarketCoordinateORM` | 4,139 | Yes | FK -> `markets.market_id` |
| `historical_prices` | `HistoricalPriceORM` | **0** | Yes | Empty in SQLite; prices served from Parquet/DuckDB |
| `weather_observations` | `WeatherObservationORM` | **0** | Yes | Empty in SQLite; weather merged into `master_dataset.parquet` |
| `model_versions` | `ModelVersionORM` | 72 | Yes | Synced from `models/registry.json` |
| `forecasts` | `ForecastORM` | 16 | Yes | Cached risk-aware forecasts |
| `user_consents` | `UserConsentORM` | 1 | Yes | `user_id` PK |
| `consent_records` | `ConsentRecordORM` | 3 | Yes | Consent audit trail |
| `farmer_preferences` | `FarmerPreferenceORM` | 1 | Yes | No FK to `users` |
| `farmer_storage_info` | `FarmerStorageInfoORM` | 0 | Yes | No FK to `users` |
| `transportation_estimates` | `TransportationEstimateORM` | 0 | Yes | — |
| `mandi_comparisons` | `MandiComparisonORM` | 44 | Yes | — |
| `price_anomalies` | `PriceAnomalyORM` | 9 | Yes | Unique `(market, crop, detection_date, anomaly_type)` |
| `risk_analyses` | `RiskAnalysisORM` | 70 | Yes | — |
| `recommendations` | `RecommendationORM` | 70 | Yes | Pseudonymized `user_id_hash` |
| `recommendation_explanations` | `RecommendationExplanationORM` | 70 | Yes | FK -> `recommendations.id` |
| `alert_subscriptions` | `AlertSubscriptionORM` | 0 | Yes | — |
| `notification_history` | `NotificationHistoryORM` | 0 | Yes | Pseudonymized `user_id_hash` + `dedup_key` |
| `pipeline_runs` | `PipelineRunORM` | 0 | Yes | — |
| `geo_states` | `GeoStateORM` | 36 | **NO (Missing)** | Phase 8 table; created via `create_all()` |
| `geo_districts` | `GeoDistrictORM` | 651 | **NO (Missing)** | Phase 8 table; created via `create_all()` |
| `commodity_masters` | `CommodityMasterORM` | 389 | **NO (Missing)** | Phase 8 table; created via `create_all()` |
| `market_master_meta` | `MarketMasterMetaORM` | 4,139 | **NO (Missing)** | Phase 8 table; created via `create_all()` |
| `dataset_source_files` | `DatasetSourceFileORM` | 52 | **NO (Missing)** | Phase 8 table; created via `create_all()` |
| `forecast_eligibility` | `ForecastEligibilityORM` | **0** | **NO (Missing)** | Phase 8 table; created via `create_all()` |

---

## 2. Critical Schema & Migration Findings

1. **Alembic Schema Drift (`FAILED / BROKEN`):**  
   `alembic/versions/625eb23db1de_initial_phase5_schema.py` creates only **23 tables**. The 6 Phase 8 tables (`geo_states`, `geo_districts`, `commodity_masters`, `market_master_meta`, `dataset_source_files`, `forecast_eligibility`) are missing from Alembic. Additionally, `data/farmprice.db` has no `alembic_version` table because it was initialized via `Base.metadata.create_all()` (`database.py:732`).
2. **Missing ORM Relationships:**  
   No `relationship()` attributes are defined on any ORM class; all joins are performed manually in `DatabaseStore`. `farmer_preferences` and `farmer_storage_info` lack foreign keys to `users.user_id`.
3. **Nationwide Readiness:**  
   The schema itself (`geo_states`, `geo_districts`, `market_master_meta`, `commodity_masters`, `forecast_eligibility`) **does** support nationwide expansion, and `markets`/`crops` already hold `4,139` markets and `387` crops. However, `historical_prices` (`0` rows) and `forecast_eligibility` (`0` rows) are unpopulated in the relational DB, relying instead on Parquet + DuckDB.
