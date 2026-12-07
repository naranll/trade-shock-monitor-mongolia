# Session 2 report

Scope: tasks A to E from the session-2 brief. No modelling and no exposure features. Everything below is read from files; every script is in `scripts/` and every output is under `data/interim/`.

## 0. Read this first

**Integrity.** I hashed `data/raw/` before and after: 185 files, 0 changed. I also hashed `data/gaali-extracts/` (32 files) before and after: 0 changed. Nothing was installed.

**Five things that change decisions**

1. **`openpyxl` and `xlrd` are not installed, so `requirements.txt` cannot pin them.** I did not install them. Instead I wrote `scripts/xlsx_text.py`, a standard-library reader that returns every cell as raw text. It does what you asked for anyway (numbers as text, HS codes as strings, no `read_csv`), and the totals it produced reconcile with independent sources wherever I could test them (sections B5, B6, B8, E). It cannot read `.xls`, and 634 of the 777 files extracted from the 2016–2019 archives are `.xls`.
2. **The gaali extracts are in `data/gaali-extracts/`, not `data/raw/gaali-extracts/`.** I treated them as read-only. Please move them into `data/raw/` yourself if you want rule 1 to cover them.
3. **"One quantity unit per HS code" is false in the data.** 66 HS codes are reported in more than one unit within a year (74 in file 02). The real key is HS code × unit. The data-pipeline skill's test would fail on correct data (section B4).
4. **The NSO monthly price panel is much better than I told you in session 1.** The "81% non-null" figure was misleading: the empty cells are header rows. The 21 aimag series are 99.3% complete and 100% complete for 2024–2026. That turns Cut B from "conditional GO" into GO, with the caveats in section C.
5. **The livestock-loss series does exist but stops at 2017-12.** It is national only. The climate classifier stays NO-GO (section D).

**What I corrected in earlier work:** `docs/inventory_report.md` (the 81% claim, the `Улаанбаатар` "duplicate", the `Завхан` indentation) and three lines of `CLAUDE.md` (section A).

---

## A. Environment and CLAUDE.md

**`requirements.txt`** pins what is actually installed: pandas 2.2.3, numpy 2.5.4, python-dateutil 2.9.0.post0, pytz 2023.3.post1, tzdata 2023.3, six 1.17.0. `openpyxl`, `xlrd` and `et_xmlfile` appear only as comments, because there is no installed version to pin. I did not invent version numbers. `pyarrow 20.0.0` is installed here but I did not list it: CLAUDE.md says "cleaned parquet", which needs it, and you told me to ask first.

**CLAUDE.md edits (3 changes, nothing else touched)**
- Mutton now reads "2024-01 to 2026-11-30 (35 months)". The "Khovd reports flat values" claim is removed.
- New bullet: 2018-04 is missing at the source, so April and May 2018 stay fused.
- Same bullet: the files named 2019-3 and 2019-4 have swapped contents. **One wording point:** you asked me to say they were "relabelled in the interim folder". What is true is that the interim *tables* (`gaali_coverage_*.csv`) key each report on the period it declares, so they treat those two files correctly. The extracted copies in `data/interim/extracted/` keep their original names, and so does `data/raw/`. I wrote the sentence that way. If you want the extracted folders physically renamed, say so.

**Other stale statements I found but did not change** (you asked for three edits only):
- CLAUDE.md says file 07 "has 25 more rows". It has **111** more than file 05 (25 is only the 2025 difference; section B5).
- `.claude/skills/data-pipeline/SKILL.md` line 29 still says "flat-reporting aimags (Khovd)". The weekly mutton file has unchanged-week shares of 77% (Khovd), 76% (Khuvsgul) and 75% (Zavkhan), so Khovd is not special.
- `docs/data_audit.md` check 3 still says "2024-01 to 2026-10".
- The skill's test "one quantity unit per HS code" (see 0.3).

---

## B. Annual gaali extracts (`data/gaali-extracts/`, 32 files)

### B1. Classification

I classified every file by its header row only. All 32 files fit **exactly one** type. None fits none, none fits two. Full table: `data/interim/gaali_annual/classification.csv`.

| type | files | chunks (years) | rows in total |
|---|---|---|---|
| 01 total trade | 6 | 2016-17, 2018-19, 2020-21, 2022-23, 2024-25, 2026 | 11 |
| 02 by goods | 6 | same six chunks | 12,663 |
| 03 by country | 6 | same six chunks | 1,762 |
| 04 country then goods | 6 | same six chunks | 171,301 |
| 05 goods then country | 6 | same six chunks | 171,301 |
| 07 main-goods dynamics | 2 | 2016-21 and 2022-26 | 171,412 |

