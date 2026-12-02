# Final Demonstration Script

**Data Note:** All prices, forecasts, mandi comparisons, and recommendations below use real project data (`master_dataset.parquet`, `2023-01-01` → `2026-12-01`) and trained LightGBM artifacts (`models/`).

## Prerequisites
1. Terminal 1: `source .venv/bin/activate && uvicorn farmprice.serve.api:app --host 127.0.0.1 --port 8000`
2. Terminal 2: `cd frontend && npm run dev`
3. Browser: Open `http://localhost:3000`

## Step-by-Step Walkthrough (14 Checkpoints)
1. **Open App**: Dashboard loads in **Gujarati (`ગુજરાતી`)** by default with `ડુંગળી · સુરત` (`Onion · Surat`).
2. **Language Switch**: Toggle `ગુજરાતી` / `हिन्दी` / `EN` in top-right header and confirm labels update.
3. **Select Crop & Mandi**: Choose `ડુંગળી` (`Onion`) and `સુરત` (`Surat`).
4. **Latest Price & Date**: Verify current modal price (`₹3,250/ક્વિન્ટલ`) and reporting date (`2026-12-01`) appear.
5. **Historical Trends (`બજાર ભાવ`)**: Open Price Explorer to inspect 813 historical price observations and chart.
6. **Multi-Horizon Forecasts (`ભાવ અંદાજ`)**: View 7-, 14-, and 30-day forecasts (`~₹3,028` at 7d).
7. **Uncertainty & Limitations**: Point out the lower/upper prediction bounds, reliability badge (`low`), and non-guarantee disclaimer.
8. **Nearby Mandi Comparison (`નજીકની મંડી`)**: Enter lot quantity (`20` quintals) and vehicle (`tempo`) to compare estimated net selling values after transport, loading, and commission.
9. **Personalized Recommendation (`વેચાણ સલાહ`)**: Enter storage availability, transport cost, and cash urgency; click submit to view recommendation + TreeSHAP explanation.
10. **Notifications (`ચેતવણીઓ` / `નોંધણી`)**: Demonstrate explicit consent checkbox before saving preferences or alert subscriptions.
11. **Unavailable Data Handling**: Stop backend or query an unsupported crop/horizon to show clear unavailable-data messaging instead of silent failure.
