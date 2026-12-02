# Phase 8 Source Reconciliation Report

**Module**: `src/farmprice/clean/source_reconciliation.py`  
**Identity Key**: `(arrival_date, state_name, district_name, market_name, commodity_name, variety_name, grade_name)`

---

## 1. Source Precedence Policy

1. **Rank 1 — `data_gov_snapshot`** (`data/raw/prices_snapshot_20261201.csv.gz`): Official `data.gov.in` daily snapshot.
2. **Rank 2 — `existing_hf_gujarat`** (`data/raw/prices/**/*.parquet`): Existing curated 2023–2026 Gujarat historical dataset.
3. **Rank 3 — `kaggle_mandi`** (`data/raw/kaggle_mandi/parquet/*.parquet`): Kaggle 2001–2026 nationwide archive.

---

## 2. Reconciliation Summary (Gujarat 3-Crop)

| Metric | Count |
| --- | ---: |
| Total input records | 388,684 |
| Unresolved identity rows | 0 |
| Exact duplicate rows (identical identity + identical prices) | 57,204 |
| Conflicting identities | 4 (8 rows) |
| Unique reconciled identities | 331,476 |

### Source Overlap Breakdown

| Source Set | Identity Count |
| --- | ---: |
| `kaggle_mandi` only | 274,206 |
| `existing_hf_gujarat \| kaggle_mandi` | 57,207 |
| `data_gov_snapshot` only | 63 |

### Conflicting Observations (`4` identities, `8` rows)

All 4 conflicts had **identical `modal_price`** (`₹1,025`–`₹1,750/q`); `existing_hf_gujarat` stored `NaN` for `min_price` or `max_price` where `kaggle_mandi` stored `0.0`. Per precedence policy, `existing_hf_gujarat` was selected and both versions are preserved in `data/reports/phase8/conflicts.csv`.