**One rule needed a fix.** Taken literally, your rule for 05 ("code and name come before Улс") also matches both 07 files. I added "and no Ангилал column" to rule 05. Without that, 07 would fit two types.

### B2. How the files were read, and one header problem

Numbers were read as text, commas stripped, and checked against a number pattern: **0 non-numeric cells**. HS codes stay strings: **every code is exactly 4 digits**. Names are trimmed of outer spaces (goods names carry a leading space in the source).

**File 04's header does not match its data.** The header lists a unit column (`Нэгж`) before the four number columns. In the data, columns 5, 6, 8, 9 (counting from 1) hold numbers and column 7 is empty. I read them as export quantity, export value, *(empty)*, import quantity, import value. That reading is checked in B5: it reproduces file 05 on all 171,301 rows. File 04 therefore has **no unit information at all**.

File 03's header lists two unit columns (export and import units) that are empty in every row. Per your instruction I also dropped 03's quantity columns from the working table, so only values (thousand USD) remain.

### B3. Chunk boundaries and row counts

For every type: **no year is split across two files, no year is missing between 2016 and 2026, and there are no duplicate keys** (once the key is right; see B4).

Rows per year:

| year | 01 | 02 | 03 | 04 = 05 | 07 |
|---|---|---|---|---|---|
| 2016 | 1 | 1,144 | 157 | 14,305 | 14,319 |
| 2017 | 1 | 1,123 | 163 | 15,233 | 15,242 |
| 2018 | 1 | 1,144 | 159 | 15,784 | 15,793 |
| 2019 | 1 | 1,142 | 155 | 15,954 | 15,961 |
| 2020 | 1 | 1,118 | 149 | 14,655 | 14,662 |
| 2021 | 1 | 1,137 | 162 | 15,750 | 15,758 |
| 2022 | 1 | 1,169 | 164 | 16,747 | 16,757 |
| 2023 | 1 | 1,168 | 163 | 16,506 | 16,517 |
| 2024 | 1 | 1,169 | 163 | 16,175 | 16,186 |
| 2025 | 1 | 1,180 | 163 | 15,650 | 15,675 |
| **2026 (Jan–Oct)** | 1 | 1,169 | 164 | 14,542 | 14,542 |

### B4. The key is HS code × unit

My first duplicate check (key: year, HS code, partner) found 6,564 "duplicates" in 05. They are not duplicates: the same HS code appears on several lines with **different units** and different numbers (for example 0106, live animals, once in heads `толг` and once in pieces `ш`). With the unit in the key, 04, 05 and 07 have zero duplicates.

| fact | file 02 | file 05 |
|---|---|---|
| distinct unit labels | 19 | 18 |
| (year, HS code) pairs reported in more than one unit | 635 of 11,955 | 622 of 11,949 |
| distinct HS codes with that property | 74 | 66 |
| rows with a blank unit | 8 | 0 |

File 02 still has 15 repeated (year, HS code, unit) keys: 2201 (water), 2207 (ethanol) and 3402 (detergents), all with unit `л`. The numbers differ (they are not copies), so I kept both lines. They are probably two sub-lines of the same 4-digit heading. For modelling, add same-unit lines together; never overwrite.

**Consequence for CLAUDE.md rule 4 and the data-pipeline test.** "Never sum quantities across HS codes" still holds. But "one quantity unit per HS code" must become "one quantity unit per (HS code, unit) line". Unit prices are comparable only within the same HS code and the same unit.

### B5. Do 04 and 05 hold identical data? Does 07 add anything?

**04 vs 05: identical.** Matched on year, partner, HS code and all four numbers: 171,301 rows in both, 0 only in 04, 0 only in 05, and the goods names are identical too. The only difference is column order, and 04 lacks the unit.

**07 vs 05: 07 adds nothing that is not derivable.** I matched on year, HS code, unit and all four numbers, ignoring partner names:

| | rows |
|---|---|
| in both | 171,198 |
| only in 07 | 214 |
| only in 05 | 103 |

- **103 of the 214 are one thing:** 07 keeps litre lines under two unit codes, `L` and `LTR`. File 05 already adds them under one `л`. The 214 "only in 07" rows contain 206 litre lines, which sum back to the 103 "only in 05" rows. For every one of the 93 groups where both sides can be compared, the sums are identical. The other groups differ only because the partner is spelled differently (for example `АHУ` vs `Америкийн Hэгдсэн Улс`). The affected codes are 2201, 3402 and 2207.
- **8 of the 214 are real extra rows**: lines with a blank unit, in 02 and 07 but absent from 04 and 05. Their total is 3.98 thousand USD imports and 0.13 thousand USD exports, all in 2016 except one in 2018.
- 214 − 103 = 111, which is the real row difference. CLAUDE.md's "25" is the 2025 difference only.
- `Ангилал` equals the first two digits of the HS code in **100%** of rows, so it adds no information.
- 07 uses a different set of unit codes (`U`, `KG`, `2U`, `NX`, …). I learned 20 aliases to 05's units from rows with identical numbers (listed in `s2_gaali_annual_checks.py`).

