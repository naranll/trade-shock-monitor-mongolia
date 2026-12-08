# Script guide

Run everything from the repo root with `py -I` (Python 3.12, versions pinned in `requirements.txt`). Status words: **core** = part of the repeatable pipeline; **evidence** = produced a result you may still quote, rerun only if the raw data changes; **throwaway** = a one-time check, no notebook, safe to delete once its result is in a report.

The cleaning logic itself is in `src/` (one small function per step, documented in the notebooks), not in `scripts/`. The `src/` modules are: `xlsx_io` (read a sheet as text with `pandas.read_excel`), `gaali` (the four trade tables, notebook 01), `partners` (top-30 partner table), `nso_prices` (notebook 02), `nso_trade` (notebook 03), `fx`, `geo`, `stations`, `fao` (notebook 04), and `teach` (a print helper). Checks live in `tests/` and notebook 05.

## core

**scripts/s3_build_clean.py** (core). Input: `data/raw/` (read-only). Steps: calls, in order, `gaali.build_all` (writes the four trade tables), `partners.write_partner_dim` (only if the file does not exist), `nso_prices.write_nso_prices_monthly`, `nso_trade.write_nso_trade_monthly`, `fx.write_fx_monthly`, `fao.write_fao_ffpi_monthly`, copies the geoBoundaries files, and rewrites `station_aimag_proposed.csv` (the approved `data/reference/aimag_polygon.csv` is never written by code). Output: everything in `data/clean/`, `data/interim/geoboundaries/`, `src/lookups/`. What could go wrong: it overwrites the clean parquet tables, so a change in `src/` changes them silently until `pytest` is run; it also overwrites `station_aimag_proposed.csv`, so hand edits to it are lost; it stops at the first error without cleaning up half-written files.

**scripts/s3_inventory_append.py** (core, small). Input: file lists under `data/raw/gaali-extracts`, `fx`, `geoboundaries`, `fao`. Steps: finds files not yet in `data/interim/inventory.csv`, sniffs their real type, hashes them, appends one row each, with a note naming the session that added the folder. Output: the appended `inventory.csv` (50 rows in session 3, 3 FAO rows in session 4, 1 FX row in session 5). What could go wrong: the type sniffing in `lite_excel` is a peek, not a parser; a new file added later to an old folder gets that folder's session number unless it is listed in `SESSION_BY_FILE`; rerunning `build_inventory.py` rewrites the file and drops these rows (this script then puts them back).

## evidence (session 1 and 2; rerun only if raw data changes)

**scripts/build_inventory.py** (evidence). Input: every file in `data/raw/`. Steps: classifies the source from the folder name, guesses the period from the file name, sniffs the real file type (a `.csv` that is really an xlsx), lists sheets and archive members, hashes each file. Output: `data/interim/inventory.csv` and `raw_sha256_before.csv`. What could go wrong: it uses 7-Zip at `C:\Program Files\7-Zip\7z.exe` for archives; it overwrites the session-1 hash baseline if rerun; period guesses from file names are guesses (the coverage matrix reads the real period instead).

**scripts/extract_gaali_archives.py** (evidence). Input: the `.rar` and `.zip` archives of the 2016-2019 gaali reports in `data/raw/`. Steps: unpacks a COPY of each with 7-Zip into `data/interim/extracted/<archive>/`, refuses to write into a non-empty folder, logs every archive and every file. Output: `data/interim/extracted/`, `extraction_log.csv`, `extracted_inventory.csv`. What could go wrong: file names with Cyrillic or odd bytes break some shell tools (they are fine through Python); the copies are 106 MB and never edited, so they can be re-made from raw.

**scripts/build_gaali_coverage.py** (evidence). Input: the Appendix-1 sheet of every gaali report found in raw folders and in the extracted archives. Steps: reads the period each report DECLARES about itself ("First N months" or a year), and builds a year x month matrix on that declared period, not on the file name. Output: `data/interim/gaali_coverage_long.csv`, `_matrix.csv`, `_matrix.md`. What could go wrong: it relies on the English or Cyrillic phrase being found; `.xls` files (most of 2016-2019) can only be peeked at through `lite_excel`, not fully parsed; it is what revealed the swapped 2019-3/2019-4 files and the missing 2018-04, so a wrong rule would hide those.

