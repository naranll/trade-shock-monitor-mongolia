# Slice 1 plan

Approved by the owner on 2026-12-08, with the changes listed in section 1. `docs/preregistrations.md` governs: where this plan and that file disagree, that file wins.

## 0. Scope

1. A power simulation, run before any real H1-H5 test.
2. The pre-registered setup for mutton (H5, a negative control).
3. An exploratory aimag-level mutton forecast for the dashboard.
4. One JSON export and one page: the Home view (aimag map and three-column layout, section 7).

Slice 1 has no PCA, clusters or stress classifier. Those are later slices with their own amendments.

## 1. Changes made at approval

- All nine amendment rows accepted. A failure-table row for "H5 wholly below zero" is added.
- Amendment 2 also records the FX start (2010-01), the 129 test months, and that no real fit has run.
- Time 10 power-simulation replications before choosing the count. Use at least 1000 for the effect-0 cell if time allows.
- The JSON contract gets a per-unit quality field: share of zero-change months in the last 36.
- The `ts-validation` skill and `CLAUDE.md` are updated.
- Vite, React, TypeScript and ECharts are approved, installed only at part 4, with pinned versions.
- The owner makes the commits. Work stops after each step with a file list and a suggested message.
- Changed by the owner on 2026-12-08, after approval: slice 1 may show the aimag map and a three-column layout, not one chart only. The Partners view is not added to slice 1 by this change.

## 2. Risks against the pre-registration

- **Skill file conflict.** The old `ts-validation` defaults (MAE, 90%, 18 months) are not the pre-registered rules (MSE, 95% / 96.7%, 60 months).
- **Simulation calibration.** The power simulation uses assumed values only. Nothing is estimated from real prices.
- **Smoke testing.** Trying the code on real mutton is already running the test. All development uses synthetic data.
- **Order of parts 2 and 3.** Aimag forecasts reveal how the national series behaves, so part 3 comes after the H5 run.
- **Changes after H5.** The same code tests H1-H4. It is frozen at a commit before H5 and changed afterwards only by amendment.
- **Dashboard forecast.** If M0 is not useful (check 2.2), the best baseline is published. The FAO meat index stays out of the dashboard forecast.
- **A weak control.** If power is low, "H5 passes" says very little. Part 1 measures how little.

## 3. Shared code

Files: `models/validation.py`, `models/features.py`, `tests/test_validation.py`, `tests/test_features.py`. Ridge is written in numpy: no new Python dependency. How to learn each function: `docs/notes/slice1_shared_code.md`.

## 4. Part 1: power simulation

Files: `models/power.py`, `scripts/run_power_sim.py`, `notebooks/06_power_simulation.ipynb`, `tests/test_power.py`, `models/out/power/`, a note and a card.

- Price, FX and FAO series are all synthetic.
- Effect sizes: share of M0's error variance that FAO could explain if the coefficients were known: 0, 1, 2, 5, 10%.
- Noise cases: normal; many zero changes; fat tails with a volatility break.
- Output per cell: how often the 96.7% lower bound is above zero, and how often the 95% interval is above, includes or is below zero. At effect 0 this is the false positive rate.
- Replications: time 10 first. Then choose the count, with at least 1000 for each effect-0 cell if time allows.
- Functions: `simulate_series` (plot one draw at 0 and 10%), `run_one_replication` (step through one pass/fail decision), `pass_rates` (rebuild one cell from the saved runs).
- Tests: a fixed seed reproduces results; effect 0 has zero FAO coefficients; a large sample recovers the stated effect size; no function reads `data/clean`.
- Could be wrong: this is power under assumed worlds, not Mongolia's. An effect at other lags would be harder to detect.

## 5. Part 2: mutton, H5

Files: `models/regress/baselines.py`, `scripts/run_h5.py`, `notebooks/07_mutton_h5.ipynb`, `tests/test_baselines.py`, `tests/test_h5_outputs.py`, `models/out/h5/`, a note and a card.

- Reported: M1 against M0 (H5); M0 and M1 against the best of the three baselines (check 2.2); coverage and mean width of the 80% intervals.
- The run script refuses without an explicit approval flag and a clean Git tree, and records the commit hash.
- Functions: `seasonal_naive`, `last_value`, `ar1` (reproduce one month by hand), `run_h5` (recompute the skill score from the saved predictions).
- Tests: baselines match hand values on toy series; the saved summary equals a recomputation from the predictions; no FX or FAO value later than two months before the target is used.

## 6. Part 3: exploratory aimag forecast

Files: `models/regress/aimag_mutton.py`, `notebooks/08_aimag_mutton_exploratory.ipynb`, `tests/test_aimag_mutton.py`, `models/out/exploratory/`.

- One method for all 22 units, set by the national result: M0 if useful, otherwise the best national baseline. No per-aimag winner.
- One month ahead, origin 2026-10, target 2026-11, 80% interval, labelled exploratory.
- Function: `forecast_unit` (run one aimag, compare with last value).
- Tests: 22 units present; nothing after the origin is used; low <= point <= high.
- Could be wrong: flat prices can make intervals very narrow or lopsided. Coverage is reported per unit.
- The NSO file was updated 2026-11-09, so November prices may appear soon. The current vintage is kept; if November is already published at export time, the chart says so.

## 7. Part 4: export and page

Files: `models/export.py`, `tests/test_export.py`, `docs/json_contract.md`, `web/`.

One file, `models/out/web/mutton_forecast.v1.json`:

```text
schema_version
metadata
  generated_at, code_commit, label: "exploratory"
  good: {id, name_mn, name_en, unit: "MNT/kg"}
  forecast_origin: "2026-10", target_month: "2026-11", horizon_months: 1
  data_vintage: [{table, source_file, source_updated, last_month, sha256}]
  preregistration: {version, amendments, commit}
  method: {name, why_chosen, interval_level: 0.8, interval_method}
evaluation (national)
  n_test_months, methods: [{name, mse, mae, skill_vs_best_baseline, ci95}]
series: one per unit, plus national
  id (NSO geo_code; "national" for the median), name_mn, level
  quality: {zero_change_share_36m, n_changes}
  history: [{month, price_mnt}]
  forecast: {month, price_mnt, lo80, hi80}
  backtest: {n_test_months, coverage80, mean_width_mnt, skill_vs_last_value}
```

`quality.zero_change_share_36m` is the share of the 36 month-on-month changes ending at the forecast origin where the price is exactly the previous month's. `n_changes` is how many changes it rests on (36 unless a month is missing). A high share means the price may be carried forward, so a narrow interval there is less trustworthy.

Page: the Home view of `docs/design/inspo/notes.md`.

- A title bar, then three columns: summary and ranked list; Mongolia map by aimag (22 units); forecast panel. A bottom timeline of logged events over the national price.
- The map is the unit selector. The right panel can expand to show more detail.
- The forecast chart keeps what was approved: last 36 months of price, the forecast with its 80% interval, an "exploratory" badge and a "how this was made" link.
- The map and the timeline are descriptive. Neither shows that anything caused a price move.

- Functions: `build_payload`, `write_json` (trace one number from the chart to the parquet row).
- Tests: required fields present; no NaN; history equals the clean table; the quality share matches a recomputation; file hashes match; the TypeScript build passes.
- Manual check: screenshots at desktop and phone width.

## 8. Order and stop points

1. Amendment 2 draft and shared code. Owner commits (and commits the pending session 5 changes separately). **Stop.**
2. Power simulation. **Stop** to read the results.
3. Owner approves the real run. H5 runs once. **Stop.**
4. Aimag forecast. **Stop.**
5. Export and page. **Stop.**
