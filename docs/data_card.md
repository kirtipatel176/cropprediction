# Data Card

## 1. Investigated & Acquired Data Sources

### A. Hugging Face Hub — `Devapriyaraja/mandi-india-daily-prices-2001-2026` (Acquired 2023–2026)
- **Official URL**: `https://huggingface.co/datasets/Devapriyaraja/mandi-india-daily-prices-2001-2026`
- **Upstream Attribution**: Compiled from AGMARKNET / `data.gov.in` (*Variety-wise Daily Market Prices Data of Commodity*, Resource ID `35985678-0d79-46b4-9ed6-6f13308a1d24`, Government Open Data License – India).
- **Acquired Partitions**: `2023`–`2026` filtered to `Gujarat` (`Onion`, `Potato`, `Tomato`) stored unchanged under `data/raw/prices/{onion,potato,tomato}/hf_mandi_*_gujarat_<year>.parquet` (`57,206` Gujarat target-crop rows across `2023-01-01` to `2026-04-20`).
- **Fields**: `State`, `District`, `Market`, `Commodity`, `Variety`, `Grade`, `Arrival_Date` (`YYYY-MM-DD`), `Min_Price`, `Max_Price`, `Modal_Price`, `Commodity_Code`.
- **Known Limitations**: `Arrivals` and `Unit` are not included in this archive (`Modal_Price` is reported in ₹/Quintal); 2026 partition ends `2026-04-20`, leaving a gap between `2026-04-21` and `2026-11-30`.

### B. Open Government Data (OGD) Platform India — `data.gov.in`
- **Historical Resource**: `https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24` (GODL-India; requires `DATA_GOV_API_KEY`; live audit timed out).
- **Daily Snapshot Resource**: `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070` (`data/raw/prices_snapshot_20261201.csv.gz`, `17,340` rows for `2026-12-01`).

### C. AGMARKNET Official Portal (`agmarknet.gov.in`) & CEDA Agri API
- **AGMARKNET 2.0**: `https://agmarknet.gov.in` (no public developer REST contract; `agmarknet` PyPI package requires Python `>= 3.10`).
- **CEDA API**: `https://api.ceda.ashoka.edu.in/v1` (returned HTTP `401` without a registered `CEDA_API_KEY`).

### D. Weather — Open-Meteo Archive & Geocoding APIs
- **Official URL**: `https://archive-api.open-meteo.com/v1/archive` and `https://geocoding-api.open-meteo.com/v1/search`
- **Attribution**: `Weather data by Open-Meteo.com`
- **Fields**: Daily observed `rain_mm`, `temperature_max`, `temperature_min`, `temperature_mean`.

---

## 2. Pilot Scope & Verified Coverage (`config/config.yaml`)
- **State**: `Gujarat`
- **Crops**: `Onion`, `Potato`, `Tomato`
- **Markets (8 districts, verified via historical coverage + Open-Meteo Geocoding)**:
  1. `Dahod (Veg. Market) APMC` (Dahod — `22.83283, 74.25986`) — `982–1,009` observed days/crop
  2. `Surat APMC` (Surat — `21.19594, 72.83023`) — `808–819` observed days/crop
  3. `Kapadvanj APMC` (Kheda — `23.02302, 73.07113`) — `800–832` observed days/crop
  4. `Rajkot (Veg.Sub Yard) APMC` (Rajkot — `22.29161, 70.79322`) — `801–842` observed days/crop
  5. `Mehsana (Mehsana Veg) APMC` (Mehsana — `23.59864, 72.38472`) — `782–787` observed days/crop
  6. `Porbandar APMC` (Porbandar — `21.64219, 69.60929`) — `784–803` observed days/crop
  7. `Padra APMC` (Vadodara — `22.23980, 73.08451`) — `777–781` observed days/crop
  8. `Deesa (Deesa Veg Yard) APMC` (Banaskantha — `24.25612, 72.17928`) — `672–709` observed days/crop
- **Master Dataset Summary (`data/processed/master_dataset.parquet`)**:
  - `19,473` merged rows across `1,146` distinct trading dates (`2023-01-01` to `2026-12-01`)
  - `100.0%` Open-Meteo observed weather match (`0` missing weather rows, `0` unmatched markets, `0` duplicate rows)
  - `334` rows flagged non-destructively as statistical outliers (`data_quality_flag = outlier`) and preserved

---

## 3. Cleaning, Weather Integration & Missing-Data Policy
- **Market Name Normalization**: Strips spacing drift around parentheses and trailing `APMC` suffix (`Surat` + `Surat APMC` → `Surat`; `Rajkot(Veg.Sub Yard) APMC` + `Rajkot (Veg.Sub Yard)` → `Rajkot (Veg.Sub Yard)`) so 2023–2025 Agmarknet 1.0 and 2025–2026 Agmarknet 2.0 / `data.gov.in` records form continuous series.
- **Deduplication key**: `['date', 'market', 'commodity', 'variety', 'grade']`
- **Unit normalization (`normalize_units`)**: Converts known units (`Rs./Kg`, `Rs./Tonne`, etc.) to `Rs./Quintal`; preserves and flags `unspecified` units when `Unit` is missing in the source export.
- **Missing-Data Policy (`build_daily_calendar`)**:
  - `market_holiday`: Sundays / scheduled market closures.
  - `missing_mandi_report`: Non-Sunday date with no published mandi report.
  - `missing_price_value`: Record exists but `modal_price` is missing.
  - Target `modal_price` is **never** forward-filled or interpolated.

---

## 4. Phase 8 Nationwide Archive Integration (`khandelwalmanas/daily-commodity-prices-india`)
- **Kaggle Dataset**: `khandelwalmanas/daily-commodity-prices-india` (version `134`, `52` files / `26` yearly Parquet files, `75,984,017` rows, `7,603,454,638` bytes, `2001-01-10` to `2026-04-21`, `34` states, `642` districts, `6,863` markets, `389` commodities).
- **Reconciled Gujarat 3-Crop Interim**:
  - `data/interim/gujarat_pilot_8_markets.parquet` (`93,001` rows, `2002-04-01` to `2026-12-01`)
  - `data/interim/gujarat_all_markets_3_crops.parquet` (`331,476` rows across `108` Gujarat markets)
- **Rebuilt Pilot Master (`data/processed/master_dataset.parquet`)**: `93,001` rows across `7,669` distinct trading dates (`2002-04-01` to `2026-12-01`), `100.0%` Open-Meteo reanalysis weather match (`0` missing weather rows, `0` duplicates). Backup preserved at `backups/master_dataset_pre_phase8.parquet`.
- **Nationwide Partitioned Archive**: `data/processed/nationwide_mandi/` (partitioned by `state_slug` and `year`, ZSTD Parquet).
- **2026 Gap**: `2026.parquet` ends `2026-04-21` nationwide (`2026-04-20` for Gujarat), so the `2026-04-21`–`2026-11-30` gap remains open.
