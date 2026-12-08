# How the website works (Home view, steps 1 and 2)

Status: a prototype on **sample data**. Prices, changes, forecasts, backtests and scores are invented. Event dates and aimag boundaries are real. The page reads no result of a fitted model.

## The idea in four sentences

Python writes small JSON files. The website is a set of static files that fetches them and draws them. There is no server code and no database. The page formats numbers; it does not compute statistics, so every statistic can be tested in Python.

## The flow

```text
src/lookups/*.csv ─┐
events_log.csv ────┼─> src/web_data.py ──> src/web_contract.py (refuses a bad file)
geoBoundaries ─────┘            │
                     scripts/build_web_data.py
                                │ writes
                     web/public/data/*.json
                                │ fetch()
                     web/src/data/load.ts ──> App.tsx ──> panels ──> EChart.tsx ──> SVG
```

## Python files

| File | What it does |
|---|---|
| `src/web_data.py` | Builds the sample forecast and its walk-forward backtest, the events file and the map file. Same input, same output. |
| `src/web_contract.py` | `check_payload` lists every way a forecast file breaks the contract. The real export should reuse it. |
| `scripts/build_web_data.py` | Writes the three files into `web/public/data/` and copies the card into `web/public/cards/`. |
| `tests/test_web_data.py` | Files match their sources; a broken payload is caught; no price table is read; a backtest prediction does not change when later months change. |
| `tests/test_aimag_polygon.py` | Your condition for approving the aimag mapping. |
| `src/lookups/aimag_geo_code.csv` | NSO unit name to `geo_code`. A test compares it with the price table (names and codes only). |
| `src/lookups/event_public_text_proposed.csv` | **For your approval.** Reader-facing text for each event. |

The map also relies on `data/reference/aimag_polygon.csv`, which you approved on condition that `tests/test_aimag_polygon.py` passes.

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
| `src/components/TitleBar.tsx` | Name, "data as of", SAMPLE DATA tag, view switch. |
| `src/components/SummaryPanel.tsx` | Figures of the shown series and the ranked list (each name selects); the icon rail when expanded. |
| `src/components/AimagMap.tsx` | The map: fill, labels, key, selection, outline, dimming, zoom. |
| `src/components/MapCard.tsx` | The floating card of the selected unit. |
| `src/components/ForecastPanel.tsx` | The right panel in both sizes. |
| `src/components/forecastOption.ts` | The price chart: history or backtest, plus the forecast close-up. |
| `src/components/DetailTables.tsx` | Method scores, H1-H5, all units. |
| `src/components/Change.tsx`, `CardLink.tsx` | An arrow with its percentage; a link to a card. |
| `src/components/TimelinePanel.tsx` | Events as HTML lanes over an ECharts price line on one time axis. |
| `scripts/screenshot.mjs` | Default view at five sizes; reports overflow and console errors. |
| `scripts/interactions.mjs` | Clicks through selection and expand/collapse in a browser and checks the results (79 checks). |

## How selection works

1. A click arrives from ECharts: on a polygon (the region name is the unit code), on a label or pin (the unit is attached to the point), or on empty space.
2. `App.tsx` stores the code, or `null` for national.
3. Every panel is drawn again from that one value. `shown` is the selected unit's series, or the national one.

Nothing is fetched or computed on a click: all 23 series are already in the file.

## Follow one number

The "9,984" in the right panel, national view (an invented value):

1. `_sample_forecast` in `src/web_data.py` computes it from the invented history.
2. `check_payload` confirms `lo80 <= price <= hi80`.
3. It is stored at `series[id="national"].forecast.price_mnt`.
4. `load.ts` picks the national series.
5. `ForecastPanel.tsx` prints it through `price()` and plots it as the amber diamond.

With the real export, step 1 becomes the model run and the trail continues back to `data/clean/nso_prices_monthly.parquet`.

## What the page still derives itself

Chosen or counted from values already in the file, not new statistics: the largest rise and fall in the map key, the rise and fall counts read to screen readers, the "unchanged month" markers, the number of units tied on a rank, and the words "includes zero" from the two ends of `ci95`. "95% interval" is typed in because the field is named `ci95`.

