# Limitations and Future Work

## Known Limitations
1. **2026 Price Gap**: Upstream Hugging Face 2026 archive ends `2026-04-20`, leaving `2026-04-21..2026-11-30` missing before the `2026-12-01` snapshot.
2. **Missing Arrivals Volume**: `arrivals` is absent in the acquired dataset, limiting supply-shock signals.
3. **Holdout Seasonality & Calibration**: 2026 holdout covers Jan–Apr only; some series (e.g., `Onion` at `Surat`, `63.3%` vs `80%` target) under-cover nominal intervals and are flagged `reliability = low`.
4. **Unit Convention**: AGMARKNET reports `₹/Quintal` (100 kg), whereas Gujarat farmers commonly use `₹/મણ` (20 kg).
5. **Unverified Field Outcomes**: No real farmer pilot has been executed yet; backtest results are historical simulations only.

## Future Work
- Obtain `DATA_GOV_API_KEY` or run `agmarknet` on Python `>=3.10` for continuous daily updates and arrival quantities.
- Add an optional `₹/મણ` (20 kg) display toggle in the Gujarati UI after native-speaker review.
- Recalibrate conformal intervals on rolling 90-day validation windows as new 2026–2027 data arrives.
- Conduct the 4–6 week Gujarat farmer pilot (20–50 participants) and update `pilot_issue_register.md`.