**What I keep and what I drop**
- Keep as the working set: **01, 02, 03 (values only), 05**.
- Drop: **04** (same rows as 05, no unit) and **07** (nothing beyond 05 except the 8 blank-unit rows, the L/LTR split, and the chapter column). The intermediate CSVs `04.csv` and `07.csv` are still on disk under `data/interim/gaali_annual/` as evidence. Delete them if you want a tidy folder.
- Columns dropped: 03's quantity and unit columns, 04's empty unit column, 07's `Ангилал`.
- I added a `source_row` column next to `source_file`, so any row traces back to its cell in the source.
- The 8 blank-unit rows: I did **not** merge them into 05. Whether to add them (about 4 thousand USD in total) is your call.

### B6. Reconciliation by year, exports and imports separately

Reference is file 01. Cells checked: 11 years × 2 flows × 5 tables = 110. **None differs by more than 0.5%.**

| table | largest difference vs 01 |
|---|---|
| 02 by goods | 0.14 thousand USD (0.000%) |
| 03 by country | 0.11 thousand USD (0.000%) |
| 04 = 05 = 07 | exports 2025 −0.384%, 2026 −0.255%; imports 2021 −0.047%, 2022 −0.025%, 2023 −0.066%, 2024 −0.035%, 2025 −0.146%, 2026 −0.367% |

All other years in 04/05/07 match 01 to 0.000%. Full table: `recon_year.csv`.

**The gap is one HS code: 9999.** It appears in 02 and 03 for 2021–2026 and in **none** of 04, 05 or 07. For every year, (03 total − 05 total) equals the 02 line for 9999 to within rounding. Examples: 2025 exports 60,279.17 vs 60,279.61; 2023 imports 6,116.33 vs 6,116.13 (thousand USD). The 9999 lines carry mixed units (kg, pieces, litres, megawatt, …) and no name, so I cannot say what they are. In file 03 the 9999 exports of 2025 and 2026 sit under Russia (`ОХУ`).

So the partner-level work (05) is short of the national totals by **up to 0.4% in the affected year-and-flow cells** (exports 2025 and 2026; imports 2021–2026) and by exactly 0 in 2016–2020. That is small, but it is not zero, and it hides one specific unclassified line.

Finer checks (flagged cells only, files `recon_partner.csv` and `recon_goods.csv`):
- **Partner totals, 03 vs 05, exact name match:** 3,524 (year, partner, flow) cells. 55 differ by more than 0.5%; only 23 of those by 1 thousand USD or more. The largest are Russia exports 2025 (−60,279.61, −100%) and 2026 (−45,483.32), Russia imports 2026 (−35,087, −1.1%), Czechia imports 2023 (−2,953.93, −15.7%). These are the 9999 lines landing under particular partners.
- **Goods totals, 02 vs 05, per (year, HS code, flow):** 23,910 cells. 256 differ by more than 0.5%. Only 9 differ by 1 thousand USD or more, and **all 9 are HS 9999**. The other 247 are at most 0.1 thousand USD, which is rounding on tiny cells.

### B7. Country-name lookup: proposed, **not applied**

**Nothing in the combined tables uses it.** Files: `country_lookup_proposed.csv` (all spellings) and `country_lookup_ambiguous.csv` (the ones for you to decide).

- 03, 04 and 05 use **one identical set of 226 spellings**, so partner totals matched exactly with no lookup at all.
- File 07 uses the same spelling for 196 of them and a **different spelling for 30**: 256 spellings in total, 226 countries.
- Latin look-alikes inside Cyrillic names are only **H and K** (for Cyrillic Н and К), in 10 names in 03/04/05 and 11 in 07. After H→Н and K→К, no Latin letter is left in any country name.
- I did not use fuzzy matching. I paired the 30 differing spellings by **identical numbers**: a 05 row and a 07 row with the same year, HS code, unit and four numbers belong to the same partner. 170,714 rows paired that way. Every 05 spelling pairs with exactly one 07 spelling, and no 07 spelling is also a 05 spelling of another country.

**Ambiguous: 11 entries need your decision** (evidence = rows paired by identical numbers):

