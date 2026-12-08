# Mongolia Trade Shock Monitor

A planned static dashboard on how exposed Mongolia's trade and food supply are to shocks. A Data Mining course project.

**Status:** data cleaning. There are no models and no website yet.

## How to reproduce

The source files are **not** in this repository. Without them you can still run the tests: those that need data are skipped and say why.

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

### 4. Check

```powershell
py -I -m pytest tests -q -rs
```

With all the source files and both build steps, no test should be skipped or fail. `-rs` lists the reason for every skip: **a run with skips has not checked those things**.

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
