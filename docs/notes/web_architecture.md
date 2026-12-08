# How the website works (Home view, step 1)

Status: a prototype on **sample data**. Prices, changes, forecasts and scores are invented. Event dates and aimag boundaries are real. No model has been fitted.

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
| `src/web_data.py` | Builds the sample forecast, the events file and the map file. Same input, same output. |
| `src/web_contract.py` | `check_payload` lists every way a forecast file breaks the contract. The real export should reuse it. |
| `scripts/build_web_data.py` | Writes the three files into `web/public/data/`. |
| `tests/test_web_data.py` | Files match their sources; a broken payload is caught; no price table is read. |
| `src/lookups/aimag_geo_code.csv` | NSO unit name to `geo_code`. A test compares it with the price table (names and codes only). |
| `src/lookups/event_public_text_proposed.csv` | **For your approval.** Reader-facing text for each event. |

The map also relies on `src/lookups/aimag_polygon_proposed.csv`, which you have not approved yet.

## Web files (`web/`)

| File | What it does |
|---|---|
| `index.html`, `src/main.tsx` | Start React and put the design tokens on the page. |
| `src/App.tsx` | Loads the data once, shows loading or error text, places the panels. |
| `src/data/types.ts` | The shape of the JSON, in TypeScript. |
| `src/data/load.ts` | Fetches the three files; stops with a message if units and map disagree. The data file names are here. |
| `src/data/format.ts` | Number to text: signs, arrows, percentages, dates. |
| `src/theme/tokens.ts` | Every colour, space and type size. The only file with hex values. |
| `src/theme/layout.ts` | Layout choices that are not data: months shown, label positions. |
| `src/theme/global.css` | The grid and the breakpoints. |
| `src/components/EChart.tsx` | The only code that talks to ECharts: create, resize, remove. |
| `src/components/TitleBar.tsx` | Name, "data as of", SAMPLE DATA tag, view switch. |
| `src/components/SummaryPanel.tsx` | National figures and the ranked list. |
| `src/components/AimagMap.tsx` | The map: fill by monthly change, labels, key. |
| `src/components/ForecastPanel.tsx` | History, close-up of the forecast with its 80% band, track record. |
| `src/components/TimelinePanel.tsx` | Events as HTML lanes over an ECharts price line on one time axis. |
| `scripts/screenshot.mjs` | Builds, serves, screenshots five sizes into `docs/design/screenshots/`, reports overflow and console errors. |

## Follow one number

The "9,984" in the right panel (an invented value):

1. `_sample_forecast` in `src/web_data.py` computes it from the invented history.
2. `check_payload` confirms `lo80 <= price <= hi80`.
3. It is stored at `series[id="national"].forecast.price_mnt`.
4. `load.ts` picks the national series.
5. `ForecastPanel.tsx` prints it through `price()` and plots it as the amber diamond.

With the real export, step 1 becomes the model run and the trail continues back to `data/clean/nso_prices_monthly.parquet`.

## What the page still derives itself

Chosen or counted from values already in the file, not new statistics: the largest rise and fall in the map key, the rise and fall counts read to screen readers, the "unchanged month" markers, and the words "includes zero" from the two ends of `ci95`. "95% interval" is typed in because the field is named `ci95`.

## Proposed changes to the contract (`docs/slice1_plan.md` was not edited)

| Field | Why |
|---|---|
| `metadata.is_fixture` (bool) | Drives the SAMPLE DATA tag. The tag shows unless the value is exactly `false`. |
| `series[].name_en` | The contract has Mongolian names only. |
| `series[].summary`: `n_months`, `first_month`, `last_month`, `change_1m_pct`, `forecast_change_pct`, `change_rank` | The page needs these and should not compute them. |
| `series[].backtest.predictions[]`: `month`, `price_mnt`, `lo80`, `hi80` | Needed in step 2 to draw the backtest. Not added yet. |
| `evaluation.hypotheses[]`: `id`, `status` | Needed in step 2 for the H1-H5 table. Not added yet. |
| Two more files: `events.v1.json`, `mn_adm1.v1.json` | The plan says one file. Events and boundaries are reference data, not model output. |

Points the contract leaves open, as implemented: `schema_version` is the text `"1"`; the best baseline has `null` skill and `ci95` against itself; `data_vintage[].sha256` may be `null` only in a sample file. The export writes to `models/out/web/`, so it will also have to copy the file into `web/public/data/`.

## Skill and requirement conflicts (notes.md followed until you decide)

| # | Topic | `viz-style` | `notes.md` |
|---|---|---|---|
| 1 | Background | `#050B16` | `#070815` to `#071029` |
| 2 | Panels | translucent "glass" | flat, solid `#0f1b37` |
| 3 | Accent | cyan `#4FD1FF` | blue `#376fae` / `#3e7da9` (built: `#4a8fd6`, brighter for contrast) |
| 4 | Palette | one accent, risk red, one muted | four meanings: blue, amber, teal, coral |
| 5 | Risk colour | red, only for risk | coral, for risk, events and negative change |
| 6 | Glow | on the most important element | only on the selected item (so none yet) |
| 7 | Home layout | full-screen map, small glimpse, one button | three columns, bottom panel, view switch |
| 8 | Density | almost empty first draft, no paragraphs | not over-minimal; notes on hover |
| 9 | Legends | direct labels where possible | a legend for backtest and forecast |
| 10 | Chart types | ring gauges, gradient lines, arcs, columns | no glow gradients or rings; thin partner lines |
| 11 | Libraries | MapLibre, deck.gl, framer-motion | CSS grid transition; your spec says ECharts |
| 12 | Reference folder | `design/refs/` (empty) | `docs/design/inspo/` |

Not met from `viz-style`: each chart should link to its model card. Only the forecast panel has "How this was made", as text, because no forecast card exists yet.

## Run it

```powershell
py -I scripts/build_web_data.py      # only if a source or builder changed
cd web
npm ci
npx playwright install chromium      # once, for screenshots
npm run dev                          # local page
npm run build                        # type check and static build
npm run screenshot
```

## Known limits

- The JavaScript bundle is about 819 kB (271 kB compressed), mostly ECharts, and Vite warns about it.
- Chart values other than the headline ones are reachable only by mouse hover. Step 2's tables should fix this.
- Rise and fall map fills have the same lightness. The arrows and signs carry the direction.
- Keyboard, screen reader and 200% zoom behaviour were checked by reading code, not tried.
- The map boundaries are ODbL licensed (share-alike). Read the terms before publishing.
