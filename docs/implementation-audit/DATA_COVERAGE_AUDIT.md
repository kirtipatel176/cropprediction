# Report 6 — Agricultural Data Coverage & Ingestion Audit

---

## 1. Coverage Breakdown (Reported Separately)

| Coverage Dimension | Observed Count / Scope | Evidence | Notes |
|---|---|---|---|
| **1. Official Geographical Master** | **36** States/UTs (28 States + 8 UTs), **651** Districts | `data/reference/lgd_states.csv` (36), `lgd_districts.csv` (651), `src/farmprice/clean/geography.py` | Complete LGD state/UT master including Ladakh, Lakshadweep, DNH&DD |
| **2. Market Directory Coverage** | **4,139** Markets total; **8** verified with coordinates (`0.19%`), **4,131** unverified (`99.81%`) | `data/reference/market_master.csv`, `market_aliases.csv` | Only 8 Gujarat pilot APMCs have `verification_status="verified"` and lat/lon |
| **3. Historical Price Coverage (Nationwide Archive)** | **75,984,017** records across **34** state directories (`4,962` Parquet files), **389** commodities (`2001-01-10` to `2026-04-21`) | `data/processed/nationwide_mandi/`, `data/reports/state_coverage.csv` (34 rows), `crop_coverage.csv` (389 rows) | 7 LGD canonical names have 0 rows under exact LGD match in `state_coverage.csv` (some legacy spellings exist) |
| **4. Pilot Master Dataset Coverage** | **93,001** records, **1** state (`Gujarat`), **8** markets, **3** crops (`Onion`, `Potato`, `Tomato`), `2002-04-01` to `2026-12-01` | `data/processed/master_dataset.parquet` (`(93001, 18)`) | Powers `daily.py`, `MLModelService`, `/intelligence/*`, `/advice/*` |
| **5. Forecast-Ready Coverage** | **291** commodities flagged `forecast_eligible=True` in reference CSV; **3** crops × **8** markets (**24** pairs) actually trained | `data/reference/commodity_master.csv` (`291 True / 98 False`), `models/h{7,14,30}/` | `forecast_eligibility` DB table has `0` rows (computed dynamically by `NationwidePriceEngine`) |

---

## 2. Ingestion & Standardization Capabilities

- **Sources Supported:** Kaggle (`khandelwalmanas/daily-commodity-prices-india` via `kaggle_mandi.py`), `data.gov.in` (`DataGovInClient`), `agmarknet` (`fetch_prices`), Open-Meteo weather (`weather.py`), and snapshot CSVs (`prices_snapshot_20261201.csv.gz`).
- **Standardization & Validation:** `schema_mapping.py` maps 23 canonical columns + `raw_*` preservation; `prices_clean.py` normalizes units (`Rs./Kg`, `Rs./Tonne`, `Rs./Quintal`); `checks.py` and `kaggle_validation.py` flag invalid dates, negative/zero prices, `min > modal > max`, and past-only MAD outliers non-destructively.
- **Multi-Source Reconciliation:** `source_reconciliation.py` resolves duplicates and conflicts using `DEFAULT_SOURCE_PRECEDENCE` (`data_gov_snapshot`/`official_agmarknet`: 1, `existing_hf_gujarat`: 2, `kaggle_mandi`: 3) and outputs `conflicts.csv`, `exact_duplicates.csv`, `source_overlap.csv`, `unresolved_identity.csv` in `data/reports/phase8/`.
- **Gaps:**
  - `daily.py` is CLI-only (no automated cron/scheduler in repo).
  - `phase8_integrate.py` (`run_phase8_integration`) and `master.py` (`build_master_dataset`) explicitly filter `master_dataset.parquet` to Gujarat + 3 pilot crops + 8 markets.
  - `anomaly_detection.py:356` hardcodes `"from peer Gujarat mandis"`.
