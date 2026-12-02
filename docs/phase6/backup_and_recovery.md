# Backup and Recovery Procedures

## 1. Database Backup & Verified Restore Test
- **Utility**: `src/farmprice/serve/backup.py` (`backup_database()`).
- **Verified Roundtrip (2026-12-02)**:
  - Seeded SQLite DB (`19,473` historical prices, `3` crops, `8` markets) -> compressed backup `farmprice_sqlite_20261201T215723Z.db.gz` (`1,303,594` bytes).
  - Decompressed to `restored.db` -> `/health/database` returned `{"status": "ok", "dialect": "sqlite", "counts": {"crops": 3, "markets": 8, "historical_prices": 19473, "forecasts": 0}}`.
- **PostgreSQL Command**:
  ```bash
  python -m farmprice.serve.backup --output-dir backups
  # Restore:
  gunzip -c backups/farmprice_pg_<timestamp>.sql.gz | psql "$DATABASE_URL"
  ```
  *(PostgreSQL `pg_dump` path is implemented; live PostgreSQL restore should be tested in staging before production.)*

## 2. Raw Data, Model Artifacts & Config Recovery
- **Raw Data**: `data/raw/prices/` and `data/raw/weather/` are never modified in-place; `master_dataset.parquet` can be regenerated deterministically via `python -m farmprice.clean.master --skip-weather-fetch`.
- **Model Artifacts**: Rebuilt deterministically via `python -m farmprice.pipelines.train` (stored with SHA-256 `data_version` in `models/registry.json`).
- **Model & Deployment Rollback**:
  - Model rollback: restore previous `models/registry.json` + `models/h*/` directory or set `FARMPRICE_STRICT_PRETRAINED=true` to block dynamic fallback.
  - Application rollback: redeploy previous Git tag / Docker image digest and run `alembic` / SQLAlchemy `create_all` schema verification.
