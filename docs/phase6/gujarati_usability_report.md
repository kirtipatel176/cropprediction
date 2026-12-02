# Gujarati Usability Testing Report

## Status
**Automated UI & Localization Checks Completed; Native-Speaker & Farmer Field Review Pending.**

## 1. Automated Verification Performed
- **Vitest (`frontend/src/test/app.test.tsx`)**: `5 / 5` tests passed, verifying Gujarati (`gu`) default rendering, runtime switching to English (`en`) and Hindi (`hi`), error-state fallbacks, onboarding consent gate, and form submissions.
- **TypeScript & Build**: `tsc --noEmit` (`0` errors) and `next build` (`11/11` pages) passed.
- **UI Inspection**: Verified Gujarati header (`ફાર્મપ્રાઇસ સલાહકાર`), crop/mandi selectors (`ડુંગળી · સુરત`), disclaimer footer, and empty/unavailable-data messaging (`પૂરતી માહિતી નથી`).

## 2. Usability & Localization Checklist for Native-Speaker Review
| Area | What Must Be Checked With Native Speakers | Preliminary Severity |
| --- | --- | --- |
| Agricultural terminology | Confirm terms like `મોડલ ભાવ` (modal price), `સંભવિત રેન્જ` (interval), `બગાડ` (spoilage), `કમિશન` (commission) match local APMC vocabulary | **High** (pre-pilot) |
| Price units & numbers | Confirm `₹/ક્વિન્ટલ` (`Rs./Quintal`) is clear vs local `₹/મણ` (`20 kg` maund) — many Saurashtra/Gujarat farmers think in *mann* (20 kg) rather than *quintal* (100 kg) | **High** |
| Uncertainty & non-guarantee | Verify farmers understand range + `ભવિષ્યના ભાવની ગેરંટી નથી` without assuming a guaranteed profit | **Critical** |
| Mobile small-screen layout | Verify 8-tab navigation bar and Recharts tooltips on 360px Android screens over 3G/4G | **Medium** |
| Digital literacy | Test unassisted crop/mandi selection and transport/storage cost entry | **High** |

## 3. Known UX Risk Identified
- **Quintal vs Mann (20 kg) Unit Expectation**: Saurashtra/Gujarat farmers frequently quote vegetable prices in `₹ / 20 kg (મણ)`, whereas AGMARKNET reports `₹ / 100 kg (ક્વિન્ટલ)`. The UI displays `પ્રતિ ક્વિન્ટલ`, which should be highlighted during onboarding and evaluated for an optional `₹/મણ` toggle in post-pilot iterations.
