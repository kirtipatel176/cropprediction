# Accessibility Checklist

- [x] **Semantic Landmarks**: Distinct `<aside aria-label="Desktop sidebar navigation">`, `<header>`, `<nav>`, `<main>`, and `<footer>` landmarks across `AppShell` and `Navigation`.
- [x] **Accessible Form Controls**: Every `<Input>` and `<Select>` has an explicit visible `<label>` or `aria-label` across `Selectors.tsx`, `PriceExplorer.tsx`, `DecisionSupport.tsx`, `AlertsManager.tsx`, `ProfileSettings.tsx`, and `OnboardingFlow.tsx`.
- [x] **Modal Dialog Semantics**: `MobileBottomSheet`, `FilterDrawer`, and `ConfirmationDialog` render with `role="dialog"`, `aria-modal="true"`, accessible titles (`aria-label` / `aria-labelledby`), and explicit Close/Cancel buttons.
- [x] **Error Alerts**: `ErrorState` uses `role="alert"` with high-contrast `#C64C45` foreground and optional retry action.
- [x] **Reduced Motion**: `globals.css` includes `@media (prefers-reduced-motion: reduce)` disabling non-essential animations and transitions.
- [x] **Color + Text Redundancy**: Status badges, forecast direction indicators (`PriceChangeIndicator`), and severity alerts pair color with explicit icons and Gujarati/Hindi/English labels rather than relying on color alone.
- [x] **Touch Target Sizing**: Primary buttons and form inputs maintain `min-h-[44px]` for mobile reachability.
