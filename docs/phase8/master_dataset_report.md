# Phase 8 Master Dataset Report

**Output Path**: `data/processed/master_dataset.parquet`  
**Backup Path**: `backups/master_dataset_pre_phase8.parquet`  
**Backup SHA-256**: `c22e4f7b3eaa70d1c47bd190cf6a9c788ccebfc6c49cbb4cb5c96d339226829d`  
**New SHA-256**: `4fcada7ee3f97f4f364f9273f3f2b62b36b67c9f47e544d1cc079ee856a62d79`

---

## 1. Before vs After Comparison

| Metric | Pre-Phase 8 Baseline | Phase 8 Reconciled Master |
| --- | ---: | ---: |
| Total rows | 19,473 | **93,001** |
| Distinct trading dates | 1,146 | **7,669** |
| Date range | `2023-01-01` – `2026-12-01` | **`2002-04-01` – `2026-12-01`** |
| Pilot markets | 8 | 8 |
| Crops | 3 (`Onion`, `Potato`, `Tomato`) | 3 (`Onion`, `Potato`, `Tomato`) |
| Weather join coverage | 100.0% | **100.0%** |
| Duplicate rows | 0 | 0 |

## 2. Source Provenance Breakdown

| `price_source` | Row Count |
| --- | ---: |
| `kaggle_mandi` | 73,528 |
| `existing_hf_gujarat` | 19,449 |
| `data_gov_snapshot` | 24 |
| **Total** | **93,001** |

## 3. Additional Datasets Preserved

- **Expanded Gujarat Candidate Dataset**: `data/interim/gujarat_all_markets_3_crops.parquet` (`331,476` rows across `108` Gujarat markets)
- **Nationwide Partitioned Parquet Archive**: `data/processed/nationwide_mandi/` (partitioned by `state_slug` and `year`, ZSTD compressed, `75,984,017` source records)
