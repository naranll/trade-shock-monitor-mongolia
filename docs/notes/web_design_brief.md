# Web design brief: Home view, step 1

Source of truth: `docs/design/inspo/notes.md`. No interactions in this step (hover tooltips only).

## Grid (base 1440 x 900, one screen, no page scroll)

| Area | Size | Panel |
|---|---|---|
| Outer frame | 1 px border, 12 px inside | everything |
| Row 1 | 48 px or more | title bar, full width |
| Row 2, left | 19% (min 252, max 300 px) | national summary + ranked list |
| Row 2, centre | the rest (largest) | aimag map |
| Row 2, right | 26% (min 330, max 420 px) | forecast chart + evaluation |
| Row 3 | 236 px, full width | events timeline over national price |

Gaps 12 px. On a screen shorter than 900 px the page scrolls rather than clipping a panel. Side panels narrow to 232 and 300 px below 1360 px wide; below 1260 px the map takes a full row with the side panels under it; below 760 px one column, order title, map, summary, forecast, timeline. The map must name every unit down to 760 px.

## What each panel shows

- **Title bar:** project name; "data as of YYYY-MM"; SAMPLE DATA tag; view switch (Home active, Partners disabled and labelled "not built yet"). Nothing else.
- **Left:** latest national median change (month on month), forecast change, months of data, last data month. Below: all 22 units ranked by latest change, with sign, value and an "unchanged" mark.
- **Centre:** 22 units filled by latest month-on-month mutton price change; each labelled with name and signed value. Small units, Ulaanbaatar first, get a pin or leader line and an outside label. Scale key and boundary attribution under the map.
- **Right:** last 36 months of national median price (actual); beside it, on the same price scale, a close-up of the last 3 months and the forecast month (dashed line, 80% band); legend. Evaluation: method used and why, test months, 80% coverage, mean width, skill against last value, M0 skill with its interval. "How this was made".
- **Bottom:** national median price from one year before the first event, with the four events in lanes above it. Start and end markers: solid = High confidence, hollow = anything lower. Hover or focus shows a short public note (`src/lookups/event_public_text_proposed.csv`, to be approved), not the log's working notes. A dashed span means a date is not known to the day. Caption: timing is context, not cause.

## Colour: one colour, one meaning

| Meaning | Colour | Second signal (never colour alone) |
|---|---|---|
| Actual / history, nothing else | blue `#4a8fd6` | solid line |
| Forecast | amber `#f2b84b` (from notes.md) | dashed line, diamond, legend word |
| Teal: partners and trade | `#2fbfa5`, **reserved, not used on Home** | |
| Risk / disruption / negative change | coral `#f2706a` (map fill `#a8454a`) | ▼ and "−"; event markers and names |
| A rise (not a meaning: notes.md gives it no colour) | neutral grey `#5f6878` | ▲ and "+" |
| No change (not a meaning) | slate `#2c3654` | "=" |

SAMPLE DATA, selection and buttons are neutral (white on border), so they borrow no meaning.

Validator (dataviz, dark, panel surface): colour-blind separation, normal-vision floor and 3:1 contrast pass; the lightness-band check fails because of the amber value that notes.md fixes. Kept.

## Tokens (all in `web/src/theme/tokens.ts`; no hex anywhere else)

- **Surfaces:** page `#070d1f`; panel `#0f1b37`; raised `#16264a`; border `#1e3562`; strong border `#4a66a0`.
- **Text:** primary `#e8eefb` (14.7:1), secondary `#b4c2e0` (9.5:1), muted `#8fa1c7` (6.6:1).
- **Spacing:** 4, 8, 12, 16, 24 px. **Radius:** 4 px.
- **Type:** Segoe UI, then system sans (no web font, no external request). Tabular numerals everywhere. Sizes 12 (minimum), 13, 15, 20, 26 px. Panel titles 13 px, semibold, sentence case.
- **Marks:** lines 2 px; point markers at least 8 px where they carry meaning; grid lines faint, horizontal only. No glow (nothing is selected yet), no gradients, no shadows.

## Honesty rules on screen

- Every number comes from a JSON file. The app formats; it does not compute statistics.
- All prices, changes, forecasts and scores are invented while `is_fixture` is not `false`. Events and boundaries are real. The timeline says both, because real events over made-up prices could be read as a finding.
- An unchanged price is "unchanged, may be carried forward", not "no price movement".
