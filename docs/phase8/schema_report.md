# Phase 8 Schema Inspection & Standardization Report

**Source**: `data/raw/kaggle_mandi/parquet/*.parquet` (`26` yearly files, `75,984,017` rows)  
**Standardization Module**: `src/farmprice/clean/schema_mapping.py`

---

## 1. Inspected Source Schema

All 26 Kaggle Parquet files contain **11 columns**:

| Source Column | Arrow Type (`2001.parquet`) | Arrow Type (`2002`–`2026.parquet`) | Target Canonical Field |
| --- | --- | --- | --- |
| `State` | `string` | `string` | `state_name` (+ `raw_state_name`) |
| `District` | `string` | `string` | `district_name` (+ `raw_district_name`) |
| `Market` | `string` | `string` | `market_name` (+ `raw_market_name`) |
| `Commodity` | `string` | `string` | `commodity_name` (+ `raw_commodity_name`) |
| `Variety` | `string` | `string` | `variety_name` (+ `raw_variety_name`) |
| `Grade` | `string` | `string` | `grade_name` (+ `raw_grade_name`) |
| `Arrival_Date` | `string` | `string` | `arrival_date` (`YYYY-MM-DD`) |
| `Min_Price` | `int64` | `double` | `min_price` (`float64`) |
| `Max_Price` | `double` | `double` | `max_price` (`float64`) |
| `Modal_Price` | `int64` | `double` | `modal_price` (`float64`) |
| `Commodity_Code` | `int64` | `int64` | `commodity_id` (`agmarknet_<code>`) |

> [!NOTE]
> `2001.parquet` stores `Min_Price` and `Modal_Price` as `int64`, while `2002.parquet`–`2026.parquet` store them as `double`. DuckDB ingestion casts all price columns to `DOUBLE` (`float64`) and handles schema union cleanly via `union_by_name=true` / explicit `CAST`.

---

## 2. Comparison with Existing Project Sources

- **Existing Historical Gujarat (`data/raw/prices/**/*.parquet`)**: Identical 11-column schema (`State`..`Commodity_Code`), `57,207` rows.
- **All-India Snapshot (`data/raw/prices_snapshot_20261201.csv.gz`)**: 10 columns (`Commodity_Code` absent; price columns named `Min_x0020_Price`, `Max_x0020_Price`, `Modal_x0020_Price`; `Arrival_Date` in `DD/MM/YYYY`), `17,340` rows.

---

## 3. Standardized Internal Representation

`src/farmprice/clean/schema_mapping.py` maps all sources into 23 columns:
- **Normalized Identifiers & Fields**: `state_name`, `district_name`, `market_name`, `market_id`, `commodity_name`, `commodity_id`, `variety_name`, `grade_name`, `arrival_date`, `min_price`, `max_price`, `modal_price`, `price_unit`
- **Source Provenance**: `source_name`, `source_record_id`, `source_file`, `source_updated_at`, `raw_state_name`, `raw_district_name`, `raw_market_name`, `raw_commodity_name`, `raw_variety_name`, `raw_grade_name`
