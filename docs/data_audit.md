# Data audit

One line per check. Filled from the session 1-3 reports (`docs/inventory_report.md`, `docs/session2_report.md`, `docs/session3_report.md`). Blank = not checked.

## Checks
| # | Check | Result | Date |
| --- | --- | --- | --- |
| 1 | gaali.mn: can a single month be selected? Earliest year available? | The files we hold are cumulative "first N months" reports 2016-2026 (2018-04 missing at source) plus annual extracts 2016-2026. A single month comes only from differencing two cuts, or from the monthly sheets inside `2023-year-end.xlsx` and `2024-12.xlsx`. Whether the website lets you select one month was not checked. Earliest year: 2016 (the trade-dynamic file starts 1995). | 2026-12-06 |
| 2 | gaali.mn: which report types downloaded (country totals, partner x HS, HS chapter)? | Annual extracts 01 total, 02 by goods, 03 by country, 04 country then goods, 05 goods then country, 07 main-goods dynamics (32 files). Kept: 01, 02, 03 (values only), 05. | 2026-12-06 |
| 3 | data.mn mutton: start date, end date, number of aimags, missing weeks | 2024-01 to 2026-11-30 (35 months), 21 aimags (Ulaanbaatar excluded). Share of unchanged weeks 77% Khovd, 76% Khuvsgul, 75% Zavkhan. | 2026-12-06 |
| 4 | data.mn beef: start date, gaps | Starts 2024-01-02; 98% of aimag-week cells filled. Matches NSO beef with r = 0.72 on monthly changes (a hypothesis, the file does not name the product). | 2026-12-06 |
| 5 | data.mn milk: start date, gaps | No milk file in `data/raw/data-mn/`. The NSO weekly table by aimag has cow's milk from 2024-01-02, 99% filled. | 2026-12-06 |
| 6 | data.mn flour: start date, gaps | Starts 2024-01-02; 99% filled. Matches NSO first-grade flour poorly (r = 0.37 on monthly changes). | 2026-12-06 |
| 7 | data.mn CPI by category: start year, categories | NSO CPI by group: 2006-01 to 2026-10, 14 groups, three base years (2015=100, 2020=100, 2023=100): never mix bases. | 2026-12-06 |
| 8 | USD/MNT: monthly series found? source and start year | Yes: Bank of Mongolia daily files. `data/clean/fx_monthly.parquet`: 203 months, 2010-01 to 2026-11, none missing. USD from 2010-01-04; CNY only from 2015. No weekend rows before April 2011, not filled. The file does not name the rate type. | 2026-12-08 |
| 9 | Brent oil monthly (FRED): downloaded? | No file in `data/raw/`. | 2026-12-06 |
| 10 | FAO Food Price Index CSV: downloaded? | **Yes**, 3 files in `data/raw/fao/`. `data/clean/fao_ffpi_monthly.parquet`: 443 continuous months, 1990-01 to 2026-11, nominal and real, 2014-2016=100. The CSV agrees with the workbook within 0.05 (nominal only). Both Annual sheets equal the mean of the months (2026: 11 months). Licence CC BY 4.0. | 2026-12-07 |
| 11 | Aimag boundaries (geoBoundaries ADM1 MNG): downloaded? licence? | Yes, 22 polygons (21 aimags + Ulaanbaatar), boundary year 2017, built 2023-12-12. Data licence ODbL 1.0 (source OpenStreetMap); geoBoundaries asks for attribution (see `docs/data_sources.md`). | 2026-12-06 |
| 12 | ERA5 (Copernicus CDS): account created, licence accepted? | Not checked. | |
| 13 | Livestock numbers or losses by aimag, annual: found where? years covered? | Head counts by aimag and species, 1970-2025 (real CSVs in `statics-center/`). The livestock-loss series is national only and empty from 2018-01. | 2026-12-06 |

## Go or no-go
- Monthly cut (Cut B) needs at least 36 months of data for at least 3 products. Result: **GO** on the NSO monthly panel (43 goods, 21 aimags + Ulaanbaatar, 191 months, 2010-12 to 2026-10; 2024-01 to 2026-10 complete for every series). The weekly data (35 months) is only a cross-check. Caveats: stickiness (57% zero changes), the 2022-08 produce reversal, and that 34 complete months leave few walk-forward windows (rule 5).
- Climate classifier needs annual livestock loss (or a defensible proxy) by aimag. Result: **NO-GO** until you accept the head-count proxy (it mixes births, sales and deaths) or a post-2017 loss source is found.

## Notes
- Checks 4-6: product matching between weekly and NSO prices is by name only.
- 2026-12-07: Git stores `data/raw/` byte for byte, and `data/interim/extracted/` is rebuilt from the raw archives instead of being committed (`docs/notes/git_setup.md`).
- The three weather tables (temperature, precipitation, snowstorm days) have 29 stations by name, no coordinates; a proposed station-to-aimag table is in `src/lookups/`.
- 2026-12-07: horse meat export tonnes differ between NSO and gaali by +2.2% in 2025 (table in `docs/data_dictionary.md`). Cause unknown.
- 2026-12-07: `data/reference/events_log.csv` holds 4 hand-researched events. Form is tested; **content is not verified**.
- 2026-12-07: two FAO files went missing from `data/raw/fao/` and were restored from the owner's backup. All 238 listed files then matched their recorded hashes.
- 2026-12-08: `fx_monthly` extended back to 2010-01 with `currency-rate-USD_2010.xlsx`. Its 4,318 days shared with the old USD file are identical (an agreement between two exports, not an independent check). USD for 2026-11 changed from 3599.28 (1 day) to 3604.36 (30 days).
