# Phase 8 Coverage & Continuity Report

**Generated CSV Reports**:
- `data/reports/state_coverage.csv` (`34` states)
- `data/reports/crop_coverage.csv` (`389` commodities)
- `data/reports/market_coverage.csv` (`540` Gujarat `(market, commodity, variety, grade)` series)
- `data/reports/daily_coverage.csv` (`22,672` daily pilot market-crop rows)
- `data/reports/missing_periods.csv` (`1,067` gaps >= 7 days in pilot series)

---

## 1. Pilot 8-Market Date Coverage (`data/interim/gujarat_pilot_8_markets.parquet`)

| Market | First Observed | Last Observed | Total Records | Distinct Dates |
| --- | --- | --- | ---: | ---: |
| `Dahod (Veg. Market)` | 2007-08-24 | 2026-12-01 | 17,260 | 5,962 |
| `Deesa (Deesa Veg Yard)` | 2008-01-18 | 2026-12-01 | 10,791 | 3,922 |
| `Kapadvanj` | 2005-10-05 | 2026-12-01 | 12,052 | 4,587 |
| `Mehsana (Mehsana Veg)` | 2008-06-18 | 2026-12-01 | 11,075 | 3,905 |
| `Padra` | 2005-02-08 | 2026-12-01 | 14,885 | 5,127 |
| `Porbandar` | 2016-09-28 | 2026-12-01 | 3,485 | 1,364 |
| `Rajkot (Veg.Sub Yard)` | 2016-08-17 | 2026-12-01 | 7,450 | 2,679 |
| `Surat` | 2002-04-01 | 2026-12-01 | 16,003 | 5,513 |
| **Total** | **2002-04-01** | **2026-12-01** | **93,001** | — |

---

## 2. Investigation of the 2026 Historical Gap (`2026-04-21` to `2026-11-30`)

- **Result**: The Kaggle archive's `2026.parquet` ends on `2026-04-21` nationwide and `2026-04-20` for Gujarat (`0` rows between `2026-04-21` and `2026-11-30` in either `gujarat_pilot_8_markets` or `gujarat_all_markets_3_crops`).
- **Conclusion**: The `2026-04-21` through `2026-11-30` gap is **not closed** by this archive. Target `modal_price` is never forward-filled or interpolated across this gap.