**scripts/s2_gaali_annual_combine.py** (evidence; superseded by `src/gaali.py` for the clean tables). Input: the 32 workbooks in `data/raw/gaali-extracts/`. Steps: classifies each file by its header into types 01-07, reads numbers as text, strips commas, checks a number pattern and 4-digit HS codes, stacks the chunks per type, checks for split or missing years and duplicate keys. Output: `data/interim/gaali_annual/{01,02,03,04,05,07}.csv`, `classification.csv`, `combine_log.txt`. What could go wrong: file 04 is read with a column layout inferred from the data (header and data disagree), which only 05 proves right; its log line names the path, which changed when the folder moved (the only byte difference after the reader swap).

**scripts/s2_gaali_annual_checks.py** (evidence). Input: the combined CSVs above. Steps: compares 04 with 05 row by row, 07 with 05, the year totals of 02, 03, 04, 05, 07 against 01, partner totals (03 vs 05), goods totals (02 vs 05), and proposes a country-spelling lookup by pairing identical numbers. Output: `recon_year.csv`, `recon_partner.csv`, `recon_goods.csv`, `diff_07_vs_05_*.csv`, `country_lookup_*.csv`, `checks_log.txt`. What could go wrong: the country pairing assumes identical numbers mean the same country (a coincidence on a one-row pair is possible; those are flagged); the lookup is a proposal and nothing uses it.

**scripts/s2_nso_price_panel.py** (evidence; the parsing steps now live in `src/nso_prices.py`, the analyses only here). Input: the NSO price workbook and the three data.mn weekly CSVs. Steps: labels geographies (region, capital header, capital, aimag), trims good labels and attaches units, computes per-series coverage and longest gap, price stickiness (share of zero changes, flat runs), a rank test for a level shift at 2022-08 with placebo months, and a monthly-mean comparison with the weekly data. Output: `data/interim/nso_prices/*` (long table, coverage tables, level-shift table, price paths, `weekly_vs_nso.csv`, log). What could go wrong: the product match between weekly and NSO goods is by name; the 2022-08 test cannot tell a price event from a method change; the weekly month is assigned from the week's start date.

**scripts/s2_nso_tables_profile.py** (throwaway profile; outputs kept). Input: the 13 files in `data/raw/statics-center/` (ten are xlsx workbooks saved as `.csv`). Steps: for each workbook reads the title, columns, period, frequency, unit and whether it is cumulative; profiles the weather station names, the disasters table (livestock deaths) and which meat lines the export table has. Output: `data/interim/nso_tables/{profile,disasters,stations}.csv`, `nso_tables_log.txt`. What could go wrong: it reads the first sheet by position; the three real CSVs (hay, livestock) are only noted, not profiled.

**scripts/fetch_open_data.py** (core but not run in session 3). Input: a list of URLs (FAO food price index, data.mn weekly files, FRED Brent, ...). Steps: downloads each file that does not already exist, refuses HTML pages, appends url, status, size and hash to `data/raw/_manifest.csv`. Output: files under `data/raw/<folder>/`. What could go wrong: it **writes into `data/raw/`** (rule 1 is about editing, but it adds files and a manifest); it saves data.mn files into `data/raw/datamn/` while the folder that exists is `data-mn/`, so it would download them a second time; some URLs are marked GUESS and may 404; it is run with `python`, not `py -I`; it needs internet and has not been run: the FAO files in `data/raw/fao/` were downloaded with a browser.

## helpers and throwaway

**scripts/lite_excel.py** (helper). Input: any xlsx or xls path. Steps: sniffs the real type from the first bytes, lists sheet names and reads first cells; for `.xls` it contains a small BIFF8 reader. Output: values in memory only. What could go wrong: it is a peek, not a parser (no dates, merged cells or formulas); now that `pandas`, `openpyxl` and `xlrd` are installed, `read_excel` should replace it for anything beyond sniffing.

**scripts/write_requirements.py** (throwaway). Input: installed package versions. Steps: writes `requirements.txt` with the 15 packages listed in the file, including `pytest`, `nbformat`, `nbclient` and `nbconvert`. Output: `requirements.txt` (rerun on 2026-12-07: no change). What could go wrong: it records what is installed, not what is needed; a package that is not installed is skipped with a printed line and would silently drop out of the file.

