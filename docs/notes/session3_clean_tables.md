# Session 3: what each cleaning step dropped or changed

Plain English, one line per decision. Counts are from `notebooks/01`-`04`.

**gaali trade tables**
- Kept files 01, 02, 03 (values only) and 05. Dropped 04 (same 171,301 rows as 05, no unit) and 07 (nothing beyond 05 except 8 blank-unit rows and a split of litre units). Rule 4.
- 02: dropped **8 rows with a blank unit** (3.98 thousand USD imports, 0.13 exports; 2016 and 2018). 12,663 -> 12,655 rows.
- 02: added **15 pairs of lines** that share (year, HS code, unit) (codes 2201, 2207, 3402, litres): 12,655 -> 12,640 rows. Nothing lost: totals are unchanged.
- 02: HS 9999 kept and flagged `unclassified` (25 rows, 2021-2026). 05 has none; 03 contains it inside partner totals.
- 03: dropped the quantity and unit columns (they add across HS codes and units).
- 03 and 05: replaced Latin `H`/`K` by Cyrillic `Н`/`К` inside partner names (18,010 rows of 05 changed spelling; the 226 names stay 226).
- All tables: HS code kept as 4-character text, 2026 labelled `YTD Jan-Oct`, `source_file` and `source_row` added.

**NSO prices**: dropped 41,065 rows that belong to region and group-header geographies (no values), then **1,281 empty cells** (not filled); trimmed good labels; Latin `Y` -> `Ү`; 179,405 rows remain.

**NSO trade**: parsed the unit out of each label; blank cumulative cells stay blank (190 rows, one series); the monthly value is the difference of cumulative figures; nothing was dropped (30,780 rows in = out).

**FX**: dropped the time stamp; 5 calendar days are missing in the source and were not filled; five months are flagged partial.

**Not done**: FAO (raw file missing); good groups, polygon names and station-to-aimag are proposals only.
