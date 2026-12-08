# Data dictionary (data/clean/)

Every table is built by `py -I scripts/s3_build_clean.py` from functions in `src/`, checked by `py -I -m pytest tests -q`, and the main steps are explained in `notebooks/`. Trade values are **thousand USD** (`_kusd`). Prices are **Mongolian tugrik**. Quantities carry the unit of their own line: never add quantities across HS codes or units (CLAUDE.md rule 4). 2026 is **January to October only**.

## trade_total.parquet (11 rows)
Source: gaali extract 01 (6 files). Key: `year`. Built by `gaali.build_trade_total`. Notebook 01.

| column | type | meaning |
|---|---|---|
| year | int | 2016-2026 |
| exp_value_kusd, imp_value_kusd | float | national exports / imports, thousand USD |
| period_label | str | `full`, or `YTD Jan-Oct` for 2026 |
| source_file, source_row | str, int | workbook name and Excel row of the source cell |

Known problems: none found. It is the reference every other trade table is reconciled against.

## trade_by_hs.parquet (12,640 rows)
Source: extract 02. Key: `(year, hs4, unit)`. Built by `gaali.build_trade_by_hs`.

| column | type | meaning |
|---|---|---|
| year | int | |
| hs4 | str | 4-digit HS code, leading zeros kept |
| hs_name | str | name from the source (trimmed; some are English-only, 9999 has none) |
| unit | str | quantity unit of this line (19 labels, for example `кг`, `ш`, `л`) |
| exp_qty, imp_qty | float | quantity **in `unit`** |
| exp_value_kusd, imp_value_kusd | float | thousand USD |
| n_lines | int | how many source lines were added into this row (2 for 15 rows, else 1) |
| unclassified | bool | True for HS 9999 |
| period_label | str | as above |
| source_file, source_row | str, int | first source row; `source_rows` lists all, `;`-separated |

Known problems: (1) one HS code is often reported in several units in a year, so a code is **not** one row. (2) Same-unit lines for 2201, 2207, 3402 (litres) were added (15 rows). (3) **8 rows with a blank unit were dropped** (3.98 thousand USD imports, 0.13 exports, in 2016 and 2018). (4) HS 9999 has no name and mixed units; it is kept and flagged, 2021-2026. (5) A few `hs_name` values are in English.

## trade_by_partner.parquet (1,762 rows)
Source: extract 03, values only (its quantity columns add across HS codes). Key: `(year, partner)`. Built by `gaali.build_trade_by_partner`.

| column | type | meaning |
|---|---|---|
| year | int | |
| partner | str | Mongolian spelling from the source, with Latin `H`/`K` inside Cyrillic names replaced by `Н`/`К` |
| continent | str | the source's continent group (Cyrillic); blank only for the partner `Европын холбоо` (the EU as a partner of its own, 2 rows, imports 758 thousand USD) |
| exp_value_kusd, imp_value_kusd | float | thousand USD |
| period_label, source_file, source_row | | as above |

Known problems: **totals include HS 9999** (03 has no HS column), so this table equals file 01 while `trade_hs_partner` is up to 0.4% short. Partner names are not harmonised beyond the glyph fix; 226 distinct names. Some names look like variants of one country in file 07 (not used here).

## trade_hs_partner.parquet (171,301 rows)
Source: extract 05 (goods x country). Key: `(year, hs4, unit, partner)`. Built by `gaali.build_trade_hs_partner`.

| column | type | meaning |
|---|---|---|
| year, hs4, unit, partner | | as above |
| exp_qty, imp_qty | float | quantity in `unit` |
| exp_value_kusd, imp_value_kusd | float | thousand USD |
| period_label, source_file, source_row | | as above |

Known problems: **HS 9999 is not in this table** (not in the source). The table is therefore short of file 01 by the 9999 line: up to 0.384% (exports 2025) and 0.367% (imports 2026); exactly 0 gap in 2016-2020. The 8 blank-unit lines of file 02 are not in 05 either.

## partner_dim.csv (30 rows) - for your review
The build writes this file **only if it does not exist**, so hand edits are kept. It therefore does not update when the trade data changes: to recompute it, rename the old file and run the build.

Top 30 partners by exports + imports, 2016-2025, from `trade_by_partner`. Columns: `rank, partner_mn, partner_en, iso3, continent_mn, exp_value_kusd, imp_value_kusd, trade_kusd_2016_2025, share_of_all_trade, note`. English names and ISO3 codes were written from general knowledge, not from a file, so **review them**. China is 66.4% of the 2016-2025 total, Russia 11.6%, the other 28 together 20.4%; the 30 together are 98.4% and the remaining 196 partners 1.6%.

## nso_prices_monthly.parquet (179,405 rows)
Source: NSO average-price workbook (named `.csv`, really `.xlsx`; updated 2026-11-09). Key: `(aimag, good, month)`. Built by `nso_prices.build_nso_prices_monthly`. Notebook 02.

