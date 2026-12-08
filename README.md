# Mongolia Trade Shock Monitor

A static dashboard about food prices in Mongolia. A Data Mining course project.

The aim is to show how exposed Mongolia's trade and food supply are to shocks. **That part is not built.** What the page shows today is monthly bone-in mutton prices by aimag, one national forecast, and a timeline of logged events.

**Status:** a first page exists, for bone-in mutton only. The forecast on it is labelled exploratory.

The forecast for November 2026 is a one-month pre-committed forecast, committed on 2026-12-08, after November had ended but before the official monthly figure was known to the project. It is not a blind test, because weekly November prices were available at freeze time. One month is an anecdote ([docs/notes/forecast_freeze.md](docs/notes/forecast_freeze.md)).

The FAO meat index is **not** part of the forecast. The one test of it so far (H5, a negative control) detected no gain, and it is weak evidence.

## Run it locally

The page needs only what is in this repository: no source files and no Python. You need Node.js 20.19 or later in the 20 line, or 22.12 or later.

```powershell
cd web
npm ci            # the exact versions of package-lock.json
npm run dev       # a development server; it prints the address
```

To see what would be published:

```powershell
npm run build     # type check, then static files in web/dist/
npm run preview   # serves web/dist/; it prints the address
```

Open the page through one of these servers. Opening `web/dist/index.html` straight from disk does not work, because a browser will not load the data files that way.

Checks:

```powershell
npm run typecheck
npx playwright install chromium   # once
npm run check:ui                  # drives the built page in a browser; saves screenshots of the views it visits
npm run screenshot                # the plain page at five sizes; both write into docs/design/screenshots/
```

Publishing is prepared but not done: static files, a Cloudflare Pages recipe and a GitHub Pages workflow that is switched off. See [docs/notes/deployment.md](docs/notes/deployment.md).

## Rebuild the data

You do **not** need this to run the page: the files it reads are in `web/public/`. This section rebuilds them from the sources.

The source files are **not** in this repository. Without them you can still run the Python tests: those that need data are skipped and say why.

Everything below is run from the repository root, on Windows with Python 3.12 and the `py` launcher.

### 1. Install the pinned packages

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
py -I -m pip install -r requirements.txt
```

### 2. Put the source files in `data/raw/`

Treat this folder as read-only: no script edits a file in it.

| folder in `data/raw/` | what it holds | source | needed for |
| --- | --- | --- | --- |
| `gaali-extracts/` | 32 annual trade extracts (`.xlsx`), 2016-2026 | https://gaali.mn/statistic | four trade tables |
| `statics-center/` | 13 NSO tables: average prices, key goods exports and imports, weather, livestock | https://www.1212.mn | price and monthly trade tables, station list |
| `data-mn/` | 3 weekly price CSVs by aimag (mutton, beef, flour) | https://data.mn | price cross-check (step 3b) |
| `fx/` | `currency-rate-USD_2010.xlsx`, `currency-rate-CNY.xlsx` (daily); `currency-rate-USD.xlsx` (cross-check in the tests) | https://mongolbank.mn/en/p/exchange-rates | exchange rate table |
| `geoboundaries/` | geoBoundaries ADM1 files for Mongolia | https://www.geoboundaries.org | aimag polygons |
| `fao/` | `ffpi-data-2026-12.xlsx`, `food_price_indices_data.csv`, `food_price_index_nominal_real.xlsx` | https://www.fao.org/worldfoodsituation/foodpricesindex/en/ | FAO price index table |
| `2016/` ... `2026/` | cumulative monthly customs reports | https://gaali.mn/statistic | no clean table yet; checked by the file fingerprint test |

Licence terms, as far as they have been checked, are in [docs/data_sources.md](docs/data_sources.md).

### 3. Build, in this order

```powershell
# a. every table in data/clean/, the polygon copy and the proposed lookups
py -I scripts/s3_build_clean.py

