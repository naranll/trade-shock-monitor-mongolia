# Slice 1, part 4, step A: freezing the November mutton forecast

2026-12-08. Code: `models/export.py`, `scripts/freeze_forecast.py`, `tests/test_export.py`. Output: `models/out/forecasts/mutton_national_2026-11.json` (written once, by the owner, from a clean commit, and committed straight away).

## What it does and why

The H5 run scored every model on 129 past months. In its check 2.2, M0 beat the best baseline (seasonal naive), and in check 2.1 its 80% intervals covered about 76% of outcomes. (H5 itself compares M1 with M0.) A backtest, however, is always open to the doubt that the method was tuned after seeing the answers. A **frozen forecast** removes that doubt for one month. The forecast for November 2026 is written down and committed while the local NSO file still ends in October, and it is scored afterwards. It is never redone.

What is frozen:

- **M0**, the published model. Amendment 4, item 20 publishes M0 because check 2.2 found it useful. The script reads that from `models/out/h5/summary.json`. If the summary said "not useful", the best baseline would be published instead.
- **The three baselines** (seasonal naive, last value, AR(1)), so the score can be read against them.
- **Not M1.** H5 is a negative control, and the FAO meat index stays out of the published forecast.

How it is made:

- **Data.** Every row up to the origin, October 2026. That is 189 months, 2011-02 to 2026-10. These rows are the H5 table itself, and the script checks they are equal.
- **Penalty.** Chosen by the registered blocked cross-validation on the last 36 months.
- **80% interval.** The point forecast plus the 10th and 90th percentiles of the 36 validation errors (Amendment 2, item 8). For M0 these are the errors at the chosen penalty. Each baseline uses its own errors on the same 36 months, and AR(1) is refitted for each block (Amendment 4, item 21).
- **Prices in MNT/kg.** The model forecasts the log change. Prices are the October national median times exp(change), so the price is a median-type forecast, not a mean.

What November's forecast uses:

- October's price change.
- The MNT/USD change of September, August and May.
- The calendar month.

Nothing after October reaches it. Every input is cut at the origin first, and the tests change later values (and October's exchange rate) to show they move nothing.

## The refusals, in the order the code runs them

1. The Git tree is not clean (the file must name the commit that made it).
2. The target file is in the Git history, even if it was deleted. A forecast frozen once is never made again.
3. The H5 summary is not from the real run.
4. The published model failed check 2.1. The failure table then asks for wider intervals, which would need an amendment first.
5. The target file exists on disk.
6. The prices file already holds November (or later).
7. Any data file differs from the one H5 evaluated (sha256).
8. The model code differs from what H5 ran (`features.py`, `validation.py`, `baselines.py`, `run_h5.py`).
9. The training rows are not the H5 table.

Steps 1-5 run before any data file is read.

**How the file is written.** The file is first written in full to a temporary file, then linked to its final name. The link fails if the name exists, so an existing frozen file is never touched, and a write that breaks part-way leaves nothing under the final name.

**Commit at once.** The freeze is recorded by Git, not by the script. Until the file is committed, nothing shows it existed.

**Preview.** `--preview` runs the same computation and prints it. It writes nothing and is allowed on a dirty tree, so new code can be checked before it is committed. Being deterministic, the preview and the freeze give the same numbers on the same data and code.

**What is not proven by code.** The script checks that the local prices file ends at October. It cannot check that NSO had not published November somewhere else. The commit time is the evidence of when the forecast was frozen.

## Scoring (later)

When NSO publishes November:

1. Compute the national median of all 22 units for 2026-11 with `features.national_median`. It raises if a unit is missing, so the actual is built exactly like the target.
2. Call `models.export.score_frozen(frozen, price, "2026-11")`. It gives each model's absolute error (in log change and in MNT/kg) and whether the actual fell inside its 80% interval. The boundary counts as inside, as in check 2.1.

The change is measured from the October price stored in the frozen file, so a revision of October does not move the score.

**One month is one draw.** An 80% interval misses one month in five when it is right, so a miss proves nothing and neither does a hit. The frozen forecast is a commitment device, not a test. The test of the method is the 129-month backtest in the H5 run.

## Baselines

- **Seasonal naive** is the best baseline from check 2.2, and the reference M0 beat.
- **Last value** (no change) and **AR(1)** are frozen next to it.

## What was checked

- `py -I -m pytest tests/test_export.py -q`: 32 tests, all synthetic (a dry run of `scripts/run_h5.py` stands in for the real H5 output).
- **M0.** A test rebuilds the 36-month folds, the tie rule (larger penalty) and the 10th/90th percentiles by hand, and compares the penalty, point and interval. It still uses `validation.ridge_fit` for each fit, so the ridge formula itself (grid, scaling, unpenalised intercept) is covered by `tests/test_validation.py`, not here.
- **Baselines** are checked independently: seasonal naive is the change of 2025-11, AR(1) is `np.polyfit` on every row, and last value is 0.
- **Rows used.** Dropping the first or the last (October) training row changes the forecast.
- **Read from the summary.** The H5 status and the published model are read from the summary: a test changes the summary and sees the file change. M1 named as the best baseline is refused, and so is a published model that failed coverage.
- **Never twice.** A second freeze refuses and leaves the file byte for byte unchanged. A target file already in Git history refuses, and so does a dirty tree, both before anything is written.
- **Deliberate bugs caught:**
  - final step `os.replace` instead of `os.link` (the overwrite test fails);
  - fitting without the October row (the M0 and baseline hand checks fail).

## What could be wrong

- **One month.** A single month cannot confirm or reject the interval's calibration.
- **Revisions.** NSO may revise October when it publishes November. The score uses the frozen October price, so the scored change can differ from the change in the new release.
- **Width from 36 months.** The interval's width comes from the last 36 months' errors only. If November is calmer or more volatile than those three years, the width is off in that direction.
- **Shocks outside the model.** If November moves because of something the model cannot see (a policy change, a border closure), the error says nothing about the method.

## Disclosure: weekly price data in hand at freeze time (added 2026-12-08)

- Weekly November 2026 mutton prices were already in the project's raw data before the freeze: data/raw/data-mn weekly mutton file (last rows 2026-11-30) and the NSO weekly aimag price file in data/raw/statics-center (timestamp 2026-12-03, sha256 59213F8E7C66D4B49578553E647E4B18D291C8A71D1E655589A778FA25DBED46; latest week not checked).
- A later NSO weekly file dated 2026-12-08 (an Excel workbook saved with a .csv name, covers 2026-11-02 to 2026-12-07, sha256 not recorded) was kept outside the repo. Weekly mutton prices for the week of 2026-12-07 were displayed to the assistant for some aimags before the freeze was run.
- No model input used weekly data. M0 used monthly prices to 2026-10 and FX through 2026-09; the code was fixed before the freeze.
- The monthly target comes from the NSO monthly price workbooks (nso_prices_monthly.parquet, ends 2026-10). Whether the official monthly November figure is published yet: not checked.
- Description: pre-committed one-month forecast, committed before the official monthly figure was known to the project. It is not a blind test, because weekly November prices were available at freeze time.