| column | type | meaning |
|---|---|---|
| aimag | str | NSO name; 21 aimags plus `Улаанбаатар` |
| level | str | `aimag` or `capital` |
| region | str | NSO region (`Хангайн бүс` ...) |
| geo_code | str | NSO code (Ulaanbaatar = 511) |
| good | str | 43 goods, label trimmed, Latin `Y` replaced by `Ү` |
| good_group_proposed | str | **proposed** group (meat, dairy, flour_cereal, produce, fuel, other); not approved yet |
| unit | str | unit stated in the good's label; blank for 8 goods that do not state one |
| month, date | str, datetime | `YYYY-MM`, first day of the month |
| price_mnt | float | average price, tugrik per `unit` |
| source_file, source_row | | |

Known problems: missing cells are **not filled** (sweet pepper starts 2016-01 in the 21 aimags, 2010-12 in Ulaanbaatar). 57% of month-to-month changes are exactly zero in the median series, so an unchanged price may be a carried-forward value. A jump around 2022-08 in produce could be a real price event or a method change (undecidable). 2024-01..2026-10 (34 months) is complete for every series.

## nso_trade_monthly.parquet (30,780 rows)
Source: NSO exports (33 goods) and imports (48 goods) cumulative tables. Key: `(flow, good, indicator, month)`. Built by `nso_trade.build_nso_trade_monthly`. Notebook 03.

| column | type | meaning |
|---|---|---|
| flow | str | `export` / `import` |
| focus_group | str | review group: meat, flour, sugar, rice, fuel, other (meat first in row order) |
| good, unit_label | str | good name and the unit in its label (`тн`, `мян.тн`, `мян.ш`, ...) |
| indicator | str | `qty` (in `unit_label`) or `value_kusd` (thousand USD) |
| year, month_num, month, date | | calendar |
| cum_value | float | the source's figure: cumulative since January |
| monthly_value | float | `cum(m) - cum(m-1)`; January = its own cumulative; NaN where flagged |
| flag | str | `ok`, `cum_missing`, `prior_missing`, `negative` |
| source_file, source_row | | |

Known problems: differencing preliminary cumulative cuts carries revision noise (up to ~2% at month level, session 2). No negative months and no interior gaps were found; the only missing series is the quantity of imported packaged medicine (190 rows). The flour import unit is labelled `мян.т` (probably thousand tonnes, written without the `н`; not confirmed). The exports table has **no mutton or goat meat line**.

### NSO against gaali: horse meat (HS 0205) export tonnes

| period | NSO (this table) | gaali extract 05, all partners | gap |
|---|---|---|---|
| 2025, full year | 34,653.54 t | 33,900.54 t | +753.00 t (+2.2% of gaali) |
| 2026, January-October | 27,039.82 t | 27,019.82 t | +20.00 t (+0.07%) |

For frozen beef (HS 0202) and horse meat in 2016-2025 there are 20 good-year pairs. 19 agree within 0.05 t; the exception is horse meat 2025. Three of the 19 are beef years with zero in both sources, so 16 non-zero pairs agree. We do not know which side is right for 2025, or why they differ.

**Default:** use **gaali** for partner splits (NSO has no partner column) and **NSO** for monthly totals (gaali extracts are annual). Do not multiply a gaali partner share by an NSO total and present the result as that partner's tonnage without saying so: for horse meat 2025 the two sources are 2.2% apart. This was checked for these two meats only, not for other goods.

## fx_monthly.parquet (203 rows)
Source: Bank of Mongolia daily workbooks, `currency-rate-USD_2010.xlsx` (USD) and `currency-rate-CNY.xlsx` (CNY). Months 2010-01 to 2026-11; the USD rows for 2026-12-01 to 07 are left out. Key: `month`. Built by `fx.build_fx_monthly`. Notebook 04.

| column | meaning |
|---|---|
| month | `YYYY-MM` |
| mnt_per_usd, mnt_per_cny | arithmetic mean of every daily row the source file holds for the month; nothing is filled in. `mnt_per_cny` is empty for 2010-2014 (no source file) |
| n_days_mnt_per_usd, n_days_mnt_per_cny, days_in_month | days the mean rests on; 0 means no data for that currency |
| partial_month | True if a currency that has data in the month has fewer days than the calendar: 2010-01 to 2011-04, 2016-01, 2016-03, 2019-01, 2019-02 and 2026-11. For one currency, compare its `n_days` with `days_in_month` |
| source_file | the file or files the row was built from |

Known problems:
- The rate type is not stated in the files (probably the daily official rate; unverified). See `docs/data_sources.md`.
- **2010-01 to 2011-04 is averaged differently in effect.** The USD file has no weekend rows then (139 days absent: 132 weekend days and 7 weekdays), while later months include weekends. A one-off comparison with carrying the last rate forward moved the monthly log change by 0.05 percentage points on average and 0.18 at most in those months.
- 5 more calendar days are missing: 2016-01-31, 2016-03-11, 2019-01-12, 2019-01-13, 2019-02-03.
- 2026-11: USD rests on 30 days, CNY on 1 day only.
- Time stamps are 08:00 or 09:00 and were dropped.