# b. an older price table that one test compares against
py -I scripts/s2_nso_price_panel.py
```

Step a rewrites the parquet tables and `src/lookups/station_aimag_proposed.csv`. It does **not** overwrite `data/clean/partner_dim.csv` if that file exists, and it never writes the approved `data/reference/aimag_polygon.csv`.

### 4. Write the website's files

```powershell
py -I scripts/build_web_data.py
```

It writes `web/public/data/` and copies the cards into `web/public/cards/`. The forecast and the H5 results are **read** from the committed files in `models/out/`; nothing is refitted. It stops, and writes nothing, if:

- the price table is not byte for byte the one the frozen forecast used (a newer NSO release, or perhaps other library versions: this has not been tried on a second machine);
- a result file in `models/out/` is uncommitted or has changed since the forecast was frozen;
- the clone is shallow (fetch the full history), or a file would break the contract in [docs/json_contract.md](docs/json_contract.md).

The map file is written only if `data/raw/geoboundaries/` is present. The update date of the price source is read from `data/raw/statics-center/`. Each run stamps a new build time, so Git will show a change even when no number moved.

### 5. Check

```powershell
py -I -m pytest tests -q -rs
```

With all the source files and the build steps, no test should be skipped or fail. `-rs` lists the reason for every skip: **a run with skips has not checked those things**.

## Data sources and licences

"To check" means the terms have not been read. Nothing here claims a right to reuse those data. The wording found so far, quoted, is in [docs/data_sources.md](docs/data_sources.md).

| source | used for | licence or terms |
| --- | --- | --- |
| [National Statistics Office of Mongolia](https://www.1212.mn) (NSO) | monthly prices on the page; the national series is their median | **to check** (the workbooks state source and update date only) |
| [Bank of Mongolia](https://mongolbank.mn/en/p/exchange-rates) | exchange rate, an input of the forecast | **to check**; the file does not state the rate type |
| [FAO Food Price Index](https://www.fao.org/worldfoodsituation/foodpricesindex/en/) | the H5 test only, not the forecast | CC BY 4.0, as stated in the downloaded workbook; the FAO Statistical Database Terms of Use it refers to have not been read |
| [geoBoundaries](https://www.geoboundaries.org) ADM1, Mongolia | the aimag map (coordinates rounded to 3 decimals) | from its metadata file: Open Data Commons Open Database License 1.0; boundary sources OpenStreetMap, Wambacher. Cite "Administrative boundaries courtesy of geoBoundaries.org". The licence has a share-alike clause: read it before publishing |
| [data.mn](https://data.mn) | weekly aimag prices, a cross-check of the cleaning; nothing on the page is computed from them | **to check** |
| [gaali.mn](https://gaali.mn/statistic) customs statistics | not on the page; partner names and some values or shares derived from them are in `data/clean/partner_dim.csv` and `docs/notes/partners_view_blocked.md` | **to check** |

The timeline's dates, confidence levels and sources come from `data/reference/events_log.csv`. The wording shown comes from `src/lookups/event_public_text_proposed.csv` and is still proposed.

## What may stop you getting the same result

- **The exact download steps were not recorded.** The table above says where each source is, not which buttons or filters produce each file.
- **Sources change.** The statistics offices and FAO add months and revise old ones. Many tests expect exact row counts, date ranges and totals, so a newer download is likely to fail them.
- **A fingerprint test** compares each file listed in `data/interim/raw_sha256_session3_before.csv` byte for byte. It fails if a listed file is missing or different.
- The install step assumes a clean machine; it has not been tried on one.

## Where to look next

- [docs/data_dictionary.md](docs/data_dictionary.md): every table, column and known problem
- [docs/data_audit.md](docs/data_audit.md): what has been checked
- [docs/script_guide.md](docs/script_guide.md): what each script and function does, in plain words
- `notebooks/`: the main cleaning steps with checks