**scripts/s2_e_monthly_sheets_check.py** (throwaway). Input: `2023-year-end.xlsx`, `2024-12.xlsx`, `01.csv`. Steps: counts months and adds up values of the "...сараар" sheets against annual totals. Output: printed text only. What could go wrong: after the reader swap its printed row counts are 1 lower in four lines (a trailing blank row that pandas drops); sums are identical.

**scripts/xlsx_text.py** (deleted in session 3). It was a standard-library reader; `src/xlsx_io.py` (`pandas.read_excel(dtype=str)`) replaced it. All old outputs were rerun and compared: see `docs/session3_report.md`.

## session 4: scripts

**scripts/s4_append_raw_baseline.py** (core, small). Input: `data/raw/` (read-only) and `data/interim/raw_sha256_session3_before.csv`. Output: the same CSV with an `added_in_session` column and one new row per unlisted raw file. What could go wrong: a hash taken today only proves a file is unchanged from today; it labels every new file as session 4, so edit the number before reusing it in a later session.

- `tag_existing(rows, session)`: writes the session number on every old row that has none.
- `new_rows(root, listed, session)`: looks through every file in `data/raw/`; for each one not already in the list, records its path, size, fingerprint (SHA-256) and the session.
- `main()`: reads the list, tags it, adds the new files, writes it back. Old fingerprints are copied, never recalculated.

**scripts/s4_convert_events_log.py** (core, run once). Input: `docs/events_log_clean.xlsx`. Output: `data/reference/events_log.csv`. What could go wrong: it copies mistakes faithfully; it refuses to run again while the CSV exists, so a later change to the workbook does **not** reach the CSV.

- `cell_to_text(value, column)`: turns one spreadsheet cell into text; empty stays empty, dates become `YYYY-MM-DD`, and a date column that holds typed text stops the script.
- `read_events_xlsx(path)`: reads the `events` sheet into column names and rows, skipping blank rows.
- `write_events_csv(columns, events, path)`: writes the CSV in UTF-8 and fails if the file is already there.
- `main()`: stops if the CSV exists, otherwise reads and writes.

## session 4: functions in src/

**src/fao.py**

- `select_by_header(grid, period_name, names)`: finds the row that holds the column titles and picks the date column and the six indices by their titles. If a title is missing or appears twice, it stops.
- `read_sheet(sheet, path)`: opens one sheet, picks those columns and remembers each row's Excel row number.
- `parse_monthly(raw)`: keeps only the rows with a real date, turns the values into numbers, stops if one is blank.
- `check_continuous(months)`: stops if a month is missing, repeated or out of order.
- `check_base_period(path)`: stops if a sheet no longer says `2014-2016=100`.
- `build_fao_ffpi_monthly()`: reads the nominal and real sheets and puts them side by side, one row per month.
- `read_ffpi_csv(path)`: reads the rounded CSV copy of the nominal series.
- `csv_differences(monthly, csv_table)`: for each index, the largest gap between the workbook and the CSV.
- `annual_vs_monthly(monthly, real)`: for each year, FAO's annual figure minus the average of our months, and how many months that average used.
- `write_fao_ffpi_monthly()`: builds the table and saves it as parquet.

**src/partners.py**

- `write_partner_dim(path)`: if the file exists, reads it and leaves it alone; if not, builds the top-30 table and writes it. Returns the table and whether it wrote.

## session 4: functions in tests/

**tests/conftest.py**

- `is_present(name, root)`: does this data set (raw, clean, geo_copy, session2_prices) hold at least one file?
- `require(*names)`: skips the test, saying what is missing and how to get it.
- `pytest_configure(config)`: tells pytest that the `needs` label exists.
- `pytest_runtest_setup(item)`: before each test, applies its `needs` label.
- `load_clean(name)`: reads one clean table; skips if nothing was built, fails if only this table is missing.
- `fao()`: gives tests the FAO table.

**tests/test_fao.py**

