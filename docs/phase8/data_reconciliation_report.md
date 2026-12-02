# Phase 8 — Complete Data Reconciliation Report

## 1. Executive Reconciliation Summary

All raw, interim, and processed datasets in FarmPrice Advisor were audited programmatically against `data/raw/prices/`, `data/raw/prices_snapshot_20261201.csv.gz`, `data/interim/prices_clean/prices_clean.parquet`, and `data/processed/master_dataset.parquet`.

> **Key Audit Correction**: Earlier documentation (`docs/data_card.md`) stated `57,206` raw historical Gujarat rows. Exact parquet inspection shows **`57,207`** raw rows across the 12 Hugging Face partitions (`Onion`: `18,992`, `Potato`: `18,226`, `Tomato`: `19,989`).

### End-to-End Row-Count Waterfall

| Stage | Dataset / Operation | Rows In | Rows Excluded | Rows Out | Exclusion / Transformation Reason |
|---|---|---:|---:|---:|---|
| 1a | Raw Hugging Face Gujarat partitions (`2023-01-01` → `2026-04-20`, 12 parquet files) | — | — | `57,207` | Pre-filtered to `State = Gujarat` and crops `{Onion, Potato, Tomato}` across `46` normalized Gujarat markets |
| 1b | Raw `data.gov.in` daily snapshot (`2026-12-01`, `prices_snapshot_20261201.csv.gz`) | — | — | `17,340` | All-India single-day market snapshot across all commodities |
| **2** | **Combined Raw Input (`cleaning_report.csv`)** | **`74,547`** | **`0`** | **`74,547`** | Concatenated raw input to `clean_prices_with_audit` |
| 3 | Column Standardization & Market Name Normalization | `74,547` | `0` | `74,547` | Standardized `Arrival_Date`/`*_x0020_Price`, stripped `APMC` suffix & parenthesis spacing (`Surat APMC` → `Surat`) |
| 4 | Deduplication on `['date', 'market', 'commodity', 'variety', 'grade']` | `74,547` | `0` | `74,547` | `0` exact duplicate records found after including `grade` in key |
| 5 | Date & Price Validity Checks | `74,547` | `0` | `74,547` | `0` invalid dates, `0` negative/zero modal prices, `0` `min > modal` or `modal > max`, `0` missing `modal_price` |
| 6a | Snapshot State Filter (`State = Gujarat`) | `17,340` | `16,368` | `972` | Non-Gujarat states excluded from pilot scope |
| 6b | Snapshot Crop Filter (`{Onion, Potato, Tomato}`) | `972` | `909` | `63` | Non-target Gujarat commodities excluded |
| 6c | Pilot Market Filter (`8` verified Gujarat APMCs) | `57,207 + 63 = 57,270` | `37,758 + 39 = 37,797` | **`19,473`** | Excluded `38` non-pilot Gujarat markets (e.g., Ahmedabad Vasana `3,649`, Nadiad Piplag `2,490`, Anand `2,270`, Vadodara Sayajipura `2,095`) |
| 7 | Weather Join (`merge_prices_and_weather`, `many_to_one`) | `19,473` | `0` | **`19,473`** | `100.0%` match (`1,431` days × `8` markets = `11,448` weather days), `0` unmatched markets, `0` post-merge duplicates |

---

## 2. Raw Partition Breakdown (`data/raw/prices/`)

| Commodity | 2023 | 2024 | 2025 | 2026 (through `2026-04-20`) | Total Raw Rows |
|---|---:|---:|---:|---:|---:|
| **Onion** | 5,682 | 6,646 | 6,037 | 627 | **18,992** |
| **Potato** | 4,602 | 6,503 | 6,520 | 601 | **18,226** |
| **Tomato** | 5,320 | 6,951 | 7,031 | 687 | **19,989** |
| **Total** | **15,604** | **20,100** | **19,588** | **1,915** | **57,207** |

---

## 3. Field-Level Verification Findings (`master_dataset.parquet`)

| Audit Dimension | Result | Details & Findings |
|---|---|---|
| **Market Identity** | Verified (`8/8`) | Canonicalized via `market_registry` to `8` verified Gujarat APMCs (`Dahod`, `Surat`, `Kapadvanj`, `Rajkot`, `Mehsana`, `Porbandar`, `Padra`, `Deesa`) |
| **Commodity** | Verified (`3/3`) | `Potato`: `6,552`, `Onion`: `6,474`, `Tomato`: `6,447` (`19,473` total) |
| **Variety** | **Needs Normalization** | Top values: `Other` (`10,014`), `Tomato` (`2,622`), `Onion` (`2,601`), `Potato` (`1,842`). **Synonym drift found**: `Desi` (`809`) vs `Deshi` (`783`), and `(Red Nanital)` (`760`) vs `Red Nanital` (`42`) |
| **Grade** | Verified (`5` grades) | `FAQ` (`18,914`), `Local` (`234`), `Non-FAQ` (`232`), `Medium` (`55`), `Grade A` (`38`) |
| **Price Units** | Unspecified in Source | Neither HF partitions nor `2026-12-01` snapshot include a `Unit` column; `cleaning_report.csv` recorded `0` unit conversions and flagged `unspecified_unit` (`55,408` across all `74,547` interim rows). Values are empirically ₹/Quintal (`100 kg`). |
| **Arrival Date** | Verified | `1,146` distinct trading dates (`2023-01-01` → `2026-12-01`) with a `224`-day gap (`2026-04-21` → `2026-11-30`) |
| **Duplicates** | `0` duplicates | `0` duplicates on `(date, market, commodity, variety, grade)` and `0` duplicates on `(date, market, commodity)` |
| **Price Validity** | `2` partial nulls | `0` invalid `modal_price`, `min_price > max_price`, or out-of-bounds modal prices. **`2` rows have `max_price = NaN`** (`Rajkot`, `Potato`, `Desi`, `2023-01-21` and `2024-03-09`) |
| **Statistical Outliers** | Preserved (`334`) | `334` of `19,473` rows (`1.72%`) flagged `data_quality_flag = outlier` and preserved for inspection; `19,139` flagged `ok` |
| **Price Source Attribution** | **Bug Found** | All `19,473` rows in `master_dataset.parquet` carry `price_source = huggingface_mandi`, even though `24` rows on `2026-12-01` came from `prices_snapshot_20261201.csv.gz` (`data_gov_in_snapshot`) |
| **Weather Provenance** | **Mislabeling Found** | `weather_source = open_meteo_archive (Weather data by Open-Meteo.com)`. This is ERA5/reanalysis gridded historical weather, not direct weather-station observations. |
| **Arrivals** | `100%` Null | `arrivals` is `NaN` across all `19,473` rows |

---

## 4. Model Training Exclusions

- **Non-pilot Gujarat markets (`37,758` HF rows + `39` snapshot rows)**: Excluded so models evaluate strictly on the `8` geocoded, verified Gujarat APMCs.
- **2026-12-01 Snapshot (`24` rows)**: Preserved in `master_dataset.parquet` for live latest-price serving, **excluded from continuous modeling** (`2023-01-01` → `2026-04-20`) because of the preceding `224`-day missing span (`2026-04-21` → `2026-11-30`).
- **Outliers (`334` rows)**: Preserved in `master_dataset.parquet` and not silently dropped.
