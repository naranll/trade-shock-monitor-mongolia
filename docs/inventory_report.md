# Inventory report: data/raw/ (Phase 0, tasks 1 to 3)

Date: 2026-12-03. Written for the project owner. No modelling code was written. `data/raw/` was not modified: all 185 files were hashed (SHA-256) before and after, and 0 changed.

## 1. What matters most (read this first)

1. **Every gaali report is cumulative.** All files declare "First N months / Эхний N сар" inside Appendix 1. There is no stand-alone monthly report anywhere, so monthly values must come from differencing consecutive cuts (as the data-pipeline skill already says).
2. **Four gaali files are wrong or unusable, and the filenames hide it.** I found them by reading the period each file declares about itself, not by trusting the filename:
   - `2018/2018-4.rar` is a 33-byte text file, "Zero byte file! Aborting download". It is a failed download, not an archive.
   - `2016/2016-8.rar` is byte-identical to `2017/2017-8.rar` (same SHA-256). It declares August **2017**, so August 2016 is missing.
   - `2019/2019-3.rar` declares 4 months and `2019-4.rar` declares 3. The `.docx` names inside agree ("2019.04" and "2019.03"). The filenames are swapped.
3. **Gaps are bigger than "some cumulative months".** 2022 has months 1 to 5 and year-end only, so cuts 6 to 12 are missing (7 cuts). 2023 is missing cuts 6, 8 and 9. Section 4 has the matrix and Section 4.2 shows how much of this may be recoverable.
4. **The NSO "csv" files are not CSV.** 10 of the 13 files in `statics-center/` are xlsx workbooks (zip containers) with a `.csv` extension. `pandas.read_csv` will fail on them.
5. **A better monthly price panel may already be in hand.** `statics-center/ГОЛ НЭРИЙН ЗАРИМ БАРААНЫ ДУНДАЖ ҮНЭ…сараар` is a monthly average-price table for 43 goods by aimag, from 2010-12 to 2026-10 (191 months). The data.mn weekly series has only 35 months. Details are in Section 7. This could change the Cut B go/no-go, but I have only counted rows and not checked gaps.
6. **Files named in CLAUDE.md are not in `data/raw/`.** See Section 8.

## 2. Task 1: inventory (`data/interim/inventory.csv`)

185 files, 264 MB. One row per file with: path, source, extension, detected type (from file content), size, period read from the filename only, sheet names (Excel), archive members (archives), SHA-256, notes.

| Folder | Files | Contents |
|---|---|---|
| `2016/` | 46 | 10 `.rar` + 1 `.zip` (Feb to Dec; Jan and year-end are already unpacked folders) + 2 unpacked folders (35 files) |
| `2017/`, `2018/` | 13 each | 12 monthly `.rar` + 1 year-end `.rar` each (2018-4 is the failed download) |
| `2019/` | 13 | `.rar` for months 1 to 9; Excel files for 10, 11, 12 and year-end |
| `2020/` to `2026/` | 13, 14, 6, 11, 15, 15, 10 | one Excel workbook per cut (see matrix). `2021/`, `2023/`, `2024/`, `2025/` also hold "dynamic" archives or annual dynamics workbooks |
| `data-mn/` | 3 | weekly mutton, beef, flour prices by aimag (real CSV) |
| `statics-center/` | 13 | 3 real CSVs (livestock, hay) + 10 xlsx saved as `.csv` (CPI, prices, trade, weather, disasters) |

Source column: `gaali` for year folders, `data.mn`, and `NSO (table code not in filename)` for `statics-center/`. The NSO filenames carry a Mongolian title and a download timestamp (2026-12-03), not a table code. The workbook's own "Metadata" sheet gives the publisher (NSO, citing customs or the weather service) but no table code either. No FAO, FRED, FX, boundary or ERA5 files are present: `scripts/fetch_open_data.py` exists but `data/raw/` has no `fao/`, `fred/` or `_manifest.csv`.

All 50 `.zip`/`.rar` files, with member counts, are in `inventory.csv` (`n_archive_members`, `archive_members`):
- 2016: 2016-2 to 2016-5, 2016-7 to 2016-12 (`.rar`), 2016-6 (`.zip`)
- 2017: 1 to 12 and year-end
- 2018: 1 to 12 and year-end (2018-4 is not a real archive)
- 2019: 1 to 9
- Not monthly reports: `2021-dynamic.rar` (41 member `.xls`), `2023-dynamic.rar` (60), `2024/gol-neriin-baraa-dynamic-2024.rar` (61), `2025/gol-neriin-baraa-dynamic-2025.rar` (63)

