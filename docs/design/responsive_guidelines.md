# Responsive Guidelines

## Breakpoints

| Tier | Viewport Width | Navigation Chrome | Primary Layout Pattern |
|---|---|---|---|
| Mobile | `320px–767px` | `MobileHeader` + `BottomNavigation` + `MobileBottomSheet` | Single-column flow, stacked cards/rows, `FilterDrawer` |
| Tablet | `768px–1023px` | `MobileHeader` + `BottomNavigation` + `MobileBottomSheet` | 2-column forms and charts, scrollable desktop tables enabled at `md` |
| Desktop | `>=1024px` | Sticky collapsible `AppSidebar` (`76px`/`252px`) + top context bar | Multi-column editorial splits (`lg:grid-cols-12`), sticky table headers |

## Layout & Overflow Safeguards

- Root horizontal overflow prevention via `overflow-x: hidden` on `html` and `body`.
- Safe-area bottom padding (`pb-24 lg:pb-12`) keeps primary page content and sticky assistant controls clear of the `BottomNavigation` bar.
- Responsive tables (`MarketComparisonTable`, `PriceExplorer` table) render strictly inside `hidden md:block` containers while `md:hidden` sections render touch-friendly `MarketComparisonRow` cards and stacked price rows.

