# Mobile UX Architecture

## Core Navigation Model

- **Top Mobile Header (`MobileHeader`)**: Displays app brand, active APMC market, compact 3-language toggle (`ગુજ`, `हि`, `EN`), and a 40px+ "More" trigger opening `MobileBottomSheet`.
- **Bottom Tab Bar (`BottomNavigation`)**: Fixed 5-item primary navigation (`Home /`, `Prices /prices`, `Forecast /forecast`, `Markets /mandis`, `Profile /profile`) respecting `env(safe-area-inset-bottom)`.
- **More Sheet (`MobileBottomSheet`)**: Houses secondary modules (`Advice /advice`, `Intelligence /intelligence`, `Assistant /assistant`, `Alerts /alerts`, `Onboarding /onboarding`, `Welcome /welcome`).

## Mobile Screen Adaptations

1. **Touch Targets**: Primary buttons, selects, inputs, bottom tabs, and modal close controls enforce `44px` minimum height or `40px–44px` comfortable hit areas.
2. **Filter Drawer (`PriceExplorer`)**: Desktop's 5-column filter bar collapses on `<1024px` screens into a compact date-range row plus a `FilterDrawer` bottom sheet containing Search, Crop, District, Market, and Variety controls.
3. **Stacked Comparison Rows (`MandiComparison`)**: Wide comparison tables (`hidden md:block`) are replaced on `<768px` viewports (`md:hidden`) by `MarketComparisonRow` cards with an expandable `NetValueBreakdown` panel.
4. **Stacked Price History (`PriceExplorer`)**: Mobile shows compact two-column rows (Market + Date/Variety on left, Modal + Min–Max range on right).
5. **Sticky Keyboard-Safe Composer (`MarketAssistant`)**: Uses `sticky bottom-16 lg:bottom-4` so mobile users remain above the bottom navigation bar while typing.