The four "dynamic" archives look like annual per-commodity series (names end in `1995-YYYY`). I listed them but did not open the contents.

## 3. Task 2: extraction (`data/interim/extracted/<archive name>/`)

Tool: the 7-Zip 24.09 already installed at `C:\Program Files\7-Zip`. It reads RAR and ZIP, so nothing was installed. Scope: the 46 `.rar`/`.zip` files in `2016/` to `2019/`. I did not extract the four "dynamic" archives (outside the 2016 to 2019 scope; say if you want them).

- 45 extracted OK, 0 errors, 0 path escapes, 777 files, 109 MB. Log: `data/interim/extraction_log.csv`. Per-file inventory with sheet names and hashes: `data/interim/extracted_inventory.csv`.
- 1 skipped: `2018-4.rar` (not an archive, see Section 1).
- Each archive holds about 15 separate `.xls` files (one per appendix) plus a `.doc`/`.docx` brief and a `GRAPH*.xlsx`. No nested archives.
- Oddities inside: `2018-6/excel.xls` is an HTML page saved as `.xls`. `2016-8` contains an extra `03-r havsralt.xlsx` and `15-r_havsralt_check.xls`. `2016-6.zip` unpacks into a subfolder `201606 updated/`. `2019-6` unpacks into `201906/`.

## 4. Task 3: gaali coverage matrix

Built by `scripts/build_gaali_coverage.py` from the period each file **declares in Appendix 1**, not from its name. Full per-report table: `data/interim/gaali_coverage_long.csv`.

Legend: `C` cumulative "first N months" report present. `C*` present, but the filename disagrees with the declared period. `Y` year-end present. `F` failed download. `×` missing. `n/y` assumed not published yet (newest 2026 cut in hand is month 10).

| year | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | year-end |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2016 | C | C | C | C | C | C | C | × | C | C | C | C | Y |
| 2017 | C | C | C | C | C | C | C | C | C | C | C | C | Y |
| 2018 | C | C | C | F | C | C | C | C | C | C | C | C | Y |
| 2019 | C | C | C* | C* | C | C | C | C | C | C | C | C | Y |
| 2020 | C | C | C | C | C | C | C | C | C | C | C | C | Y |
| 2021 | C | C | C | C | C | C | C | C | C | C | C | C | Y |
| 2022 | C | C | C | C | C | × | × | × | × | × | × | × | Y |
| 2023 | C | C | C | C | C | × | C | × | × | C | C | C | Y |
| 2024 | C | C | C | C | C | C | C | C | C | C | C | C | Y |
| 2025 | C | C | C | C | C | C | C | C | C | C | C | C | Y |
| 2026 | C | C | C | C | C | C | C | C | C | C | n/y | n/y | n/y |

Counts: 11 years x 13 columns = 143 cells. Present and correct: 116 cuts plus 10 year-end files (2016 to 2025). Present with a swapped label: 2 (2019, months 3 and 4). Failed: 1. Missing: 11 cuts (2016/8, 2022/6 to 2022/12, 2023/6, 2023/8, 2023/9). Not yet published: 3.

Notes on cells:
- `2022-year-end.xlsx` is present, but its Appendix 1 states no year in text. I took the year from the filename.
- 2016-1 and 2016 year-end are unpacked folders, not archives, and they pass the same check.
- 2016-12 and 2017-12 etc. are "first 12 months" cuts, separate from the year-end files. 2022 has no "first 12 months" file, only year-end.
- 2026 Nov, Dec and year-end are marked `n/y` only because it is 2026-12-03 and month 10 is the newest cut in hand. I have not checked whether November has been released.

### 4.1 What the gaps do to monthly values

Differencing cumulative cuts gives a clean month only when the previous cut also exists. Where a cut is missing, the months on either side fuse into one block that cannot be split. Using each year's own files only:
- 2016: Aug and Sep fuse (cut 7 to cut 9).
- 2018: Apr and May fuse (cut 3 to cut 5).
- 2022: Jan to May are clean, then Jun to Dec is one 7-month block (cut 5 to year-end).
- 2023: Jan to May clean, Jun+Jul fused, Aug+Sep+Oct fused, Nov and Dec clean.
- 2019 loses nothing once the two swapped files are relabelled.

