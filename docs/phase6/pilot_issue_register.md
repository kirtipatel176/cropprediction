# Pilot & Pre-Pilot Issue Register

| ID | Description | Category | Severity | Reproduction / Evidence | Proposed Fix / Status |
| --- | --- | --- | --- | --- | --- |
| ISS-001 | `next build` failed with `PageNotFoundError: /_document` over stale `.next` dev cache | Build / Deployment | **High** | Ran `npm run build` after `next dev` | **Resolved** — clean `rm -rf .next` + Node 20 (`v20.19.0`) builds `11/11` pages cleanly |
| ISS-002 | Frontend showed `—` / `પૂરતી માહિતી નથી` when FastAPI on `:8000` was not running | Usability / Startup | **High** | User screenshot on `:3000` without `:8000` | **Documented** — added clear two-terminal startup & `/health` check in `README.md` and `deployment_guide.md` |
| ISS-003 | `2026-04-21..2026-11-30` historical price gap before `2026-12-01` snapshot | Data Freshness | **Medium** | `coverage_report.csv` & `data_card.md` | **Mitigated** — target shifting isolated to continuous `<= 2026-04-20`; live `data.gov.in` key needed for daily sync |
| ISS-004 | Holdout empirical interval coverage for `Onion`/`Surat` 7d is `63.3%` (< `80%` target) | Forecast Calibration | **Medium** | `GET /api/v1/forecast` output | **Open (Mitigated)** — surfaced via `reliability = low` and Gujarati/English disclaimer; recalibrate conformal window with more recent 2026 data |
| ISS-005 | `₹/Quintal` (100 kg) vs local Gujarati `₹/મણ` (20 kg) unit preference | Gujarati UX | **Medium** | Pre-pilot UX audit | **Open** — validate with native speakers & farmers during pilot; consider optional unit toggle |
| ISS-006 | Daily `arrivals` volume unavailable in upstream Hugging Face / `2026-12-01` exports | Feature Coverage | **Low** | `data_card.md` | **Open** — integrate `agmarknet` arrival quantities when running on Python >=3.10 |