| 07 spelling | pairs with the 03/04/05 spelling | evidence rows | issue |
|---|---|---|---|
| Доминикан | Доминик | 37 | The 07 name reads like the Dominican Republic, but its numbers are Dominica's. The Dominican Republic is `Бүгд Hайрамдах Доминикан Улс` in both files. **This is the one most likely to go wrong silently.** |
| Свазиленд | Эсватини | 116 | Same country, renamed in 2018. Which name to use is a policy choice. |
| Францын чөлөөт бүс | Францын өмнөд ба Антарктидын газар нутаг | 2 | The meaning of "free zone" is unclear. |
| Францын Гвиана | Гвиана | 1 | One row cannot separate Guyana from French Guiana. |
| Ногоон Хушууны Арал | Кабо-Верде | 1 | One row. A literal translation, so plausible. |
| Рождествийн арал | Зул сарын арал | 1 | One row (Christmas Island). |
| Сент-Лүси | Сент Люсиа | 1 | One row. |
| Фолкландын арлууд | Фолклендын Улс (Мальвины арал) | 1 | One row. |
| Гренада | Гренада Улс | 4 | Low risk: same name plus the word `Улс`. |
| Реюньон | Реюньон арал | 5 | Low risk. |
| Соломоны арлууд | Соломонын арал | 3 | Low risk. |

The remaining 19 pairings rest on 7 or more rows each and look like spelling differences. The biggest are `АHУ`↔`Америкийн Hэгдсэн Улс` (7,229 rows) and `Финлянд`↔`Финланд` (2,101). My rule did not flag `Дорнод Самоа`↔`Америкийн Самоа` (9 rows), which is a different *name* for American Samoa; take a glance at it.

### B8. 2026 is year-to-date, and I can say which months

The 2026 extract is **January to October 2026**. File 01's 2026 totals (exports 17,856,776.27, imports 10,969,945.49) equal the Appendix 1 totals of the raw `2026_first_10_months.xlsx` (17,856,776.268, 10,969,945.485). Never compare 2026 to a full year; compare it with the January–October cut of 2025 (the `2025-10` report). Only `recon_year.csv` carries a `period` column that marks 2026 as year-to-date; the combined tables simply have `year = 2026`, so whoever builds the clean tables must add the label.

---

## C. NSO monthly price panel (43 goods by aimag)

File: `statics-center/ГОЛ НЭРИЙН ЗАРИМ БАРААНЫ ДУНДАЖ ҮНЭ…_0603.csv`, really an xlsx workbook with sheets `ГОЛ НЭРИЙН ЗАРИМ БАРААНЫ ДУНДАЖ` and `Metadata`. Prices are in **Mongolian tugrik** (Metadata: `Төгрөг`), average price, monthly, from the NSO consumer price survey, updated 2026-11-09. It is already in long format, so the "parse into long format" step is mostly cleaning.

Output: `data/interim/nso_prices/nso_prices_long.csv` (179,405 rows, **non-missing cells only**; missing cells are not written, which loses nothing because the full grid is 27 geographies × 43 goods × 191 months).

### C1. Labels, and the "duplicate Улаанбаатар"

- **27 geography labels** = 4 region rows + 1 `Улаанбаатар` group row (code 5) + 21 aimags + 1 `Улаанбаатар` unit row (code 511).
- **The duplicate is a header, not a second copy.** The unindented `Улаанбаатар` (code 5) has **0 values in 8,213 cells**. All Ulaanbaatar data is under the indented one (code 511), **8,213 of 8,213 filled**. Likewise the four region rows are completely empty. So "merging" means dropping the header rows and keeping code 511. There is no conflict to resolve.
- **`Завхан` has no leading spaces; the other 20 aimags do.** Anyone filtering aimags by indentation would silently lose Zavkhan. I identified aimags by exclusion (not a region, not Ulaanbaatar), which gives exactly 21.
- 43 goods. Leading spaces trimmed. Latin `Y` in `Yхрийн мах` (twice) and `Yзэм` replaced by Cyrillic `Ү`. `Янжуур тамхи,  …` has a double space, normalised.
- **Units:** the file has no unit column. The unit is part of the good's label (`…, кг`). I wrote a 43-entry lookup by hand in `s2_nso_price_panel.py`. **8 goods state no unit** in their label, and I left the unit blank rather than guess: `Гар нүүрийн саван`, `Эдийн саван`, `Гуанзны хоолны үнэ`, `Шүдэнз, толгой, ОХУ`, the two `Янжуур тамхи` lines and the two haircut lines.

### C2. Non-null months and longest gap

Per good and per aimag, in `coverage_by_good.csv`, `coverage_by_aimag.csv` and `coverage_by_series.csv` (903 series = 21 aimags × 43 goods).