The leads in 4.2 might shrink the 2022 and 2023 blocks. Nothing else in this folder can split them.

### 4.2 Possible ways to fill the gaps (leads, not verified)

I read headers only, not values:
- **Prior-year columns.** Appendix 1 of every report shows two years side by side (e.g. "2018 он | 2019 он"). If the prior-year column is the same-period value from the earlier release, then the 2024 reports (all 12 present) would give all 12 cuts for 2023, and the 2023 reports for months 7, 10, 11 and 12 would give those 2022 cuts. 2022 cuts 6, 8 and 9 would stay missing. This needs a value check: prior-year columns may have been revised.
- **Partner x commodity tables (Appendix 6/7) are narrower.** Their width is 7 columns in 2016 to 2023 files (one period only) and 9 to 15 columns in 2025/2026 files, so they probably carry prior-year columns only in recent files. The gap fix above may therefore work for totals but not for partner x HS detail.
- **Monthly sheets inside year-end files.** `2023-year-end.xlsx` has "Экспорт сараар" and "Импорт сараар" (HS 4-digit item x month, quantity and value). `2024-year-end.xlsx` and `2024-12.xlsx` have "…сараар" sheets for HS sections, chapters, headings and 8 partner countries, each with 2023 and 2024 columns. If those hold full monthly data, 2023 monthly is recoverable and the 2023 gaps stop mattering. `2022-year-end.xlsx` has no monthly sheets (sheets 8.1 to 8.3 are annual 2021 vs 2022), so Jun to Dec 2022 stays the real hole.

## 5. Layout changes across years

| Period | Packaging | Sheet or file naming |
|---|---|---|
| 2016-01 to 2019-09 | One archive per cut, about 15 separate `.xls` (one per appendix) + `.doc` brief + `GRAPH` xlsx | `NN-r havsralt.xls`. Sheet names are tool exports: "1st report", "Report 1", "RIOL_STR066 hscd_stat", "oron zasvar". Exceptions: 2016-11 and 2019-6 use long Mongolian titles (`Хавсралт 1. …`); 2018-1 Appendix 1 is `.xlsx` |
| 2019-10 to 2020-03 | One workbook per cut (mixed `.xls`/`.xlsx`), 16 sheets | sheets `1` to `10`, `12`, `13A`, `13B`, `14A`, `14B`, `15` |
| 2020-04 onwards | One `.xlsx` with brief and chart sheets added (21 to 24 sheets) | 2020-4 uses `График N`, 2020-6 uses `Хавсралт N`, 2020-10 has 44 sheets incl. `Sheet1`… scratch |
| 2023 monthly and 2024 monthly | Same | `13B` and `14B` are gone from monthly files (still in 2023 year-end) |
| 2022 year-end onwards (year-end files) and 2024 monthly | Same | Appendix 8 splits into `8.1`, `8.2`, `8.3` (`8.4` from 2023 year-end). Monthly "…сараар" (by month) variants appear in 2023-year-end, 2024-12 and the 2024/2025 year-end files |
| 2025 to 2026 monthly | Same | the chapter table is labelled `8.1 бүлгээр` in 2025 and early 2026, `8.2 бүлгээр` from 2026-3 |

Things that will bite a parser:
- **Appendix 8 means different things in different years.** In `2022-year-end` sheet `8.2` is 4-digit headings and `8.3` is full commodity codes. From 2024, `8.1` is 21 sections, `8.2` is 97 chapters, `8.3` is headings, `8.4` is 8 partner countries. Parse by header text, not by sheet number.
- **Appendix 6/7 (country x commodity) changed shape.** In 2016 to 2020 files the country name is a row band between commodity rows. From 2023 there is an explicit `Улс / Country` column. Row counts change a lot (export, first 12 months: 411 rows in 2016, 727 in 2020, 779 in 2023).
- **Appendix 11 comes and goes.** It is present in some 2016 files (e.g. the 2016 year-end folder, 2016-8) and absent from others (2016-1, 2016-11, 2019-3/4) and from every workbook I listed from 2019-10 onward (numbering jumps from 10 to 12).
- **Header language.** "First N months / Эхний N сар" up to 2025. 2026 files say "2026 оны эхний 10 сар / first 10 months". My regex handles both; a plain `"First"` search would not.
- **Units.** Appendix 1 headers say `мян.ам.доллар / thous.USD` in every era I opened (thousand USD, as CLAUDE.md rule 4 says). Quantity units are in a per-row unit column, so rule 4 still applies.

