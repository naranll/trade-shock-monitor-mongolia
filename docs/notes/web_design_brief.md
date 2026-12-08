# Web design brief: Home view, steps 1 and 2

Sources: `docs/design/inspo/notes.md` and the owner's decisions of 2026-12-08. `notes.md` wins over `viz-style`, except for direct labels and model-card links.

## Grid (base 1440 x 900, one screen, no page scroll)

| Area | Normal | Right panel expanded |
|---|---|---|
| Row 1 | title bar, full width | same |
| Row 2, left | 19% (252-300 px): summary + ranked list | thin icon rail (44 px) |
| Row 2, centre | the rest (largest): aimag map | the rest, map shrinks to fit |
| Row 2, right | 26% (330-420 px): forecast | 60% |
| Row 3 | 236 px: events timeline | same |

1 px frame, 12 px gaps. The change animates `grid-template-columns` for 250 ms (none if the reader prefers reduced motion). Narrower: side panels 232 and 300 px below 1360 px; below 1260 px the map takes a full row and an expanded panel takes a full row too; below 760 px one column. Shorter than 900 px: the page scrolls.

## What each panel shows

- **Title bar:** name; "data as of"; SAMPLE DATA tag; view switch (Partners disabled, "not built yet").
- **Left:** for the shown series (national, or the selected aimag): latest monthly change, forecast change, months of data, last data month. Below: all 22 units ranked; each name is a button that selects it.
- **Map:** monthly change by unit, name and signed value on each; Ulaanbaatar has a pin, leader line and bold label. When narrow, only Ulaanbaatar is named.
- **Right, normal:** 36 months of actual price and a close-up of the forecast with its 80% range; backtest figures; "how this was made" and card link.
- **Right, expanded:** actual against backtest predictions with 80% range, plus the forecast close-up; national method table; H1-H5 table; table of all 22 units (on a phone without the forecast-change column); collapse button.
- **Bottom:** national price with the logged events. Hover or focus shows a note marked **proposed, awaiting review**. Does not change with the selection.

## Selection

Click a unit on the map (or its name in a list). Selected: white outline with a soft glow (the only glow on the page). Others: dimmed. Map zooms slightly towards it. A floating card shows name, latest price, monthly change, rank among 22, and unchanged months (share of the last 36; plus a flag if the latest month is unchanged). Left and right panels switch to the unit. A click on empty map, or any "National" button, resets.

## Colour: one colour, one meaning

| Meaning | Colour token | Second signal |
|---|---|---|
| Actual / history | `actual` (blue) | solid line, direct label |
| Forecast or prediction | `forecast` (amber) | backtest solid, forecast dashed with diamond; direct labels |
| Partners and trade | `trade` (teal) | reserved, not used on Home |
| Risk: disruption events and a **price rise** | `risk` (coral), map `mapRise` | ▲ and "+"; event names |
| A fall (no colour of its own) | `mapFall` (neutral grey) | ▼ and "−" |
| No change | `mapUnchanged` (slate) | "=" |

Selection, buttons and SAMPLE DATA are neutral. `notes.md` still says coral means "negative change"; the owner's decision replaces that line.

## Direct labels and card links

Lines and bands are labelled on the chart, not in a legend. A short key stays only for marks that repeat (unchanged months, marker confidence, map fills). Each chart has a link to a card.

## Tokens and honesty

Colours and the main spacing and type steps are in `web/src/theme/tokens.ts`; no hex elsewhere. Text at least 12 px, 4.5:1 or better.

Every number comes from a JSON file; the page formats and picks, it does not compute statistics. While `is_fixture` is not `false`, prices, forecasts, backtests and scores are invented. H1-H5 statuses are **not** invented: the sample leaves them empty and says so. Events and boundaries are real. "Unchanged" may mean carried forward. Timing is context, not cause.