## fao_ffpi_monthly.parquet (443 rows)
Source: `data/raw/fao/ffpi-data-2026-12.xlsx`, sheets `Indices_Monthly` and `Indices_Monthly_Real`. Key: `month`. Built by `fao.build_fao_ffpi_monthly`. Notebook 04.

| column | type | meaning |
|---|---|---|
| month, date | str, datetime | `YYYY-MM`, first day of the month; 1990-01 to 2026-11 |
| fpi, meat, dairy, cereals, oils, sugar | float | **nominal** FAO price indices |
| fpi_real, ... sugar_real | float | the **real** (deflated) indices, as published by FAO |
| base_period | str | `2014-2016=100` |
| source_file, source_row, source_row_real | str, int, int | workbook name and Excel row on each sheet |

Known problems: (1) a **world** price index, not a Mongolian price and not what Mongolia pays for imports. (2) FAO revises past months, so a newer download can change old values. (3) `food_price_indices_data.csv` agrees within 0.05 (it is rounded) but covers the nominal series only; the real series is checked only against `Annual_Real`. (4) Both Annual sheets equal the mean of the months; the 2026 value rests on 11 months. (5) The deflator behind the real series is not in the file. (6) `food_price_index_nominal_real.xlsx` (annual, from 1961) is kept in raw but not used.

## data/reference/events_log.csv (4 events) - hand-researched, not verified
Not a clean table: it is typed in by hand and is the master copy. Converted once from `docs/events_log_clean.xlsx` by `scripts/s4_convert_events_log.py`. Checked by `tests/test_events_log.py`.

| column | meaning |
|---|---|
| event_id, event | key and short name |
| start, end | `YYYY-MM-DD`. A blank `end` means **still running**, never "unknown" |
| start_precision, end_precision | `day`, `month` or `year`. A month or year date is stored as the first day (start) or last day (end) of the period |
| products_affected | free text |
| source_urls | one or more links, `;`-separated |
| date_retrieved | day the sources were read; the notes say where it does not cover every link |
| start_confidence, end_confidence | `High`, `Medium-High`, `Medium`, `Low` |
| notes_what_to_verify | open questions for each event |

Known problems: the tests check form only (dates, links, labels), **not whether an event happened as written**. No link has been opened by a test or by the person who converted the file. Read `notes_what_to_verify` before using any date.

## Not produced
- Approved: `data/reference/aimag_polygon.csv` (22 polygons -> NSO names; condition tested in `tests/test_aimag_polygon.py`).
- Proposals (not applied to any table): `src/lookups/station_aimag_proposed.csv` (29 weather stations -> aimag), `src/lookups/good_groups_proposed.csv`.

## Web JSON files (web/public/data/, tracked in Git)

Built by `py -I scripts/build_web_data.py` (`src/web_export.py` for the forecast, `src/web_data.py` for the rest); tested by `tests/test_web_export.py` and `tests/test_web_data.py`. The contract is `docs/json_contract.md`.

| file | content | source |
| --- | --- | --- |
| mutton_forecast.v1.json | NSO bone-in mutton, MNT per kg: 22 units and their median, 191 months, 2010-12 to 2026-10; the frozen national forecast for 2026-11 with its baselines; M0's 129 backtest months; scores and H1-H5 status | `nso_prices_monthly.parquet`, `models/out/forecasts/mutton_national_2026-11.json`, `models/out/h5/summary.json` and `predictions.csv` |
| events.v1.json | one record per logged event | `data/reference/events_log.csv` (names, dates, precision, confidence, links) and `src/lookups/event_public_text_proposed.csv` (public wording) |
| mn_adm1.v1.json | 22 polygons keyed by NSO `geo_code`, with a label point | geoBoundaries ADM1 simplified file; ODbL, attribution shown on the map |
| ../cards/*.txt | the cards the charts link to | copies of `docs/cards/web_data_flow.md` and `mutton_national_forecast.md` (tested equal) |

Rows dropped or changed:
- forecast file: no month and no unit dropped; prices as in the clean table. The national price is the median of the 22 units. Derived in the exporter: the latest change, the rank, the share of unchanged months, forecast and backtest prices in MNT (price of the month before x exp(log change)), the forecast change and its range in percent, and mean backtest width in MNT (not shown) and in log change.
- Not filled: forecasts and backtests for single units; update dates and original file names of the FX and FAO sources; the skill against last value (no interval); skill and interval of the two baselines that are not the best one; results of H1-H4.
- events: no event dropped. `products_affected` and `notes_what_to_verify` are **not** published (working notes with unchecked figures); the proposed lookup replaces them. A blank end becomes `null`. The file is marked `text_status: "proposed"`.
- map: coordinates rounded to 3 decimals and repeated points removed; features reordered largest first; `shapeName` kept as the English name (so "Hovsgel", "Govisumber"). Name matching uses the approved `data/reference/aimag_polygon.csv`.

Reuse terms of the NSO price data have not been checked (`docs/data_sources.md`). The forecast file is a copy of part of that data inside Git.