## Proposed changes to the contract (`docs/slice1_plan.md` was not edited)

| Field | Why |
|---|---|
| `metadata.is_fixture` (bool) | Drives the SAMPLE DATA tag. The tag shows unless the value is exactly `false`. |
| `series[].name_en` | The contract has Mongolian names only. |
| `series[].summary`: `n_months`, `first_month`, `last_month`, `latest_price_mnt`, `change_1m_pct`, `forecast_change_pct`, `change_rank` | The page needs these and should not compute them. |
| `series[].backtest.predictions[]`: `month`, `price_mnt`, `lo80`, `hi80` | Draws the backtest. Without it the page shows a placeholder. The check recomputes the four backtest figures from it. |
| `evaluation.hypotheses[]`: `id`, `good`, `role`, `status` | The H1-H5 table. The sample leaves `status` empty: it invents no outcome. |
| `metadata.model_card`, and `card` in the two reference files | Where each chart's "how this was made" link goes. |
| `text_status` in the events file | `"proposed"` until you approve the wording; the page says so on every note. |
| Two more files: `events.v1.json`, `mn_adm1.v1.json` | The plan says one file. Events and boundaries are reference data, not model output. |

Points the contract leaves open, as implemented: `schema_version` is the text `"1"`; the best baseline has `null` skill and `ci95` against itself; `data_vintage[].sha256` may be `null` only in a sample file. The export writes to `models/out/web/`, so it will also have to copy the file into `web/public/data/`.

**Settle before the export's step B is written:**
- `models/export.py` names the regression `m0`; the web contract and the page expect `M0`. One of them has to change.
- The page cannot draw without the proposed `summary`, `name_en` and `is_fixture` fields. Either step B writes them or the page must be changed.

## Skill and requirement conflicts (decided 2026-12-08)

Your decision: `notes.md` wins over `viz-style`, except for direct labels and model-card links.

| Topic | `viz-style` | `notes.md` | Built |
|---|---|---|---|
| Legends | direct labels where possible | a legend for backtest and forecast | **direct labels** (`viz-style`) |
| Card links | each chart links to its model card | not mentioned | **a link on map, forecast and timeline** (`viz-style`) |
| Background, panels, accent | `#050B16`, glass, cyan | `#070815`-`#071029`, flat, blue | `notes.md` |
| Palette and risk colour | accent, risk red, one muted | four meanings, coral for risk | `notes.md`; coral = a price rise (your decision) |
| Glow | on the most important element | only on the selected item | `notes.md` |
| Layout and density | full-screen map, almost empty | three columns and a bottom panel | `notes.md` |
| Chart types and libraries | rings, arcs, MapLibre, deck.gl | none of these; ECharts | `notes.md` |
| Reference folder | `design/refs/` (empty) | `docs/design/inspo/` | `notes.md` |

Still open:
- `notes.md` line 61 still says coral means "negative change". Your decision replaces it; the file was not edited.
- The card links go to the data-flow card. No forecast model card exists for sample data, and the page says so.

## Run it

```powershell
py -I scripts/build_web_data.py      # only if a source or builder changed
cd web
npm ci
npx playwright install chromium      # once, for screenshots
npm run dev                          # local page
npm run build                        # type check and static build
npm run screenshot
npm run check:ui                     # selection and expand/collapse
```

## Known limits

- The JavaScript bundle is about 830 kB (275 kB compressed), mostly ECharts, and Vite warns about it.
- The forecast file is now about 370 kB, mostly backtest predictions.
- The map itself cannot be used from the keyboard. The names in the ranked list and the unit table do the same job.
- Names in the ranked list are about 15 px tall: 22 of them must fit in one column.
- The selection card covers part of the map. Everything under it is also in the ranked list.
- No unit is flagged for "too many unchanged months": the card shows the share, because no threshold has been set.
- At 1280 px, expanded, the unit table is below the method tables in one scrolling area.
- On a phone the unit table drops the forecast-change column.
- Rise and fall map fills differ mainly in hue. The arrows and signs carry the direction.
- Screen reader and 200% zoom behaviour were not tried.
- The map boundaries are ODbL licensed (share-alike). Read the terms before publishing.