- 0 series are empty. **882 of 903 are complete (191 of 191 months).**
- **Longest internal gap: 0 months in every series.** There is no hole anywhere.
- The 21 incomplete series are all **sweet pepper** (`Амтат чинжүү`), which starts in 2016-01 in every aimag (61 leading months missing, 130 present).
- In **2024-01 to 2026-10 (34 months), every series is 100% filled.**
- Every aimag has the same pattern (191 months for 42 goods, 130 for sweet pepper), so there is no aimag-specific gap either.

### C3. Filled does not mean measured: price stickiness

I checked this because a panel this complete deserves suspicion. Many series are step-like.

- The median series has **57% of month-to-month changes exactly zero**.
- **599 of 903 series have a flat run of 12 months or more; 231 have one of 24 or more.**
- The flattest goods: fuel wood (a 130-month run, about 10.8 years), haircuts (86–91 months), cement (50), bread (48), canteen meals (49).
- The least sticky are the ones you care about: **mutton 16% of changes are zero (longest flat run 10 months)**, cow's milk 21%, beef (bone-in) 23% (longest run 54 months in some aimag), goat meat 26%. First-grade flour is 58% (longest run 36).

I cannot tell a carried-forward value from a price that really did not move. For mutton the question hardly matters; for flour and most processed goods, a model on month-to-month changes will see mostly zeros.

### C4. Level shift around 2022-08

The file's metadata cites an NSO order dated 2022-08-19 for the price methodology. So I tested whether anything jumps at 2022-08.

Method: for each good, take the median across aimags of the month-on-month log price change; ask how unusual 2022-08 is among that good's own ~190 months (a distribution-free rank test; my first attempt used a MAD z-score and failed because many goods are flat, so the scale is 0). Then repeat after removing seasonality (subtract the median change of the same calendar month in other years). The baseline for "unusual" is all other months of the same good (placebo months).

| | raw | seasonally adjusted |
|---|---|---|
| goods flagged at 2022-08 (own top 2% of months), of 43 | 7 | 8 |
| a typical other month flags (median / 95th pct / max) | 0 / 3 / 13 | 0 / 2 / 13 |
| 2022-08 is above this share of the other 183 months | 99% | 99% |
| average over goods of the median change at 2022-08, in log points | −0.055, about −5% (rank 2 of 190) | −0.047, about −5% (rank 2 of 190) |
| goods with a positive change / exactly zero | 5 / 22 of 43 | |

So **2022-08 really is unusual**. But the shape matters. The jump is **downward** and concentrated in produce. Median aimag price change in log points (and roughly in percent): cabbage −0.66 (−48%), potatoes −0.47 (−37%), sweet pepper −0.25 (−22%), carrots −0.23 (−20%), tomatoes −0.18 (−16%), onions −0.13 (−12%). Seasonal adjustment barely changes these (cabbage −0.60, potatoes −0.43), so a normal August harvest drop does not explain them. Prices reversed a **June–July 2022 spike**: national median cabbage ₮4,000 in June and ₮4,298 in July against ₮2,300–2,600 in the same months of 2021 and 2023, then ₮2,445 in August. Mutton and first-grade flour pass through August 2022 smoothly. Paths: `price_paths_2021_2024.csv`.

**Conclusion (smaller honest version):** I find **no panel-wide level shift** at 2022-08. I find a **transient produce spike that reverses at that date**. That fits a real price event. It also fits a measurement change, and my test **cannot separate the two**. One goods line (bread, +2.8%) shows a small step. The weekly data start in 2024, so they cannot help for 2022.

### C5. Reconciliation: 2024-01 to 2026-10, NSO monthly vs the monthly mean of data.mn weekly

34 months × 21 aimags; aimag names matched exactly in all three weekly files (0 unmatched either way). Weekly values are averaged within the calendar month of their date (median 4 weeks per month). Baseline: "the weekly mean equals the NSO price" (difference zero).

| weekly series | NSO good it is matched to | pairs | r, levels (pooled) | r, monthly change (pooled) | mean abs diff ₮ | mean abs diff % of NSO | mean signed diff % |
|---|---|---|---|---|---|---|---|
| mutton | Хонины мах, ястай | 714 | 0.959 | 0.801 | 782 | 5.4% | +2.5% |
| beef | Үхрийн мах, ястай | 707 | 0.946 | 0.719 | 1,492 | 9.0% | +8.2% |
| beef | Үхрийн мах, гуяны цул | 707 | 0.945 | 0.610 | 1,489 | 7.6% | −4.2% |
| flour | Гурил, 1-р зэрэг | 711 | 0.739 | 0.365 | 207 | 6.9% | −5.9% |
| flour | Гурил, 2-р зэрэг | 711 | 0.446 | 0.055 | 560 | 26.0% | +25.0% |

