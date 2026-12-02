# Color Tokens

All UI tokens are defined in `frontend/src/app/globals.css` and `frontend/tailwind.config.ts`.

| Role | Token | Hex Value | Usage |
|---|---|---|---|
| Main Background | `--color-bg-primary` | `#FFFFFF` | Primary canvas, tables, dialogs |
| Secondary Surface | `--color-bg-secondary` | `#F7F9F6` | Desktop sidebar, summary strips, neutral alerts |
| Warm Highlight | `--color-bg-warm` | `#F5F2E9` | Editorial advisory/warm surface accents |
| Primary Text | `--color-text-primary` | `#17231C` | Headings, prices, table figures |
| Secondary Text | `--color-text-secondary` | `#69756D` | Labels, metadata, chart axes, notes |
| Primary Action Green | `--color-primary` | `#237A4B` | Primary CTAs, active tabs, forecast curves |
| Dark Hover Green | `--color-primary-dark` | `#175C38` | Button hover states, active nav labels |
| Light Green Tint | `--color-primary-light` | `#EAF4ED` | Active nav background, recommendation tint, interval gradient |
| Positive Semantic | `--color-positive` | `#238653` | Upward movements, net gains |
| Negative Semantic | `--color-negative` | `#C64C45` | Downward movements, transport/spoilage deductions |
| Warning Semantic | `--color-warning` | `#B77B24` | Uncertainty notices, medium severity anomalies |
| Hairline Divider | `--color-divider` | `#E8ECE8` | Section dividers, table rules, control borders |

## Contrast Compliance

- `#17231C` on `#FFFFFF` exceeds 15:1 contrast.
- `#69756D` on `#FFFFFF` maintains > 4.6:1 contrast for readable secondary text.
- `#FFFFFF` on `#237A4B` exceeds 5.1:1 contrast for primary buttons and active toggles.

