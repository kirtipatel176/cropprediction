# Component Inventory

## UI Primitives (`frontend/src/components/ui/`)

| Component | File | Purpose |
|---|---|---|
| `Button` | `button.tsx` | Primary (`#237A4B`), outline, ghost, and destructive actions (`min-h-[44px]` default) |
| `Card`, `CardHeader`, `CardTitle`, `CardContent` | `card.tsx` | Restrained bordered surfaces (`#FFFFFF`, `border-[#E8ECE8]`) |
| `Badge` | `badge.tsx` | Semantic `success`, `warning`, `danger`, and `neutral` indicators |
| `Input`, `Select` | `input.tsx` | Accessible 44px height controls with `#237A4B` focus ring |
| `ChartTooltip` | `chart-tooltip.tsx` | Clean tooltip formatting INR currency values with crisp borders |

## Domain Design System (`frontend/src/components/ds/`)

| Component | File | Purpose |
|---|---|---|
| `AppSidebar`, `MobileHeader`, `BottomNavigation`, `getNavGroups` | `Navigation.tsx` | Responsive desktop sidebar + mobile header/bottom nav + language toggles |
| `PageHeader` | `PageHeader.tsx` | Standardized page eyebrow, responsive H1, subtitle, and action slot |
| `CropSelector`, `MarketSelector`, `LocationSelector`, `DateRangeSelector` | `Selectors.tsx` | Shared filter and horizon controls |
| `PriceDisplay`, `PriceChangeIndicator`, `DataFreshnessLabel` | `PricePrimitives.tsx` | Tabular rupee figures, directional change pills, and staleness badge |
| `PriceTrendChart`, `ForecastChart`, `PredictionInterval` | `Charts.tsx` | Recharts historical/forecast curve visuals + prediction interval bar |
| `MarketComparisonTable`, `MarketComparisonRow`, `NetValueBreakdown` | `MarketTables.tsx` | Desktop comparison table + mobile expandable breakdown rows |
| `IntelligenceEvent`, `WeatherRiskIndicator`, `ArrivalTrend` | `IntelligenceBlocks.tsx` | Anomaly evidence entries, observational weather summary, supply availability |
| `RecommendationSummary`, `RecommendationScenario` | `RecommendationBlocks.tsx` | Plain-language selling guidance + Downside/Expected/Upside lot math |
| `AlertItem`, `EmptyState`, `LoadingSkeleton`, `ErrorState`, `ConfirmationDialog` | `AlertAndFeedback.tsx` | Notification rows, skeletons, recoverable errors, destructive confirmation modal |
| `MobileBottomSheet`, `FilterDrawer` | `MobileSheets.tsx` | Touch-friendly mobile sheets for secondary navigation and filters |

## Application Modules & Routes

| Screen | Route | Module |
|---|---|---|
| A. Welcome | `/welcome` | `WelcomeLanding.tsx` |
| B. Farmer Dashboard | `/` | `FarmerDashboard.tsx` |
| C. Market Prices | `/prices` | `PriceExplorer.tsx` |
| D. Price Forecast | `/forecast` | `ForecastDashboard.tsx` |
| E. Mandi Comparison | `/mandis` | `MandiComparison.tsx` |
| F. Market Intelligence | `/intelligence` | `MarketIntelligence.tsx` |
| G. My Recommendations | `/advice` | `DecisionSupport.tsx` |
| H. AI Market Assistant | `/assistant` | `MarketAssistant.tsx` |
| I. Alerts & Notifications | `/alerts` | `AlertsManager.tsx` |
| J. Profile, Settings & Onboarding | `/profile`, `/settings`, `/onboarding` | `ProfileSettings.tsx`, `OnboardingFlow.tsx` |
