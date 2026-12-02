# Phase 8 Market & Commodity Mapping Report

**Reference Tables Created**:
- `data/reference/market_master.csv` (`108` rows)
- `data/reference/market_aliases.csv` (`161` rows)
- `data/reference/commodity_master.csv` (`6` rows)
- `data/reference/variety_grade_mapping.csv` (`76` rows)

---

## 1. Market Master

- All **8 existing Gujarat pilot APMCs** (`gj_dahod_veg_market_apmc`, `gj_surat_apmc`, `gj_kapadvanj_apmc`, `gj_rajkot_veg_sub_yard_apmc`, `gj_mehsana_veg_apmc`, `gj_porbandar_apmc`, `gj_padra_apmc`, `gj_deesa_veg_yard_apmc`) are mapped first, preserving their canonical `market_id`s and Open-Meteo verified coordinates (`verification_status = verified`).
- `100` additional Gujarat APMCs observed in the Kaggle archive are recorded with deterministic `market_id`s and `verification_status = unverified` (coordinates left blank rather than invented).

## 2. Commodity, Variety & Grade Mapping

- Supported pilot crops: `Onion`, `Potato`, `Tomato` (across `6` observed `Commodity_Code` / raw name combinations).
- `76` distinct `(commodity, raw_variety, variety, raw_grade, grade)` combinations are preserved without merging unlike grades or varieties.
