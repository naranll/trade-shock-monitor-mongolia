# How the website works (Home view)

Status: a prototype on **real data**. Prices come from the clean NSO table, the forecast from the frozen file, scores from the H5 run. Only the national median has a forecast.

## The idea in four sentences

Python writes small JSON files. The website is a set of static files that fetches them and draws them. There is no server code and no database. The page formats numbers; it does not compute statistics, so every statistic can be tested in Python.

## The flow

```text
data/clean/nso_prices_monthly ─┐
models/out/forecasts, h5 ──────┴─> src/web_export.py ─┐
events_log.csv, geoBoundaries ───> src/web_data.py ───┼─> src/web_contract.py (refuses a bad file)
                                                      │
                                          scripts/build_web_data.py
                                                      │ writes
                                          web/public/data/*.json
                                                      │ fetch()
                     web/src/data/load.ts ──> App.tsx ──> panels ──> EChart.tsx ──> SVG
```

## Python files

| File | What it does |
|---|---|
| `src/web_export.py` | The forecast file. Copies from the result files and the price table; refuses if they do not belong together. Fits nothing. |
| `src/web_data.py` | The unit table, the events file and the map file. |
| `src/web_contract.py` | Lists every way a file breaks `docs/json_contract.md`. |
| `scripts/build_web_data.py` | Builds and checks everything, then writes `web/public/data/` and copies the two cards. |
| `tests/test_web_export.py` | Every number in the forecast file against its source; refusals; a broken file is caught. |
| `tests/test_web_data.py` | Events, map and unit codes against their sources. |
| `tests/test_aimag_polygon.py` | Your condition for approving the aimag mapping. |
| `src/lookups/aimag_geo_code.csv` | NSO unit name to `geo_code`. A test compares it with the price table. |
| `src/lookups/event_public_text_proposed.csv` | **For your approval.** Reader-facing text for each event. |

**The export refuses** if the frozen file or an H5 output is uncommitted or has changed since the forecast was frozen, if `summary.json` is not the file whose hash the frozen forecast recorded or no longer says what it copied from it, if the price table is not the one both used, or if `predictions.csv` does not give the prices' changes and the summary's MSE, MAE, coverage and width. So when NSO publishes November and the table is rebuilt, the export stops until you decide how to show the scored month.

Not as the slice plan says: the plan puts this step in `models/export.py` writing to `models/out/web/`. You asked for `models/` to stay untouched, so it is in `src/` and writes to `web/public/data/` only.

## Web files (`web/`)

| File | What it does |
|---|---|
| `index.html`, `src/main.tsx` | Start React and put the design tokens on the page. |
| `src/App.tsx` | Loads the data once, places the panels, and holds the two pieces of state: the selected unit and whether the right panel is expanded. |
| `src/data/types.ts` | The shape of the JSON, in TypeScript. |
| `src/data/load.ts` | Fetches the three files; stops with a message if units and map disagree. The data file names are here. |
| `src/data/format.ts` | Number to text: signs, arrows, percentages, dates. |
| `src/theme/tokens.ts` | Every colour, space and type size. The only file with hex values. |
| `src/theme/layout.ts` | Layout choices that are not data: months shown, label positions. |
| `src/theme/global.css` | The grid and the breakpoints. |
| `src/components/EChart.tsx` | The only code that talks to ECharts: create, resize, report clicks, remove. |
| `src/components/TitleBar.tsx` | Name, "data as of", view switch; a SAMPLE DATA tag if the file says it is a fixture. |
| `src/components/SummaryPanel.tsx` | Figures of the shown series and the ranked list (each name selects); the icon rail when expanded. |
| `src/components/AimagMap.tsx` | The map: fill, labels, key, selection, outline, dimming, zoom. |
| `src/components/MapCard.tsx` | The floating card of the selected unit. |
| `src/components/ForecastPanel.tsx` | The right panel in both sizes: national forecast, or a unit's price history. |
| `src/components/forecastOption.ts` | The price chart: history or backtest, plus the forecast close-up on its own price scale. |
| `src/components/DetailTables.tsx` | Target month by method, method scores, H1-H5, all units. |
| `src/components/Change.tsx`, `CardLink.tsx` | An arrow with its percentage; a link to a card. |
| `src/components/TimelinePanel.tsx` | Events as HTML lanes over an ECharts price line on one time axis. |
| `scripts/screenshot.mjs` | Default view at five sizes; reports overflow and console errors. |
| `scripts/interactions.mjs` | Clicks through selection and expand/collapse in a browser and checks the results (167 checks). |

