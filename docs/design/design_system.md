# FarmPrice Advisor Design System

## Design Vision & Principles

FarmPrice Advisor combines the clarity of a trustworthy agricultural decision tool with the restraint of a modern financial analytics workspace. The interface defaults to Gujarati (`gu`), supports instant switching to Hindi (`hi`) and English (`en`), and keeps critical price and net-realization figures calm, scannable, and honest.

Core principles enforced across every route:

1. **White-First Hierarchy**: Clean `#FFFFFF` primary canvas with `#F7F9F6` secondary bands and `#E8ECE8` hairlines rather than nested floating cards.
2. **Typography & Tabular Numerals**: `Inter` paired with `Noto Sans Gujarati` and `Noto Sans Devanagari`; all rupee amounts, percentages, intervals, and APMC dates use `tabular-nums`.
3. **Calm Natural Palette**: Agricultural deep green (`#237A4B`, `#175C38`, `#EAF4ED`) for primary actions, semantic forest/terracotta/ochre tones (`#238653`, `#C64C45`, `#B77B24`) strictly for data meaning.
4. **Honest Analytical Framing**: Observed APMC facts are separated from calibrated ML forecast ranges, TreeSHAP directional drivers, observational weather summaries, and explicit non-guarantee disclaimers.
5. **Mobile-First Usability**: Compact `MobileHeader`, 5-item `BottomNavigation`, `MobileBottomSheet` "More" menu, `FilterDrawer`, stacked/expandable comparison rows, and `44px` minimum touch targets.

## Design System Architecture

- **Tokens**: `frontend/tailwind.config.ts` and `frontend/src/app/globals.css`
- **Primitives**: `frontend/src/components/ui/` (`button.tsx`, `card.tsx`, `badge.tsx`, `input.tsx`, `chart-tooltip.tsx`)
- **Domain Design System**: `frontend/src/components/ds/` (`Navigation.tsx`, `PageHeader.tsx`, `Selectors.tsx`, `PricePrimitives.tsx`, `Charts.tsx`, `MarketTables.tsx`, `IntelligenceBlocks.tsx`, `RecommendationBlocks.tsx`, `AlertAndFeedback.tsx`, `MobileSheets.tsx`)
- **Application Modules**: `frontend/src/components/modules/` (Screens A–J)