Within a single aimag, the median correlation of levels is 0.986 for mutton (worst aimag 0.806) and 0.975 for bone-in beef. Pooled levels are inflated by the shared trend, so look at the "monthly change" column: **mutton tracks well (r = 0.80), beef moderately, flour poorly.**

**Caveats:** the weekly files do not say which product they price. I matched by name, and for beef and flour two NSO goods are plausible, so I show both. The weekly beef sits between the two NSO beef products (+8.2% and −4.2%), and weekly flour matches first-grade flour much better than second-grade. Treat the matching as a hypothesis, not a fact. Timing also differs: NSO's survey day inside the month is unknown.

---

## D. The NSO files saved as `.csv`

10 of the 13 files in `statics-center/` are xlsx workbooks. The other three (`hay-harvest…`, `livestock-by-species…`, `livestock-total…`) are real text files. All ten workbooks have a `Metadata` sheet, which is where unit and frequency come from. Profile: `data/interim/nso_tables/profile.csv`.

| table | start..end (non-empty) | frequency | unit | notes |
|---|---|---|---|---|
| Air temperature by station | 2005-01..2026-10 | monthly | °C | 4 indicators (mean, 1981–2010 normal, absolute max, absolute min); 29 stations |
| Key goods average price, by aimag/capital | 2010-12..2026-10 | monthly | tugrik | section C |
| **Imports of key goods (cumulative)** | 2011-01..2026-10 | monthly, **cumulative within the year** | thousand USD for values; quantity unit sits in the good's label | 48 goods; Metadata says the series starts in 2005, the data start in 2011 |
| Ulaanbaatar weekly food and fuel prices | 2021-01-06..2026-11-30 | weekly | tugrik | 31 products; **Ulaanbaatar only** |
| **Disasters and losses (cumulative)** | 1996..2026-10 | annual labels for 1996–2013, monthly cumulative labels from 2009 (they overlap 2009–2013) | mixed (the `Metadata` unit says "бусад"); each indicator's unit is in its label | 10 national indicators |
| Precipitation by station | 2005-01..2026-10 | monthly | mm | 29 stations |
| CPI by group | 2006-01..2026-10 | monthly | % (index) | 14 groups × 3 base years (2015=100, 2020=100, 2023=100); never mix bases |
| Weekly food and fuel prices by aimag | 2024-01-02..2026-11-30 | weekly | tugrik | 12 products; 21 aimags + 4 region rows that are completely empty; same source as data.mn. Filled share of aimag cells: mutton 100%, beef 98%, flour 99%, cow's milk 99%, goat meat 83%, bundled hay 42%, Аи-80 34%, Евро-92 2% |
| Snowstorm days by station | 2020-03..2026-10 | monthly | count | 29 stations + regions + a national row; only 34% of cells filled |
| **Exports of key goods (cumulative)** | 2011-01..2026-10 | monthly, **cumulative within the year** | thousand USD for values | 33 goods |
| hay harvest, livestock by species, livestock total | per session 1: 1960–2025, 1970–2025 | annual | not re-checked this session | real CSV files |

**Does the exports table list meat?** Yes, but only some of it. Four lines: **frozen beef** (`Үхрийн хөлдүү мах`), **horse meat** (`Адууны мах`), **livestock by-products** (`Малын дайвар бүтээгдэхүүн`) and **small-livestock stomachs** (`Богийн өлөн гэдэс`), each with quantity in tonnes. **There is no mutton or goat meat line.** The other livestock lines are hides, wool, cashmere and horse hair. For mutton exports use HS lines from the gaali partner table instead.

**Does the disasters table include livestock deaths?** Yes, with limits. The indicator is **`Хорогдсон, устгасан мал, амьтан (мян.толгой)`**: livestock and animals that **died or were destroyed**, in thousand heads, **national total only** (source: Emergency Management General Agency).
- Annual values for 1996–2013, and monthly cumulative values for 2009-01 to 2017-12.
- **Empty from 2018-01 to 2026-10**, although other indicators in the same table (deaths of people, damage, fires, floods) run to 2026-10.
- Largest values: 2010 = 9,735.5 thousand head, 2001 = 3,591, 2000 = 2,404, 2002 = 2,135, 2017 = 539.1.
- "Destroyed" suggests culling as well as weather deaths, so it is not a pure dzud-loss measure.
- It cannot be split by aimag. Session 1's statement "the national loss series ends in 2017" is confirmed.

**Does the weather table list stations, and how many?** Yes, by name. **29 distinct station names** in each of the three weather tables (temperature, precipitation, snowstorm days), including `Улаанбаатар`. The raw label counts differ (33, 30, 35) because of extra rows: 4 region rows (almost empty), a national total row in the snowstorm table, and a space-padded duplicate `Улаанбаатар` label in the precipitation and snowstorm tables. In the precipitation table the unindented label has 3 months and the indented one 260 months, and the 3 shared months are identical, so they are one station split across two labels.
- There are **no coordinates, elevations or station IDs**. Mapping stations to the 21 aimags is yours to do.
- Start dates differ: for mean temperature, 20 stations start in 2005-01, 7 in 2008-01 and 2 in 2009-05.