## 6. Unreadable or suspect files

| File | Problem |
|---|---|
| `2018/2018-4.rar` | 33-byte text "Zero byte file! Aborting download". Needs re-download |
| `2016/2016-8.rar` | Duplicate of `2017-8.rar`; real August 2016 missing. Needs re-download |
| `2019/2019-3.rar`, `2019-4.rar` | Filenames swapped (content is April and March respectively) |
| `statics-center/*.csv` (10 files) | xlsx content with `.csv` extension |
| `extracted/2018-6/excel.xls` | HTML page saved as `.xls` |
| `data-mn/*.csv`, 3 livestock/hay CSVs | Fine (UTF-8, header row: `бүс,огноо,үнэ` etc.) |

Everything else opened and had readable sheet names, using a small stdlib reader (`scripts/lite_excel.py`), because `openpyxl` and `xlrd` are not installed. I did not install them (see Section 9).

## 7. Which audit checks I can already answer

"Answered" means the number comes from files in `data/raw/`. I have not edited `docs/data_audit.md`.

| # | Check | Status | What the files say |
|---|---|---|---|
| 1 | gaali: single month selectable? Earliest year? | Partly | In hand: 2016-01 to 2026-10, all cumulative. Whether the site lets you pick one month, and whether it goes earlier than 2016, cannot be told from files. (Annual workbooks `trade-dynamic-1995-2025` go back to 1995.) |
| 2 | gaali: report types | Answered | Country totals (Appendix 2), country x commodity (Appendices 6/7), HS section/chapter/heading (Appendix 8, 8.x), plus aid, loan, FDI and transport-mode tables (9 to 15) |
| 3 | data.mn mutton | Answered, differs from notes | 21 aimags, 2024-01-02 to **2026-11-30**, 147 weekly dates, 35 calendar months, no Ulaanbaatar. No missing aimag-weeks relative to the common calendar, but the calendar itself has 6 two-week jumps (weeks absent for every aimag) and 9 irregular 6-or-8-day steps |
| 4 | data.mn beef | Answered | Same dates and 21 aimags; 3,034 rows, 53 aimag-week cells missing |
| 5 | milk | Answered, different source | No data.mn milk file. NSO weekly file has `Сүү, үнээний, задгай, л` for 21 aimags, 2024-01-02 to 2026-11-30, 3,044 of 3,087 cells filled |
| 6 | data.mn flour | Answered | 3,069 rows, 18 missing cells, same dates. Per aimag, 72 to 93% of consecutive weekly values are unchanged, so flour barely moves |
| 7 | CPI by category | Answered, with a trap | NSO file: 14 groups, 2006-01 to 2026-10. The file stacks three base years: `2015=100` (2006-01 to 2022-07), `2020=100` and `2023=100` (both 2010-01 to 2026-10). Never mix bases in one series |
| 8 | USD/MNT monthly | Not answerable | No FX file in `data/raw/` |
| 9 | Brent (FRED) | No | Not downloaded |
| 10 | FAO FPI | No | Not downloaded |
| 11 | Aimag boundaries | No | Not downloaded |
| 12 | ERA5 | No (account question) | Not a file question. As a fallback, NSO monthly station temperature and rainfall files (from 2005) are in hand |
| 13 | Livestock by aimag, annual | Partly | Head counts by aimag 1970 to 2025 (21 aimags + Ulaanbaatar; Orkhon and Govisümber are blank in early years), hay harvest by aimag 1960 to 2025. **Losses**: only a national series ("Хорогдсон, устгасан мал, амьтан", thousand head), 125 rows ending **2017**, with no aimag split |

The data.mn weekly series match the NSO weekly file (same source), so I would treat them as one dataset, not two.

### Go or no-go

