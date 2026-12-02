# Report 3 — Frontend Status Audit

**Framework:** Next.js `14.2.21` (App Router, `output: "standalone"`), React `18.3.1`, TypeScript `5.7.2` (`strict: true`), Tailwind CSS `3.4.17`, Recharts `2.15.0`.  
**Tests & Typecheck:** `vitest` (`6/6` tests passed in [app.test.tsx](file:///Users/kirtipatel/Downloads/Colleage/farmprice/frontend/src/test/app.test.tsx)), `npx tsc --noEmit` (`0` errors).

---

## 1. Page-by-Page Inventory (`frontend/src/app/`)

| Route | Component | Status | API Calls | Notes / Issues |
|---|---|---|---|---|
| `/` | `FarmerDashboard` | `IMPLEMENTED AND VERIFIED` | `getLatestPrices`, `getPriceHistory`, `getForecast`, `getAnomalies` | Quick advice is computed client-side from `expected_change_pct` rather than `/api/v1/advice/recommendation` |
| `/welcome` | `WelcomeLanding` | `IMPLEMENTED AND VERIFIED` | None (static) | Editorial landing page linking to `/onboarding`, `/`, `/prices`, `/forecast`, `/mandis` |
| `/prices` | `PriceExplorer` | `IMPLEMENTED AND VERIFIED` | `getPriceHistory` | District/market/crop/variety/date filtering, sortable table, mobile cards; no CSV export button |
| `/forecast` | `ForecastDashboard` | `IMPLEMENTED AND VERIFIED` | `getForecast`, `getPriceHistory`, `getExplanation` | 7/14/30d horizon selector, conformal interval, TreeSHAP drivers, accuracy metrics |
| `/mandis` | `MandiComparison` | `IMPLEMENTED AND VERIFIED` | `compareMandis` | Net value comparison + horizontal Recharts `BarChart` |
| `/intelligence` | `MarketIntelligence` | `IMPLEMENTED AND VERIFIED` | `getMarketTrends`, `getAnomalies` | Seasonality bar chart, 7/30/90d trends, market spread, weather risk |
| `/advice` | `DecisionSupport` | `IMPLEMENTED AND VERIFIED` | `postRecommendation`, `getAdviceHistory` | Full lot/storage/cash-need decision form + history |
| `/alerts` | `AlertsManager` | `PARTIALLY IMPLEMENTED` | `getAnomalies`, `getNotificationHistory`, `subscribeNotifications` | `readIds` is ephemeral React state; `getNotificationPreferences` in `api.ts:296` is unused |
| `/assistant` | `MarketAssistant` | `PARTIALLY IMPLEMENTED` | `getLatestPrices`, `getForecast`, `getExplanation`, `compareMandis`, `getAnomalies` | No backend LLM/chat API; uses client-side keyword matching (`detectTargets`) |
| `/onboarding` | `OnboardingFlow` | `PARTIALLY IMPLEMENTED` | `registerFarmer` | Discards `access_token` returned by `/api/v1/farmer/register`; stores only `fp_user_id` |
| `/profile` & `/settings` | `ProfileSettings` | `PARTIALLY IMPLEMENTED` | `getFarmerProfile`, `updateFarmerProfile`, `saveConsent`, `updateNotificationPreferences` | `storageCapacity` & `defaultVehicle` saved only to `localStorage`; `saveConsent` calls broken `/consent` path |

---

## 2. Missing Pages & Capabilities

- **Commodity Catalogue (`/crops`) & Details (`/crops/[id]`):** Not implemented. `CropItem` fields (`perishability`, `spoilage_rate_per_week`, `storage_cost_per_quintal_per_week`, `max_safe_holding_days`) are unused in UI.
- **Market Directory (`/markets`):** Not implemented. Markets only appear in `MarketSelector` (`8` Gujarat fallback markets in `context.tsx`).
- **State Selection:** Not implemented. `MarketItem.state` is never used; `context.tsx` hardcodes Gujarat context (`FALLBACK_CROPS`, `FALLBACK_MARKETS`, `fp_user_id = "farmer_gujarat_1"`).
- **Coverage Dashboard (`/coverage`):** Not implemented. Backend `/api/v1/coverage/*` endpoints have no UI.
- **User Authentication (`/login`):** Not implemented. `requestJson<T>()` in `frontend/src/lib/api.ts` never attaches an `Authorization: Bearer` header.
- **Admin Dashboard (`/admin`):** Not implemented. Backend `/api/v1/admin/*` endpoints have no UI.
- **App Router Boundaries:** No `loading.tsx`, `error.tsx`, or `not-found.tsx` files exist in `frontend/src/app/` (inline `LoadingSkeleton`/`ErrorState` components are used inside modules instead).

---

## 3. Critical API Integration Mismatch

- **`POST /consent` Broken Proxy (`frontend/src/lib/api.ts` vs `frontend/next.config.mjs`):**  
  `apiClient.saveConsent()` calls `POST /consent`, whereas `next.config.mjs` only defines rewrites for `/api/v1/:path*` and `/health/:path*`. When running behind the Next.js proxy without `NEXT_PUBLIC_API_URL`, `POST /consent` will return `404`.