---

## E. Monthly sheets in 2023-year-end and 2024-12

Report only; I built no parser. `scripts/s2_e_monthly_sheets_check.py` is a throwaway check that counts months and sums values.

**Yes, they contain full monthly values.** All 12 months are present in every sheet.

| sheet | content | annual sum vs file 01 |
|---|---|---|
| 2023-year-end, `Экспорт сараар` | item × month, 515 item codes, long format with `YYYYMM`; **months with no trade have no row** | exports 15,186,897.42: exact |
| 2023-year-end, `Импорт сараар` | 1,087 item codes | imports short by 6,116.13 (−0.066%) |
| 2024-12, `8.1 хэсгээр сараар` | 20 HS section codes × month, both **2023 and 2024** side by side | exports exact (2023); imports −0.066% |
| 2024-12, `8.2 бүлгээр сараар` | 95 chapters × month, both years | same |
| 2024-12, `8.3 зүйлээр сараар` | 1,141 four-digit items × month, both years | same |
| 2024-12, `8.4 8 орноор сараар` | 4,804 eight-digit codes × month, 8 countries only | same |

- The import shortfall for **2023 is exactly the HS 9999 line** (6,116.13). For 2024 the shortfall is 6,278.78, of which 4,114.61 is HS 9999; I **cannot explain the remaining 2,164**.
- 2023 monthly totals from 2023-year-end and from the 2024-12 sheets agree **to 0.00** in every month, for exports and imports.
- 2024 export sums are 16.6 thousand USD (0.0001%) above file 01. I did not investigate.
- Sheet `8.4` covers **8 partner countries only**, so for a full partner split you still need file 05.

**The cumulative cuts and the monthly sheets disagree, by up to 2%.** I differenced consecutive 2023 cumulative reports (Appendix 1) and compared with the monthly sheets:
- most months agree within about 0.3% (every import month and every export month except two);
- **May 2023 exports: cut 5 − cut 4 = 1,221,956 against 1,195,388 in the monthly sheet (−2.2%)**;
- June+July exports: +1.0% (cut 7 − cut 5 against the two monthly values added).

The monthly sheets look like revised figures; the cumulative cuts are first releases. Monthly values made by **differencing preliminary cuts carry revision noise of up to about 2%** (exports) at the month level. Where a monthly sheet exists, prefer it.

**A lead for the 2022 hole (checked only at the total level).** Each report's Appendix 1 shows the prior year's cumulative figure next to the current one. For the 2022 cuts I hold (1–5 and year-end), the prior-year column of the matching 2023 report reproduces them **to the cent**. So those columns are unrevised copies. The 2023 cuts 7, 10 and 11 therefore give the missing **2022 cumulative totals for 7, 10 and 11 months**:

| 2022 cumulative | exports | imports (thousand USD) |
|---|---|---|
| first 7 months | 6,465,048 | 4,762,746 |
| first 10 months | 10,033,885 | 7,101,074 |
| first 11 months | 11,144,725 | 7,871,311 |

That changes 2022 from "one fused block of 7 months" to four pieces: June+July, August+September+October, November and December. Cuts 6, 8 and 9 stay missing, because 2023 has no cuts 6, 8, 9 to take a prior-year column from. I verified **only the totals**. Whether the same trick works for the partner and goods tables was not tested. Also, the sheet names of `2022-year-end.xlsx` do not say `сараар` (`8`, `8.1`, `8.2`, `8.3`, `export by item`, …); I did not open them, and they might hold 2022 monthly values.

---

## F. What this does to the audit go/no-go

| check | session 1 | now |
|---|---|---|
| Monthly price cut (36+ months, 3+ products) | conditional GO | **GO.** NSO panel: 21 aimags × 43 goods × 191 months, 100% filled for 2024–2026. Caveats: stickiness (C3), 2022-08 (C4), matching to weekly data (C5). |
| Climate classifier (annual livestock loss by aimag) | NO-GO until a proxy is accepted | **Still NO-GO.** The only loss series is national and stops in 2017-12. The aimag-level proxy remains the year-on-year change in head counts (1970–2025, from session 1), which mixes births, sales and deaths. |
| Supply-chain layer | not assessed | Partner × HS data complete for 2016 to Jan–Oct 2026, up to 0.4% short of national totals in some 2021–2026 cells because of HS 9999. Monthly values: reliable for 2023 and 2024 via the monthly sheets; 2016–2022 from cumulative cuts with the known gaps. |

