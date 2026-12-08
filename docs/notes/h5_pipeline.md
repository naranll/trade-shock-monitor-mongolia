# Slice 1, part 2: the H5 pipeline (built, not run)

2026-12-08. The real H5 has **not** been run. Everything below was tested on synthetic data only.

## What was built and why

- **`models/regress/baselines.py`** holds the three baselines of Amendment 2, items 1-3, and the best-baseline choice of item 10.
  - The baselines are last value (forecast 0), seasonal naive (the change one year earlier, looked up by calendar month) and AR(1) (least squares on last month's change, refitted every month).
  - Each is a *forecaster* in the sense of `models/validation.py`. It therefore runs in the same walk-forward as M0 and M1, on the same 129 test months, and its 80% interval comes from its errors on the same 36 inner months (item 8).
  - Least squares and the fold rule are called from `validation.py`, not copied.
- **`scripts/run_h5.py`** is the one real run.
  - It builds the national median of all 22 units, cuts FX and FAO at the origin (2026-10), and refuses any sample other than the registered one: 2011-02 first row, 129 test months from 2016-02 to 2026-10.
  - It scores M1 against M0 with `power.score_pair`, the same function whose error rates the power simulation measured, and scores the three baselines.
  - It writes `predictions.csv`, `summary.json` and `report.md` to `models/out/h5/`.
  - **The gate.** It reads no data until every check passes. It refuses:
    - without `--approve-real-run`;
    - until the check 2.2 level is registered (`USEFUL_LEVEL_SOURCE`);
    - if git cannot be read, or the tree is dirty;
    - if the frozen files differ from the power simulation's hashes (Amendment 3, item 18);
    - if `models/out/h5` or a half-finished `models/out/h5.partial` exists.
  - The real run always reads `data/clean` and writes `models/out/h5`. A dry run may never write under `models/out`.
  - Outputs go to a `.partial` folder and are renamed only when complete.
  - It records the commit, the sha256 of the code and of each input file, and the hash comparison.
- **`--dry-run`** runs the same pipeline on synthetic tables shaped like the clean files (22 made-up units around one synthetic price). It writes to `scratch/h5_dryrun/`.

**Baseline.** For H5 the reference model is M0. For check 2.2 it is the best of the three baselines.

## Open point before the real run

Section 2.2 does not say which interval level decides "useful", nor that "excludes zero" must mean *above* zero. The code uses 95% and requires the lower bound above 0, following the plan's `ci95`. The real run refuses to start until an amendment registers this choice and `USEFUL_LEVEL_SOURCE` in `scripts/run_h5.py` names it.

## What was checked

- `py -I -m pytest tests/test_baselines.py tests/test_h5_outputs.py -q`: all pass.
- **Baselines:** they match hand values on toy series and leak nothing from future months.
- **The saved summary:** it equals a recomputation from `predictions.csv` with the registered numbers written out.
- **No late driver data:** no FX or FAO value later than two months before the target moves any forecast, and months after the origin change nothing.
- **The gate:** it refuses before reading any data.
- **Deliberate bugs caught:**
  - seasonal naive 11 months back (a baseline test fails);
  - the control judged at 96.7% instead of 95% (the run's own cross-check against `score_pair` stops it).
- **Dry run:** it took 2.2 s and gave 129 test months, origin 2026-10, and the frozen code equal to the hashes from the power run.

## What could be wrong

- Synthetic data shows that the code does what the registration says, not how mutton behaves.
- The interval level of check 2.2 is not registered (see above).
- The failure rule for coverage below 60% (widening the intervals) applies to the published forecast. It is reported here, not carried out.
- The FAO file is one vintage (December 2026), so past values include later revisions (section 0).
