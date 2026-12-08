# Interview card: the national mutton forecast (M0) and the H5 control

## 1. What it does
It guesses how the national middle price of mutton will change in the next month, with a range meant to hold the true value four times in five. For November 2026 it says 20,803 MNT per kg, range 20,301 to 21,839, against 21,093 in October (`models/out/forecasts/mutton_national_2026-11.json`).

## 2. Why this method
M0 is a ridge regression on the calendar month, last month's price change and the MNT/USD change of 2, 3 and 6 months before the target. It was registered before any fit (`docs/preregistrations.md`). Alternative: M1, which adds the FAO world meat index. It is not published: H5 is a negative control, and no gain from the index was detected (a weak test).

## 3. Data and window
- NSO monthly average price of bone-in mutton, MNT per kg, 22 units, 2010-12 to 2026-10 (191 months, none missing). The target is the median of the 22.
- Bank of Mongolia USD/MNT, monthly mean. For November the model reads it up to September.
- Training for the November forecast: 189 months, 2011-02 to 2026-10.
- Known gaps: an unchanged price may be carried forward rather than observed. NSO may revise past months.

## 4. Baseline and result
All from `models/out/h5/summary.json`, 129 test months (2016-02 to 2026-10), walk-forward, one month ahead.
- **Best baseline:** seasonal naive (the change of the same month a year earlier).
- **M0 against it:** skill +0.44, 95% block-bootstrap interval +0.29 to +0.58. M0 beat the baseline.
- **80% ranges:** held the price in 76% of months (floor 60%), so slightly narrower than their name.
- **H5 (does the FAO meat index improve M0?):** skill -0.038, interval -0.077 to +0.001. The interval includes zero, only just, so the control passes. This is weak evidence: at a true 10% effect the interval still included zero in 46% to 68% of simulated runs.
- **November:** not scored.

**What may be said about November.** A one-month pre-committed forecast, committed on 2026-12-08: after November had ended, but before the official monthly November figure was known to the project. It is not a blind test, because weekly November prices were available at freeze time: they were already in the raw data, and weekly prices for the week of 2026-12-07 were displayed to the assistant for some aimags before the freeze. No model input used weekly data (`docs/notes/forecast_freeze.md`). One month is an anecdote.

## 5. How it could be wrong
- Leakage checks done: no shuffling; penalty and scaling fitted inside each training window; FX and FAO lagged at least 2 months.
- The best baseline was picked on the test months themselves, which favours the baselines slightly.
- The range width rests on the last 36 months of errors.
- No baseline combines season with last month's change. Part of M0's gain may come from that combination alone.
- A policy change or border closure is invisible to the model.
- The history is today's NSO file, not what was published at each past date.

## 6. Learned or assumed?
Learned: the coefficients, refitted each month. Chosen in advance: the columns, lags, penalty grid, baselines and pass rules. Nothing here says what causes a price move, and there is no forecast for any single aimag.

## 7. Hard questions
**Does the exchange rate drive mutton prices?** Not shown. M0 was compared with simple baselines, not with M0 without the exchange-rate columns, so their share of the gain is unknown. And a coefficient would not show cause.

**Why not deep learning?** 129 test months and about 190 training rows of one series. A model with many parameters has nothing to learn them from.

**If November lands inside the range, is the model right?** No. A correct 80% range misses one month in five, and a wrong one can easily hit once. The 129-month backtest is the evidence; November is a commitment kept on record.

## 8. The 30-second version
"A small regression on season, momentum and the exchange rate beat a same-month-last-year rule over 129 months, skill 0.44. Adding the world meat index showed no detectable gain, as we expected for mutton, though the test is too weak to rule out a modest effect. I committed a November forecast before the official monthly figure was known to the project. The month had already ended and weekly prices were available, so it is not a blind test, and it is only one month."

To reproduce: `py -I scripts/freeze_forecast.py --preview` (recomputes and prints, writes nothing; it refuses once the price table holds November)
