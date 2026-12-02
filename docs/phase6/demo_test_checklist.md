# Demo Verification Checklist

- [x] Backend `/health`, `/health/database`, `/health/model`, `/health/pipeline` return `200 OK`
- [x] `/api/v1/crops` (`3` crops) and `/api/v1/markets` (`8` markets) return `200 OK`
- [x] `/api/v1/prices?crop=Onion&market=Surat` returns `2026-12-01` (`₹3,250.0`)
- [x] `/api/v1/forecast?crop=Onion&market=Surat&horizon_days=7` returns `₹3,028.27` with interval & disclaimer
- [x] `/api/v1/intelligence/explanation` returns TreeSHAP drivers in EN & GU
- [x] `/api/v1/intelligence/mandi-comparison` returns net-value rankings
- [x] `/api/v1/advice/recommendation` returns decision + explanation
- [x] `frontend` builds (`next build` `11/11` pages) and passes `tsc --noEmit` + `vitest run` (`5/5`)
- [ ] Live visual walkthrough in browser with backend running on `:8000` (execute during live demo)
