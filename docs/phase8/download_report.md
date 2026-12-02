# Phase 8 Download Report

**Dataset Identifier**: `khandelwalmanas/daily-commodity-prices-india`  
**Kaggle Version**: `134`  
**Download Timestamp (UTC)**: `2026-12-02T06:40:21.782435+00:00`  
**Storage Directory**: `data/raw/kaggle_mandi/`  
**Manifest**: `data/raw/kaggle_mandi/download_manifest.json`  
**Status**: `success`

---

## 1. Archive Summary

- **Total Files Downloaded**: `52`
  - **Parquet Files**: `26` (`parquet/2001.parquet` – `parquet/2026.parquet`)
  - **CSV Files**: `26` (`csv/2001.csv` – `csv/2026.csv`)
- **Total Download Size**: `7,603,454,638` bytes (`7,251.22` MB / `7.08` GiB)
- **Total Parquet Rows**: `75,984,017`
- **Parquet Readability Verification**: `26 / 26` Parquet files verified readable via PyArrow (`ParquetFile` metadata + row-group read).
- **SHA-256 Checksums**: Computed and recorded for all `52` files in `download_manifest.json`.

---

## 2. Observed Coverage vs Published Claims

| Metric | Published Claim | Verified Observed Value |
| --- | --- | --- |
| Total records | ~75.96 million | **75,984,017** |
| Date range | 2001–2026 | **2001-01-10 to 2026-04-21** |
| Parquet files | Yearly Parquet files | **26** (`2001.parquet`–`2026.parquet`) |
| Distinct States (raw) | Multiple | **34** |
| Distinct Districts (raw) | Multiple | **642** |
| Distinct Markets (raw) | Multiple | **6,863** |
| Distinct Commodities (raw) | Multiple | **389** |

> [!IMPORTANT]
> `2026.parquet` ends on `2026-04-21` (`2026-04-20` for Gujarat Onion, Potato, and Tomato). The Kaggle archive **does not** close the `2026-04-21` through `2026-11-30` gap in the existing dataset, though it substantially extends historical depth backward from `2023-01-01` to `2001-07-07` (`331,414` Gujarat Onion/Potato/Tomato rows).
