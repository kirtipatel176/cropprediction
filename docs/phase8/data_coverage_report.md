# Phase 8 — Historical Data Gap & Coverage Report

## 1. Historical Price Gap Status (`2026-04-21` → `2026-12-01`)

### Gap Scope
- **Continuous Historical Span**: `2023-01-01` → `2026-04-20` (`19,449` pilot rows).
- **Missing Gap Span**: `2026-04-21` → `2026-11-30` (**`224` calendar days**, `0` observations across all `24` `(market, commodity)` series).
- **Latest Isolated Snapshot**: `2026-12-01` (`24` rows: `1` observation per `(market, commodity)` from `prices_snapshot_20261201.csv.gz`).

### Backfill Investigation & Blocker Audit
Attempting to close `2026-04-21` → `2026-11-30` without fabricating observations checked all configured government/open sources:
1. **`data.gov.in` OGD API (`DataGovInClient`)**: `DATA_GOV_API_KEY` is `UNSET` in the environment, and outbound network access is disabled in the current sandbox.
2. **CEDA Ashoka Agri API (`api.ceda.ashoka.edu.in`)**: `CEDA_API_KEY` is `UNSET` (returns HTTP `401` without credentials).
3. **AGMARKNET 2.0 (`agmarknet.gov.in`)**: No public REST API contract; `agmarknet` Python package requires Python `>= 3.10` (workspace `.venv` runs Python `3.9.6`).

> **Integrity Rule Enforced**: Zero missing days between `2026-04-21` and `2026-11-30` were fabricated or interpolated. The `2026-12-01` snapshot is retained strictly as an isolated latest-price snapshot and **never** joined into continuous lag/rolling/target windows (`price_lag_0`..`price_lag_30`, `target_h7`/`14`/`30`).

---

## 2. Per-(Market × Commodity) Daily Coverage Matrix (`2023-01-01` → `2026-12-01`, `1,431` Calendar Days)

| Market | District | Commodity | Observed Days | Holiday Sundays | Missing Non-Sunday Reports | Coverage % | Continuous End Date | Gap Rows (`Apr 21–Nov 30`) | Snapshot (`2026-12-01`) |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| Dahod (Veg. Market) | Dahod | Onion | 982 | 68 | 381 | 68.62% | 2026-04-17 | 0 | 1 |
| Dahod (Veg. Market) | Dahod | Potato | 988 | 70 | 373 | 69.04% | 2026-04-18 | 0 | 1 |
| Dahod (Veg. Market) | Dahod | Tomato | 1,009 | 69 | 353 | 70.51% | 2026-04-19 | 0 | 1 |
| Deesa (Deesa Veg Yard) | Banaskantha | Onion | 709 | 205 | 517 | 49.55% | 2026-04-18 | 0 | 1 |
| Deesa (Deesa Veg Yard) | Banaskantha | Potato | 706 | 205 | 520 | 49.34% | 2026-04-16 | 0 | 1 |
| Deesa (Deesa Veg Yard) | Banaskantha | Tomato | 672 | 205 | 554 | 46.96% | 2026-04-13 | 0 | 1 |
| Kapadvanj | Kheda | Onion | 800 | 141 | 490 | 55.90% | 2026-04-19 | 0 | 1 |
| Kapadvanj | Kheda | Potato | 832 | 137 | 462 | 58.14% | 2026-04-17 | 0 | 1 |
| Kapadvanj | Kheda | Tomato | 805 | 138 | 488 | 56.25% | 2026-04-12 | 0 | 1 |
| Mehsana (Mehsana Veg) | Mehsana | Onion | 785 | 205 | 441 | 54.86% | 2026-04-15 | 0 | 1 |
| Mehsana (Mehsana Veg) | Mehsana | Potato | 782 | 205 | 444 | 54.65% | 2026-04-18 | 0 | 1 |
| Mehsana (Mehsana Veg) | Mehsana | Tomato | 787 | 205 | 439 | 55.00% | 2026-04-20 | 0 | 1 |
| Padra | Vadodara | Onion | 781 | 205 | 445 | 54.58% | 2026-04-11 | 0 | 1 |
| Padra | Vadodara | Potato | 781 | 205 | 445 | 54.58% | 2026-04-13 | 0 | 1 |
| Padra | Vadodara | Tomato | 777 | 205 | 449 | 54.30% | 2026-04-13 | 0 | 1 |
| Porbandar | Porbandar | Onion | 803 | 205 | 423 | 56.11% | 2026-04-04 | 0 | 1 |
| Porbandar | Porbandar | Potato | 802 | 205 | 424 | 56.04% | 2026-04-18 | 0 | 1 |
| Porbandar | Porbandar | Tomato | 784 | 205 | 442 | 54.79% | 2026-04-13 | 0 | 1 |
| Rajkot (Veg.Sub Yard) | Rajkot | Onion | 801 | 205 | 425 | 55.97% | 2026-04-11 | 0 | 1 |
| Rajkot (Veg.Sub Yard) | Rajkot | Potato | 842 | 205 | 384 | 58.84% | 2026-04-17 | 0 | 1 |
| Rajkot (Veg.Sub Yard) | Rajkot | Tomato | 805 | 205 | 421 | 56.25% | 2026-04-20 | 0 | 1 |
| Surat | Surat | Onion | 813 | 182 | 436 | 56.81% | 2026-04-08 | 0 | 1 |
| Surat | Surat | Potato | 819 | 185 | 427 | 57.23% | 2026-04-20 | 0 | 1 |
| Surat | Surat | Tomato | 808 | 184 | 439 | 56.46% | 2026-04-20 | 0 | 1 |

---

## 3. Structural Findings & Operational Guardrails

1. **Snapshot Isolation**: Because `2026-12-01` sits after a `224`-day gap, rolling lag windows (`rolling_mean_7`, `rolling_mean_30`, `momentum`) must **reset/invalidate** across gaps `> 14` days rather than bridging April 2026 prices to December 2026.
2. **Minimum Continuous Span**: Every `(market, commodity)` series has `671–1,008` observed rows in the continuous span `2023-01-01` → `2026-04-20`, sufficient for chronological walk-forward validation (`2025`) and untouched holdout (`2026-01-01` → `2026-04-20`).
3. **Actionable Path to Close Gap**: Supply `DATA_GOV_API_KEY` in `.env` and run `python -m farmprice.pipelines.daily --start 2026-04-21 --end <today>` in a network-enabled environment to backfill `2026-04-21+` from Resource `35985678-0d79-46b4-9ed6-6f13308a1d24`.