---

## G. What I could not check

- **What HS 9999 contains.** Nothing in the files says.
- **Whether weekly data and the NSO monthly panel measure the same product.** The weekly files carry no product description.
- **Carried-forward values** in the NSO panel: unchanged and copied cannot be told apart.
- **The 2024 import shortfall of 2,164** in the monthly sheets.
- **Whether prior-year columns work below the total level** (section E), and whether `2022-year-end.xlsx` has monthly sheets.
- **The three real-CSV files** (hay, livestock) were not re-profiled this session.
- **The customs coal PDF, the first-8-months-2026 workbook and the gaali "files 03/04/05/07" under their CLAUDE.md names** are still not in `data/raw/`. The gaali extracts are now found, in `data/gaali-extracts/`.
- **`.xls` files** can only be peeked at (sheet names, header cells). Nothing in this session needed to read one fully, but 634 of the 777 files extracted from the 2016–2019 archives, and 32 raw files, are `.xls`. Reading the 2016–2019 monthly reports will need `xlrd` (decision 1) or a real BIFF parser.

## H. What could be wrong

- **My reader is hand-written.** Every cross-check I could run came out right: 04 = 05 on all 171,301 rows; 02 and 03 equal 01 to 0.000%; the 2026 totals equal the raw 10-month cut; the 2023 monthly sheets equal the 2024-12 sheets to 0.00. That is strong evidence, but `openpyxl` would be more trustworthy for future files. Dates stored as Excel serial numbers would come back as plain numbers.
- **The 04 column reading** is inferred from data, not from a spec. It is verified against 05 on every row, but only because 05 exists.
- **The 30-pair country map** rests on identical numbers. A coincidence on one row is possible, which is why I flagged every pair with 5 or fewer rows.
- **The 2022-08 test** looks at 43 goods × 7 months, so a few false alarms are expected. It detects jumps, not slow drifts, and a real 2022 price event would look the same as a methodology change.
- **Weekly-to-monthly matching** assumes the calendar month of the week's start date.
- **Revisions:** reports revise later. A cumulative cut and the year-end figure differ by about 0.02% in total (2023-12 exports 15,184,463 vs 15,186,897), and by up to 2% at the month level.
- I did not run any model. None of these results is a forecast.

## I. Decisions for you

1. **Install `openpyxl` and `xlrd`?** (needed for `pandas.read_excel`, `.xls`, and a pinned `requirements.txt`). Until then I use `xlsx_text.py`.
2. **Move `data/gaali-extracts/` into `data/raw/`?**
3. **Update the unit rule** in CLAUDE.md and the data-pipeline skill to "one unit per (HS code, unit) line".
4. **Country lookup:** decide the 11 entries in B7, most urgently `Доминикан` and `Свазиленд`.
5. **HS 9999:** keep it out of partner-level work (as now), or ask the source what it is.
6. **The 8 blank-unit rows:** add them to the working table from 02/07 or ignore them (about 4 thousand USD).
7. **Monthly price source for Cut B:** use the NSO panel as primary, with the weekly data as a cross-check?
8. **Gap-fill:** shall I test the prior-year trick below the total level and open `2022-year-end.xlsx`?
9. **Climate classifier:** accept the head-count proxy, look for a post-2017 source, or cut it from scope?
10. **Update** `docs/data_audit.md` and the skill's Khovd line?

## J. Files and how to reproduce

Run from the repo root, in this order, with `py -B -I`:

| script | produces |
|---|---|
| `scripts/s2_gaali_annual_combine.py` | `data/interim/gaali_annual/{01,02,03,04,05,07}.csv`, `classification.csv`, `combine_log.txt` |
| `scripts/s2_gaali_annual_checks.py` | `recon_year.csv`, `recon_partner.csv`, `recon_goods.csv`, `diff_07_vs_05_*.csv`, `country_lookup_*.csv`, `checks_log.txt` |
| `scripts/s2_nso_price_panel.py` | `data/interim/nso_prices/*` |
| `scripts/s2_nso_tables_profile.py` | `data/interim/nso_tables/*` |
| `scripts/s2_e_monthly_sheets_check.py` | printed output only |
| `scripts/xlsx_text.py` | helper used by all of the above |

Integrity baselines: `data/interim/raw_sha256_before.csv` (session 1), `raw_sha256_session2_before.csv`, `gaali_extracts_sha256_before.csv`.

I did not write the tests or the data-dictionary entries that CLAUDE.md's definition of done asks for, and I did not touch `docs/data_audit.md`, `docs/notes/` or any model card. This session produced checks and interim tables, not `data/clean/` outputs. Nothing is committed.