- `test_443_continuous_months`: 443 months, 1990-01 to 2026-11, none missing.
- `test_values_positive_and_base_recorded`: no zero or negative index; the base is written down.
- `test_the_2014_2016_average_is_100`: the nominal indices average 100 over the base years, as the base label says.
- `test_the_six_header_names_are_in_the_source`: the column titles in the workbook are exactly the ones we expect.
- `test_columns_are_picked_by_name_not_position`: with columns shuffled the answer is the same; with one removed it stops.
- `test_totals_equal_the_source_cells`: each column adds up to the same total as the cells read one by one.
- `test_csv_copy_agrees_within_005`: the CSV and the workbook differ by at most 0.05.
- `test_annual_sheet_equals_the_mean_of_the_months`: FAO's annual figures are averages of the months.
- `test_every_fao_file_is_logged`: all three files are in the fingerprint list and the inventory.

**tests/test_events_log.py**

- `parse_iso(text)`: accepts only `YYYY-MM-DD`.
- `fits_precision(d, precision, side)`: a date known to the month or year must sit on the edge of that month or year.
- `events()`: reads the CSV and checks the column titles.
- `test_there_are_events_with_unique_ids`: every event has a name and its own id.
- `test_dates_parse_and_start_is_not_after_end`: dates are real and in order; a blank end is allowed.
- `test_url_and_retrieval_date_present`: each event has a web link and the day it was read.
- `test_confidence_labels`: confidence is one of the four words, and blank for the end of a running event.
- `test_precision_matches_the_date`: applies `fits_precision` to every date in the log.
- `test_precision_rule_itself`: tries the rule on made-up good and bad dates.
- `test_only_one_copy_is_tracked_in_reference`: `data/reference/` holds just the one file.

**tests/test_partner_dim_guard.py**

- `test_existing_file_is_left_byte_for_byte`: a hand-edited table survives a rebuild untouched.
- `test_missing_file_is_written`: when there is no table, one is written.

**tests/test_nso_trade.py**

- `test_horse_meat_gap_quoted_in_the_data_dictionary`: the four tonnage figures in the data dictionary come out of the clean tables.

**tests/test_fx_geo.py** (raw-file check)

- `read_baseline(path)`: reads the list of raw files and their fingerprints. If the list is gone or empty, the test fails, because there would be nothing to check against.
- `compare_with_baseline(root, rows)`: goes through every file on the list and collects the ones that are gone and the ones whose contents differ.
- `test_raw_folder_is_untouched`: fails once with every missing and changed path. It skips only when `data/raw/` holds no files at all.
- `test_every_missing_and_changed_file_is_reported`: with made-up files, two missing and one edited are all reported.
- `test_a_missing_or_empty_baseline_fails`: no list, or a list with only its title row, is a failure.

## session 5: FX back to 2010

**scripts/s5_append_raw_baseline.py** (core, small). Input: `data/raw/` (read-only) and `data/interim/raw_sha256_session3_before.csv`. Output: the same CSV with one new row, tagged 5, per unlisted raw file. It reuses `new_rows` from the session 4 script. What could go wrong: it tags every unlisted file as session 5, so do not reuse it in a later session.

**src/fx.py** (changed)

- `read_fx_daily(code, file_name)`: reads the daily file for a currency, or another named file for a cross-check.
- `build_fx_monthly()`: one row per month from 2010-01 to 2026-11. CNY is left empty before 2015, and a month is "partial" only if a currency that has data is short of days.

**tests/test_fx_geo.py** (FX checks)

- `test_fx_starts_at_2010_01_with_no_missing_month`: 203 months in order, each with a USD rate.
- `test_fx_cny_is_empty_before_2015_and_complete_after`: no CNY values appear from nowhere, and none go missing.
- `test_fx_partial_months_are_flagged`: exactly the 21 months with missing days are flagged.
- `test_new_usd_file_agrees_with_the_old_one_day_by_day`: every day in the old file has the same rate in the new one.
- `test_fx_monthly_usd_agrees_with_the_old_file`: the table's USD means for 2015-01 to 2026-10 equal the old file's.
- `test_fx_totals_equal_the_source_rows`: the table adds up to the same total as the daily rows it was built from.
- `test_the_2010_usd_file_is_logged_as_session_5`: the new file is in the fingerprint list and the inventory.
