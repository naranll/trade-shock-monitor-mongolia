# Session 5: exchange rate back to 2010

**What changed.** `fx_monthly` now covers 2010-01 to 2026-11 (203 months, was 143 from 2015-01). The pre-registration requires a USD/MNT series from 2010-01 or earlier before any model is fitted.

**Method.** Unchanged: the monthly value is the plain mean of the daily rows in the month. Nothing is filled in.

**Choices**
- USD comes from `currency-rate-USD_2010.xlsx` for every month. The old USD file is only a cross-check.
- CNY has no file before 2015, so it is empty there, with 0 days.
- The table stops at 2026-11. The first seven days of December are in the USD file and are left out.
- Weekends before April 2011 are not filled.

**Compared with the previous table.** 60 months added. One value changed: USD for 2026-11, from 3599.28 (1 day) to 3604.36 (30 days). No CNY value changed.

**Checks.** All 4,318 days shared by the two USD files are identical, and so are the 142 monthly means for 2015-01 to 2026-10. Mean times days adds up to the daily rows, for both currencies.

**What could be wrong**
- The two USD files appear to be exports from the same source, so their agreement does not show the rates are correct.
- The rate type is not stated in the file.
- 2010-01 to 2011-04 average published days only. Carrying rates over the weekends instead would move the monthly log change by 0.05 percentage points on average and 0.18 at most (one-off comparison, not part of the tests). The typical monthly move in that period was about 1.45%.
- `partial_month` covers both currencies. For USD alone, use `n_days_mnt_per_usd`.
