---
name: data-pipeline
description: Parse, clean and test raw trade, price and weather files into data/clean. Use when loading gaali.mn xlsx, customs PDFs/workbooks, data.mn CSVs, or building the monthly panel.
---

# Data pipeline

Goal: turn messy raw files into small, tested, documented tables. Never edit `data/raw/`.

## Steps for every source
1. **Inspect first.** Print shape, columns, dtypes, 10 sample rows, and counts of nulls and duplicates. Write what you found into `docs/data_audit.md`.
2. **Write the parser as a pure function** in `src/` that takes a path and returns a DataFrame. No hidden state, no global paths.
3. **Normalise.**
   - Numbers: strip thousands separators (`1,646.90` becomes `1646.90`), convert to float.
   - Names: Cyrillic partner and aimag spellings vary. Use a lookup CSV (`src/lookups/partners.csv`, `aimags.csv`) and fail loudly on unmatched names. Never fuzzy-match silently.
   - Keys: HS code as a string, 4 digits, with leading zeros kept.
4. **Write parquet** to `data/clean/` with a data dictionary (`docs/data_dictionary.md`): column, type, unit, source file.
5. **Test** in `tests/`:
   - no duplicate keys (year, partner, HS code, unit)
   - no negative values
   - cleaned totals match the source's own total row (state the tolerance)
   - never add quantities across different units: the key of a quantity line is (HS code, unit), because one HS code is often reported in several units in a year
   - aimag count is 21 where Ulaanbaatar is excluded

## Source-specific notes
- gaali.mn extracts: values are thousand USD. File 04 holds the same rows as 05 but has no unit; file 07 adds nothing beyond 05. Keep 01, 02, 03 (values only) and 05. HS 9999 appears only in 02 and 03: keep it out of partner tables. Country totals in file 03 add quantities across units, so use only the value columns.
- `openpyxl` read-only mode can report a 1x1 sheet. Use `pandas.read_excel`.
- Customs PDFs: extract the table with `pdftotext -layout`, write it to CSV, and check it against the PDF's total row. Keep the page number in a comment.
- Weekly prices: record missing weeks and the share of unchanged weeks per aimag before aggregating to monthly. Aggregate with the mean of available weeks and also store the count of weeks used.
- Cumulative monthly releases ("first n months"): difference consecutive cuts to get monthly values, and test that months sum back to the cumulative figure.

## Output of a pipeline task
The parser, its tests passing, the parquet file, a dictionary entry, and a note listing every row dropped or changed and why.
