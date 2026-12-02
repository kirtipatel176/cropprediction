# Phase 8 — Daily Arrival Data Investigation Report

## 1. Arrival Data Availability Audit

| Source | Arrival Field Support | Gujarat Coverage in Workspace | Status |
|---|---|---|---|
| Hugging Face `Devapriyaraja/mandi-india-daily-prices-2001-2026` (`57,207` raw rows) | **None** (`Arrivals` column absent in upstream schema) | `0 / 19,449` pilot rows | Unavailable in archive |
| `data.gov.in` Snapshot (`2026-12-01`, Resource `9ef84268-...`, `17,340` rows) | **None** (`Arrivals` column absent in snapshot export) | `0 / 24` pilot rows | Unavailable in snapshot |
| `data.gov.in` Historical Resource (`35985678-...`) | Schema supports `Arrival_Date` only in some exports; requires `DATA_GOV_API_KEY` | `0` rows | Blocked (`DATA_GOV_API_KEY` unset; offline sandbox) |
| AGMARKNET 2.0 (`agmarknet.gov.in`) | Reports `Arrivals (in Tonnes)` on web portal; no public REST API; `agmarknet` PyPI package requires Python `>= 3.10` | `0` rows | Blocked (Python `3.9.6` & offline sandbox) |
| **Processed Master Dataset (`master_dataset.parquet`)** | `arrivals` column present (`float64`) | **`0 / 19,473` (`0.0%`)** | **100% Null — Never Fabricated** |

---

## 2. Schema & Feature Engineering Readiness

Although arrival quantities are `0%` available in the current offline dataset, the ingestion, cleaning, and feature pipeline preserves strict schema readiness for when verified arrival data is supplied:

- **Canonical Schema Columns**:
  - `arrivals` (quantity), `unit` / arrival unit normalization, `date` (reporting date), `market`, `commodity`, `variety`, `price_source` (source identifier).
- **Origin-Safe Feature Design (`src/farmprice/features/build.py`)**:
  - `arrival_lag_1` (prior trading day arrival volume)
  - `arrivals_roll7` (past-only 7-day rolling sum)
  - `arrival_momentum_7d` (`(arrivals_roll7 - arrivals_roll30 / 4.28) / ...`, using only observations `<= t`)
- **Strict Non-Fabrication Guardrail**:
  - Arrival features are **kept optional** and are **only emitted** when non-null arrival coverage meets an adequacy threshold (`>= 50%` observed rows). Zero synthetic or interpolated arrival values are ever generated.

---

## 3. Expected Impact & Next Operational Step

Because daily mandi arrivals capture physical supply gluts (harvest surges) and shortages (rain/transport disruptions) before they fully reflect in `modal_price`, acquiring real `Arrivals` data is one of the highest-leverage upstream upgrades—particularly for volatile **Tomato** (`CV = 79.6%`) and **Onion** series. Once `DATA_GOV_API_KEY` or a Python `>= 3.10` AGMARKNET scraper is enabled in production, arrival features should be re-evaluated via the Phase 8 controlled ablation harness (`feature_ablation_report.md`) and retained only if they reduce out-of-sample MAE/MASE.