- **Monthly cut (36+ months, 3+ products): conditional GO.** On the weekly data alone it is a near miss: mutton, beef, flour and milk each have 35 months (2024-01 to 2026-11), one short of 36. The December 2026 weeks will take it to 36. The longer NSO monthly panel (43 goods, 191 months from 2010-12, including mutton, beef, flour, milk and rice) would pass easily. I have only counted rows. **Corrected in session 2:** the "81% non-null" figure was wrong as a quality statement. The blank cells are header rows (the four region rows and one empty `Улаанбаатар` group row), not missing data; the 21 aimag series are 99.3% filled and 100% filled for 2024-2026 (see `docs/session2_report.md`). The remaining risks are messy labels (only 20 of the 21 aimag names carry leading spaces, `Завхан` does not; `Улаанбаатар` appears twice, once as an empty header; beef is spelled with a Latin `Y`: `Yхрийн мах`), and a possible methodology change: the file's metadata cites an NSO order dated 2022-08-19. It needs a gap check before I would call it GO.
- **Climate classifier: not yet.** The audit needs annual livestock loss by aimag or a defensible proxy. There is no aimag-level loss data, and the national loss series stops in 2017. A proxy is possible (year-on-year change in head counts by aimag), but births, slaughter, exports and the Orkhon/Govisümber boundary changes all confound it. I would call it NO-GO until you decide whether that proxy is acceptable.

## 8. Differences from CLAUDE.md

- CLAUDE.md says the gaali extracts are "files 03, 04, 05, 07" (partner x HS x year, with an HS chapter column in 07). No such files are in `data/raw/`. What is in hand is the monthly-cumulative report set above, where the closest equivalent is Appendix 6/7. The "customs coal PDF" and "first-8-months-2026 workbook (partner, HS section, transport mode)" are not in `data/raw/` either; there are no PDFs at all.
- CLAUDE.md says mutton runs "2024-01 to 2026-10". The file runs to 2026-11-30.
- CLAUDE.md says "about 34 monthly points". The weekly files give 35 calendar months.
- CLAUDE.md says Khovd reports flat values. In the mutton file the share of unchanged weekly values is 77% for Khovd but also 76% for Khuvsgul and 75% for Zavkhan (and 27% for the least flat aimag). Flat reporting is common, not a Khovd quirk.

If those four files exist elsewhere on your machine, I need them added to `data/raw/` before any partner x HS work.

## 9. What I need from you

1. **Re-download** `2018-4` and the real `2016-8` (and confirm `2019-3`/`2019-4` should simply be relabelled). These are the only missing cuts that exist at the source.
2. **Install permission** for `openpyxl` and `xlrd` (needed for `pandas.read_excel` on `.xlsx` and `.xls`). CLAUDE.md names them but they are not installed, and rule 8 says to ask. I used a stdlib reader for headers and sheet names only; it must not be used for real parsing.
3. **Where to go next on gaps**: (a) check prior-year columns and the "…сараар" sheets to see whether 2023 is fully recoverable, or (b) accept the 2022 hole and scope the monthly trade panel to 2016 to 2021 and 2024 onward.
4. **Whether to read the NSO monthly price panel** as the main Cut B price source in place of the 35-month weekly data.
5. Whether to extract the four "dynamic" archives.

## 10. What could be wrong with this report

- I read titles and header rows only, and never reconciled any totals. Nothing here shows the cumulative figures are internally consistent or unrevised.
- "Declared period" comes from Appendix 1 only. If a file's other appendices are from a different cut, I would not have seen it.
- Layout claims come from sampled files (2016-12, 2019-12, 2020-12, 2023-12, 2025-12, 2026-10 for Appendix 6/7; sheet-name lists for all workbooks). Eras were not checked file by file for every table.
- My stdlib Excel reader was checked only by eye against known headers. A wrong cell read would show as odd header text, and I saw none, but it is not a tested parser.
- The NSO monthly panel figures in this report were plain row counts, not a quality check. Session 2 replaced them with a real check (`docs/session2_report.md`, section C). The "81% non-null" figure was misleading and is withdrawn.
- The `.xlsx` sheet dimensions I quote come from the file's own dimension tag, which is the same tag that makes `openpyxl` read-only mode report a 1x1 sheet when it is wrong. Treat row counts as approximate.

## Reproduce

```
py -I scripts/build_inventory.py
py -I scripts/extract_gaali_archives.py
py -I scripts/build_gaali_coverage.py
```

Outputs in `data/interim/`: `inventory.csv`, `raw_sha256_before.csv`, `extraction_log.csv`, `extracted_inventory.csv`, `extracted/`, `gaali_coverage_long.csv`, `gaali_coverage_matrix.csv`, `gaali_coverage_matrix.md`.
