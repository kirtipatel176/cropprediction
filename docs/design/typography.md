# Typography & Numeric Formatting

## Font Family Stack

- **Latin & Numerals**: `Inter`, `-apple-system`, `BlinkMacSystemFont`, `Segoe UI`, `sans-serif`
- **Gujarati**: `Noto Sans Gujarati`, `Kohinoor Gujarati`, `Shruti`
- **Devanagari (Hindi)**: `Noto Sans Devanagari`, `Kohinoor Devanagari`

Google Fonts network fetching is intentionally omitted so production builds remain 100% deterministic in offline or air-gapped environments.

## Type Scale

| Role | Size | Weight | Notes |
|---|---|---|---|
| Hero Price (`PriceDisplay size="xl"`) | `32px` mobile / `40px` desktop | `600` | `tabular-nums`, tight tracking |
| Page Title (`PageHeader`) | `24px` mobile / `32px` desktop | `600` | Tight leading for clean mobile density |
| Section Heading (`h2`) | `18px` | `600` | Separated by `border-b border-[#E8ECE8]` |
| Body / Form Labels | `14px–15px` | `400–500` | `20px–22px` line height for Gujarati & English |
| Metadata & Axes | `11px–13px` | `400–500` | `tabular-nums` for dates and ₹ values |

## Currency & Percentage Formatting

- Indian rupee formatting via `formatINR` (`₹1,950`, `₹50,250`) using `en-IN` grouping.
- Directional changes via `formatPct` (`+5.2%`, `-2.1%`).

