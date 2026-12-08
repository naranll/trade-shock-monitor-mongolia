# Interview card: walk-forward harness

## 1. What it does
It tests a forecast the way it would have been used: stand at a past month, learn only from earlier data, predict the next month, move on. It then asks whether one model's errors are smaller than another's by more than luck.

## 2. Why this method
Prices are ordered in time, so the test must never train on the future. The alternative, shuffled cross-validation, was rejected because it lets later months help predict earlier ones and makes results look better than they would be live.

## 3. Data and window
No results yet. Planned for mutton: NSO national median price (MNT per kg), Bank of Mongolia MNT per USD, FAO meat index. 189 usable rows (2011-02 to 2026-10), first window 60, 129 test months. All 22 units are present in every month.

## 4. Baseline and result
**No result.** Nothing has been fitted to real prices. H5 compares M1 (with FAO) against M0 (without). Usefulness compares against seasonal naive, last value and AR(1), which are not written yet.

## 5. How it could be wrong
- Checked by tests: no forecast changes when later data change; scaling and penalty use training rows only.
- The penalty rests on 36 months and the 80% interval on 36 errors.
- The bootstrap ignores uncertainty from fitting.
- The FAO file is one vintage (December 2026), so past values include later revisions.

## 6. Learned or assumed?
Assumed and fixed in advance (see the pre-registration): lags 2, 3 and 6, the penalty grid, block length 6. Learned at each origin: coefficients and penalty.

## 7. Three hard questions
**Why ridge and not deep learning?** The first window has 60 rows. A network has far more freedom than that can pin down, and the question is whether three extra columns help, which a linear model answers directly.

**If FAO terms improve the forecast, does the world price cause the Mongolian price?** No. It shows the FAO series carries information the other columns do not. A shared cause or shared trend could produce the same result, which is why there are negative controls.

**Why believe the intervals?** Not without checking. Their coverage is counted on the test months, and the pre-registration says what happens below 60%.

## 8. The 30-second version
"Every forecast uses only data available at the time. I compare models on 129 one-month-ahead forecasts and bootstrap in six-month blocks, because neighbouring errors are related. The rules were written down and committed before any model saw the prices."

To reproduce: `py -I -m pytest tests/test_features.py tests/test_validation.py -q`