## How selection works

1. A click arrives from ECharts: on a polygon (the region name is the unit code), on a label or pin (the unit is attached to the point), or on empty space.
2. `App.tsx` stores the code, or `null` for national.
3. Every panel is drawn again from that one value. `shown` is the selected unit's series, or the national one.

Nothing is fetched or computed on a click: all 23 series are already in the file.

## Follow one number

The "20,803" in the right panel:

1. `scripts/freeze_forecast.py` computed the log change -0.0138 and wrote it once to `models/out/forecasts/mutton_national_2026-11.json`.
2. `national_forecast` in `src/web_export.py` multiplies the October price, 21,092.5, by exp(-0.0138) and refuses if the result is not the MNT figure in the frozen file.
3. It is stored at `series[id="national"].forecast.price_mnt`; `check_payload` repeats the multiplication.
4. `load.ts` picks the national series; `ForecastPanel.tsx` prints it through `price()` and plots it as the amber diamond.

The October price itself is the median of 22 rows of `data/clean/nso_prices_monthly.parquet`, which come from the NSO workbook named in each row.

## What the page still derives itself

Chosen or counted from values already in the file, not new statistics: the largest rise and fall in the map key, the rise and fall counts read to screen readers, the "unchanged month" markers and the number of units tied on a rank. "H5" is picked by its id.

## What could not be filled from real data

| Field | Why | What the page does |
|---|---|---|
| Forecast, backtest and forecast change of a unit | The aimag forecast (part 3) is not built | Says "no forecast" and shows history |
| `source_updated` of FX and FAO | No file the export reads states it | Left out |
| `source_file` of FX and FAO | The frozen file names the clean tables, not the original files | The clean table name is stored; not shown |
| `skill_vs_last_value` | It has no bootstrap interval | `null`; not shown |
| Skill and interval of last value and AR(1) | H5 compared M0 and M1 with the best baseline only | A dash, "not computed" |
| H1-H4 results | Not run | "not run" |
| A score for 2026-11 | The official monthly figure is not in the project | "not scored yet" |
| The commit of the export code | It cannot name its own commit | `code_commit` is the forecast's |

## Skill and requirement conflicts (decided 2026-12-08)

Your decision: `notes.md` wins over `viz-style`, except for direct labels and model-card links.

| Topic | `viz-style` | `notes.md` | Built |
|---|---|---|---|
| Legends | direct labels where possible | a legend for backtest and forecast | **direct labels** (`viz-style`) |
| Card links | each chart links to its model card | not mentioned | **a link on map, forecast and timeline** (`viz-style`) |
| Background, panels, accent | `#050B16`, glass, cyan | `#070815`-`#071029`, flat, blue | `notes.md` |
| Palette and risk colour | accent, risk red, one muted | four meanings, coral for stress | `notes.md`; coral = a price rise or a disruption event |
| Glow | on the most important element | only on the selected item | `notes.md` |
| Layout and density | full-screen map, almost empty | three columns and a bottom panel | `notes.md` |
| Chart types and libraries | rings, arcs, MapLibre, deck.gl | none of these; ECharts | `notes.md` |
| Reference folder | `design/refs/` (empty) | `docs/design/inspo/` | `notes.md` |

## Run it

```powershell
py -I scripts/build_web_data.py      # only if a source or builder changed
cd web
npm ci
npx playwright install chromium      # once, for screenshots
npm run dev                          # local page
npm run build                        # type check and static build
npm run screenshot
npm run check:ui                     # selection, expand/collapse, values and wording
```

## Known limits

- The JavaScript bundle is about 830 kB (275 kB compressed), mostly ECharts, and Vite warns about it.
- The forecast close-up has its own price scale, so heights cannot be compared with the history beside it. It says so.
- Between 760 and 1359 px wide the page is taller than before and scrolls on short screens.
- The map itself cannot be used from the keyboard. The names in the ranked list and the unit table do the same job.
- Names in the ranked list are about 15 px tall: 22 of them must fit in one column.
- The selection card covers part of the map. Everything under it is also in the ranked list.
- No unit is flagged for "too many unchanged months": the card shows the share, and flags only an unchanged latest month.
- Expanded, the H5 reading and the lower tables need scrolling inside the panel.
- Rise and fall map fills differ mainly in hue. The arrows and signs carry the direction.
- Screen reader and 200% zoom behaviour were not tried.
- The map boundaries are ODbL licensed (share-alike), and the NSO price terms are unchecked. Read both before publishing.
