# Phase 8 Data Quality Report

**Scope**: Nationwide Kaggle Archive (`75,984,017` rows) + Gujarat 3-Crop Multi-Source Union (`388,684` rows)  
**Validation Module**: `src/farmprice/clean/kaggle_validation.py`

---

## 1. Nationwide Archive Validation (DuckDB Streaming Scan)

| Check | Count | Share |
| --- | ---: | ---: |
| Total records | 75,984,017 | 100.00% |
| Missing required fields | 0 | 0.00% |
| Invalid dates | 0 | 0.00% |
| Out-of-range dates (`<2001-01-01` or `>2026-12-31`) | 0 | 0.00% |
| Negative prices | 0 | 0.00% |
| Zero modal prices | 0 | 0.00% |
| `max_price < min_price` | 37,686 | 0.05% |
| `modal_price` outside `[min_price, max_price]` | 1,786,196 | 2.35% |
| Structurally valid records | 75,946,331 | 99.95% |

---

## 2. Gujarat 3-Crop Combined Validation (`388,684` rows)

- **Missing required fields**: `0`
- **Invalid / out-of-range dates**: `0`
- **Negative / zero modal prices**: `0`
- **`max_price < min_price` (invalid)**: `19` (`0.005%`)
- **`modal_price` outside `[min_price, max_price]` (`suspicious_bounds`)**: `39` (`0.010%`)
- **Valid records**: `388,645` (`99.99%`)

### Statistical Outlier Classification (Non-Destructive)

| Outlier Class | Count |
| --- | ---: |
| `normal` | 375,700 |
| `unusual_valid_observation` | 7,241 |
| `genuine_market_shock` | 5,724 |
| `data_quality_error` | 19 |

All suspicious and outlier records are preserved with explicit `validation_status` and `outlier_class` flags rather than silently deleted.
