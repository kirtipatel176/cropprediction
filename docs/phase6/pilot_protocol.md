# Pilot Protocol — FarmPrice Advisor (Gujarat)

## Status
**Pending Recruitment & Field Execution** (Protocol prepared; no real farmer participants have been recruited or enrolled yet).

## 1. Pilot Objectives
Evaluate FarmPrice Advisor across five practical dimensions:
1. Forecast interpretability (7-, 14-, and 30-day horizons with uncertainty ranges).
2. Decision usefulness (net selling value comparison after transport, loading/unloading, commission, storage, and spoilage).
3. Mobile-first usability in Gujarati for users with varying digital literacy.
4. Production reliability of the daily ingestion, forecast, API, and notification pipeline.
5. Honest identification of missing data, translation gaps, and UX friction.

## 2. Scope & Target Setting
- **Region**: Gujarat (8 verified APMC markets: `Dahod (Veg. Market)`, `Surat`, `Kapadvanj`, `Rajkot (Veg.Sub Yard)`, `Mehsana (Mehsana Veg)`, `Porbandar`, `Padra`, `Deesa (Deesa Veg Yard)`).
- **Crops**: `Onion`, `Potato`, `Tomato`.
- **Target Participants**: 20–50 farmers (subject to formal recruitment, local partner approval, and informed consent).
- **Duration**: 4–6 weeks aligned with active harvest/marketing windows.
- **Primary Language**: Gujarati (`gu`), with English (`en`) and Hindi (`hi`) supported.
- **Channel**: Mobile-first web dashboard (`http://localhost:3000` / deployed HTTPS URL) + optional Telegram opt-in alerts.

## 3. Session Workflow
1. **Onboarding & Informed Consent**: Explain purpose, non-guarantee disclaimer, data collected, and withdrawal rights in Gujarati; obtain explicit opt-in (`POST /consent` / UI onboarding checkbox).
2. **Guided Walkthrough (10 min)**: Check current modal price, 7/14/30-day forecasts with uncertainty range, nearby mandi net-value comparison, and personalized recommendation.
3. **Independent Task Execution (10 min)**: Observe farmer completing core tasks without technical assistance.
4. **Usage Period (4–6 weeks)**: Optional daily/weekly usage and Telegram price alerts.
5. **Exit Survey & Semi-Structured Interview**: Collect feedback using `farmer_survey_gu.md` and `farmer_interview_guide_gu.md`.

## 4. Mandatory Disclaimer
> "FarmPrice Advisor provides estimates and decision-support information based on available market data. Actual prices may differ. Farmers should consider local market conditions, quality, transportation costs, storage costs, and their individual circumstances before making selling decisions."
