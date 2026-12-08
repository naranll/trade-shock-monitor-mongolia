# Pre-registration

Version 1, 2026-12-07. Committed before any forecasting model has been fitted to the NSO price series.

**How this file works.** After its first commit it is never edited in place. A change is made only as a dated entry in section 6 (Amendments), committed before the analysis it affects is run. Section 5 lists what the author had already seen when this was written.

## 0. Scope and timing

- **Forecast origin.** The origin is the last month with an NSO price (2026-10 at the time of writing). A feature may use only data published by the origin. FAO months and FX days after the origin are not used, even though the files contain them.
- **Data vintage.** The FAO file is the December 2026 release (data through 2026-11). Recent FAO months, meat especially, are revised in later releases, so results on this vintage are slightly easier than live forecasting.
- **FAO lag.** FAO features are lagged by at least 2 months. This is a robustness and transmission-time choice, not an availability limit, because FAO publishes about one month after the reference month.
- **Target.** The month-on-month log price change, delta-log p, of the national median across all 22 units in the NSO panel (21 aimags and Ulaanbaatar). Aimag-level results and results that exclude Ulaanbaatar are exploratory.
- **Horizon.** One month ahead for every pre-registered test. Longer horizons are exploratory.
- **Exchange rate.** The Bank of Mongolia USD/MNT series, monthly mean of daily rates, must start no later than 2010-01 before any model is fitted. The rate type is not labelled in the file and will be recorded in `data_sources.md`. If an earlier series cannot be obtained, an amendment will set the sample before the first fit.
- **Sample.** Initial training window of 60 months, expanding. The first forecast target is about 2016-02, which leaves about 130 forecast origins.

## 1. FAO index to Mongolian price

Model for each pair (ridge, penalty chosen on a fixed grid by blocked time-series cross-validation inside each training window only):

- **M0:** delta-log p on month-of-year dummies, delta-log p at lag 1, and the delta-log USD/MNT rate at lags 2, 3 and 6.
- **M1:** M0 plus the delta-log FAO sub-index (in USD) at lags 2, 3 and 6.

Lags are counted from the target month. M1 and M0 differ only by the FAO terms, so an FAO effect cannot come from the exchange rate.

| ID  | FAO index | NSO good                | Expectation                                                                                                                                        | Role             |
| --- | --------- | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| H1  | Cereals   | first-grade flour       | Positive, but weaker than for imported finished goods, because flour is milled domestically and the pass-through is mainly through imported wheat. | Confirmatory     |
| H2  | Sugar     | sugar (HS 1701)         | Positive.                                                                                                                                          | Confirmatory     |
| H3  | Oils      | vegetable oil (HS 1512) | Positive.                                                                                                                                          | Confirmatory     |
| H4  | Dairy     | loose milk              | About zero. Milk is mostly domestic.                                                                                                               | Negative control |
| H5  | Meat      | mutton                  | Weak or zero. Mutton is exported mainly to markets that do not follow world benchmarks (see below).                                                | Negative control |

- **Import check for H2 and H3 (done, recorded 2026-12-07).** In `nso_trade_monthly`, sugar and vegetable oil imports are non-zero in 120 of 120 months of 2016-2025. Both pass. The HS 1512 label for vegetable oil is inferred from yearly tonnage against `trade_by_hs`, not from an NSO definition.
- **Export destinations for H5 (done, recorded 2026-12-07).** For 2016-2025, from `trade_hs_partner`: HS 0204 (sheep and goat meat), Iran 71%, Hong Kong 9%, Uzbekistan 7%. Beef (HS 0201 and 0202), Russia 68%, Uzbekistan 22%, Vietnam 4%. China is in neither top 3, which contradicts the FAO GIEWS brief. Shares move over time: Iran is 32% of mutton exports in January-October 2026. Beef is excluded from H5 because the panel has two beef series (bone-in and boneless thigh) and beef exports are small (9,058 thousand USD in total against 293,880 for mutton). Beef is exploratory.

**Test for each pair.**

- Walk-forward, one month ahead. Skill score = 1 - MSE(M1) / MSE(M0).
- Interval from a moving-block bootstrap over test months (block length 6, 5000 resamples).
- **Confirmatory pass (H1-H3):** the lower bound of the 96.7% two-sided interval is above zero. The hypotheses are one-directional, so this is a one-sided test at 0.05 / 3 = 0.0167 per test (Bonferroni for three tests). Power is limited with about 130 test months, so a failure means "not supported", not "no effect".
- **Control pass (H4, H5):** the 95% interval includes zero.

## 2. Other checks

**2.1 Interval coverage.** Each 80% prediction interval must cover at least 60% of walk-forward outcomes, pooled over all origins. Also report mean interval width.

**2.2 Usefulness.** A model counts as useful only if its skill score against the best of three baselines (seasonal naive, last value, AR(1)) has a bootstrap interval that excludes zero. Baselines are run on the same walk-forward folds.

**2.3 COVID window (descriptive, not confirmatory).** The window is fixed at 2020-02 to 2020-06. The outcome is the log ratio of coal export value (HS 2701, `nso_trade_monthly`) in the window against the same months of 2019. China took 95-98% of coal value in 2019-2020, so no partner split is needed. Monthly exports by partner are not available, so meat (HS 02) is excluded. The direction of the effect was known to the author before registration (the events log quotes a fall in coal exports), so this check cannot count as evidence for the model. When the simulator exists, its predicted value will be registered by amendment before the simulator is run. The pass rule is then that the observed log ratio lies inside the simulator's 80% interval.

**2.4 Livestock proxy.** The proxy must reach Spearman >= 0.7 against the national livestock-loss series, annual, 1996-2017 (n = 22), and a bootstrap 95% interval for the correlation is reported. The proxy's definition will be added by amendment before the correlation is computed, because the livestock and loss tables are not yet in `data/clean`.

## 3. Failure rules

| Test fails                                 | What I will do                                                                                                                                     |
| ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Livestock proxy < 0.7                      | Drop the proxy as a shock-severity input. Report the correlation and use weather drivers only. Label livestock-loss severity as not validated.     |
| Interval coverage < 60%                    | Widen intervals by a factor fitted on training folds only. If coverage is still < 60%, show direction only and no intervals.                       |
| H1, H2 or H3 not supported                 | Report it as not supported (inconclusive, not evidence of no effect). Remove the FAO feature for that good. Do not retune lags or transformations. |
| H4 or H5 (control) shows a positive effect | Treat as evidence of shared trend or seasonality leakage. Label all FAO results unreliable until diagnosed. Do not change thresholds.              |
| Model not useful (2.2)                     | Publish the best baseline as the forecast and present the model as exploratory.                                                                    |
| COVID check fails                          | Report it in the project write-up as a failed validation. Do not change the window or the outcome.                                                 |

## 4. Not pre-registered

Anything not listed above is exploratory and is labelled as such wherever it appears. That includes aimag-level results, results excluding Ulaanbaatar, beef, extra lags, other goods, horizons longer than one month, initial training windows of 48 and 84 months (robustness runs), and any run that excludes months inside the flour-exemption windows (their dates are not yet verified).

## 5. What the author had seen before registration

- The import check for H2 and H3 and the export partner shares for H5, both recorded above.
- The China figures for coal and meat in four customs reports, and the events log's statement that H1 2020 coal exports fell 51.9% and total exports 29.5%.
- Descriptive analyses of the NSO price panel (flat runs, a level shift at 2022-08, the share of zero changes in mutton, weekly against monthly mutton prices). No forecasting model has been fitted to it.

## 6. Amendments

Each entry: date, what changed, why, and confirmation that the affected analysis had not yet been run.

### **Amendment 1, 2026-12-08.**

This version supersedes the short draft in commit 3829b78. Both were committed before any model was fitted. No rule in sections 0-5 has changed since this version was first committed.

### **Amendment 2, 2026-12-08.**

Implementation choices and commitments that version 1 left open, one added failure rule, and two facts about the sample.

_Why._ Version 1 does not say how the baselines, the ridge penalty, the cross-validation, the bootstrap or the 80% interval are computed. Fixing them after seeing a result would be a silent choice. It also does not say what happens if a control's interval lies wholly below zero.

_Not yet run._ As of this entry no forecasting model has been fitted to the NSO price series, and none of H1-H5 or checks 2.1 and 2.2 has been computed. The shared code has fitted made-up series only. Since version 1, the only new uses of the real series were counting months and units for mutton, FX and FAO, and one test that builds the mutton predictor table to count its rows (nothing is fitted or displayed).

_Sample (facts, not changes)._

- `fx_monthly` starts 2010-01, which meets the requirement in section 0.
- For mutton the panel is 191 months, 2010-12 to 2026-10, with all 22 units in every month. The first row with every predictor is 2011-02. The initial window is 60 such rows (2011-02 to 2016-01), and there are **129 test months**, 2016-02 to 2026-10.

_Implementation choices and commitments._

1. **Last value** means no price change: the forecast of delta-log p is 0.
2. **Seasonal naive** is delta-log p of the same month one year before the target.
3. **AR(1)** is least squares with an intercept of delta-log p on its first lag, refitted on the same expanding window.
4. **Ridge grid:** 13 values equally spaced in log10 from 0.001 to 1000. The objective is the sum of squared errors plus the penalty times the sum of squared coefficients. The penalty is chosen separately for M0 and M1, at every origin. A tie goes to the larger penalty.
5. **Blocked cross-validation** inside each training window: the last three blocks of 12 months, each predicted by a fit on the rows before it. The criterion is the mean squared error over the 36 months.
6. **Scaling:** the intercept is not penalised. Twelve month dummies and all other columns are standardised (mean and standard deviation of the rows being fitted, also inside each cross-validation fit) and penalised equally.
7. **Bootstrap:** moving (overlapping) blocks of 6 test months; the two models' errors are resampled together; enough blocks are joined to reach the number of test months and then cut to it (22 blocks, cut from 132 to 129); 5000 resamples; percentile interval; seed 20261208. The "96.7% two-sided interval" runs from the 0.05/3 quantile to the 1 - 0.05/3 quantile.
8. **80% prediction interval** (check 2.1): the point forecast plus the 10th and 90th percentiles of the 36 inner validation errors (actual minus forecast) at the chosen penalty. Baselines use their errors on the same 36 months. Every test month therefore has an interval.
9. **A control (H4 or H5) wholly below zero** (rule added below).
10. **Best baseline and the bootstrap statistic** (check 2.2). The best baseline is the one with the lowest mean squared error over the 129 test months, chosen once and not re-chosen inside each resample. This favours the baselines slightly. The skill score is recomputed on each resample from the resampled mean squared errors.
11. **Percentiles** use linear interpolation between order statistics (the numpy default).
12. **What the power simulation may change.** The power simulation uses assumed values only. No real mutton prices, FX or FAO values set its noise or coefficients. If it shows the pass rule almost never passes at plausible effect sizes, any change to the rule or thresholds is made by a further amendment committed before the H5 run.
13. **Freeze and order.** The code for H5 is fixed at a commit whose hash is written into the output. H1-H4 run the same code with only the good and the FAO sub-index changed. Later changes go in by amendment. The H5 run comes before the exploratory aimag forecast.

_Added row in the failure table of section 3._

| Test fails                                         | What I will do                                                                                                                                    |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| H4 or H5 (control) interval lies wholly below zero | Report "control rule not met, M1 worse than M0". Do not trigger the leakage rule. Do not change the lags, the interval level or the penalty grid. |

For H1-H3, an interval wholly below zero counts as "not supported" under the existing row.

_Code._ `models/validation.py` and `models/features.py` implement choices 4-9, 10 (the bootstrap statistic) and 11. The baselines of choices 1-3, and the best-baseline selection in choice 10, are not written yet; they will go in `models/regress/baselines.py` before the real run. Where the code and this file disagree, this file governs and the code is a bug.

### Amendment 3 (2026-12-08): power simulation results and how to read them

**Why.** Amendment 2, item 12, said that if the pass rule almost never passes at plausible effect sizes, any change to the rule or thresholds is made by a further amendment committed before the H5 run. The power simulation (slice 1, part 1) has run on synthetic data. It shows that the rules rarely pass at small effect sizes. This amendment records the figures, changes no pass or fail rule, and fixes in advance how weak results are to be reported.

**Not yet run.** No model has been fitted to the real mutton series. H1 to H5, the baseline comparison, and checks 2.1 and 2.2 have not been computed. The simulation read no real price, FX or FAO value. The test suite, including data checks on the clean tables and `test_real_mutton_months_match_amendment_2`, was run several times during the simulation work, by the main session and by the auditor. These runs loaded the real tables. No forecasting model was fitted to them.

**What the simulation showed.** Synthetic worlds, assumed values only, the registered walk-forward, ridge, bootstrap and pass rules unchanged. 1000 replications per effect-0 cell and 300 per other cell. Rates are shares of replications. Source: `models/out/power/pass_rates.csv`.

| Quantity                                   | Nominal        | Simulated (three noise cases) |
| ------------------------------------------ | -------------- | ----------------------------- |
| Confirmatory rule fires, effect 0          | 1.67%          | 0.0% to 0.9%                  |
| Control rule above zero, effect 0          | 2.5%           | 0.1% to 1.1%                  |
| Control wholly below zero, effect 0        | 2.5%           | 3.7% to 12.6%                 |
| Confirmatory rule fires, effect 5%         | not applicable | 7% to 23%                     |
| Confirmatory rule fires, effect 10%        | not applicable | 25% to 50%                    |
| Control interval includes zero, effect 10% | not applicable | 46% to 68%                    |

Effect sizes are shares of M0's error variance, and every assumed value is listed in `docs/notes/power_sim_spec.md`.

**Commitments, numbered from Amendment 2.**

14. **No rule changes.** The pass and fail rules for H1 to H5, the lags, the interval levels, the penalty grid, the bootstrap settings and the failure table stay as registered.
15. **Reading a failed H1, H2 or H3.** A result of "not supported" is reported as "not detected by this design". It is not reported as "no effect". The report states that, in the simulation, effects worth up to 5% of M0's error variance were detected in at most 23% of runs and effects worth 10% in at most 50%. The report gives the skill point estimate and its interval for every hypothesis, whatever the outcome.
16. **Reading the control (H4 and H5).** The pass and fail rule stays as registered. When the control interval lies wholly below zero, the status stays "not met", and the report adds that this occurred in 3.7% to 12.6% of simulated runs with no effect and does not by itself indicate a problem. It does not trigger the leakage rule (Amendment 2, item 9). A control interval that includes zero is weak evidence: at a true 10% effect it still included zero in 46% to 68% of simulated runs, so it does not rule out an effect of that size.
17. **Deviations from the plan, recorded.** The plan required at least 1000 replications in each effect-0 cell, which was kept. The power cells used 300 instead of the 1000 the spec first aimed for, because of runtime. The effect-size calibration used 4 x 100,000 months instead of one series, because a single 40,000-month series pinned the 1% fat-tail effect only to within about 30%. Each replication's seed is derived from the case and the replication number, so cells can be extended later without changing earlier rows.
18. **Code freeze.** The simulation code is committed at [commit hash, to be filled in before this amendment is committed]. `models/validation.py` and `models/features.py` were not changed by the simulation work. The cell config in `models/out/power/config.json` records the sha256 of both files and of `models/power.py`. The three hashes cover the files exactly as saved on the author's machine. power.py has Windows line endings and validation.py and features.py have Unix ones, so a checkout with line-ending conversion can change the bytes of any of the three without changing the code. A mismatch of that kind is resolved by comparing after converting line endings, and is reported in the H5 output. The H5 run uses the same files. Its run script requires an approval flag and a clean Git tree, and the H5 report states the commit it ran at.

### Amendment 4 (2026-12-08): check 2.2 level, which model decides "not useful", AR(1) inner errors, and the Amendment 3 hash

**Why.** Section 2.2 says a model counts as useful only if its skill score against the best baseline has a bootstrap interval that excludes zero. It gives no interval level. The failure table says "publish the best baseline as the forecast" when the model is not useful, but not which model that means. The Part 2 code needs both choices before the real H5 run, and fixing them after a result would be a silent choice. Item 18 of Amendment 3 also left its commit hash blank.

**Not yet run.** No forecasting model has been fitted to the real NSO price series. H5, the baseline comparison, and checks 2.1 and 2.2 have not been computed on real data. The Part 2 code was run on synthetic data only. No rule in sections 0 to 5 or in Amendments 1 to 3 changes.

**Commitments, numbered from Amendment 3.**

19. **Level of check 2.2.** The interval is the 95% two-sided percentile interval from the same moving-block bootstrap as Amendment 2, item 7. "Excludes zero" means its lower bound is above 0. The skill score is 1 - MSE(model) / MSE(best baseline), for M0 and for M1, each on the 129 test months.
20. **Which model decides "not useful".** For mutton, the model published as the forecast is M0, because H5 is a negative control and does not support using FAO terms. The failure-table action "publish the best baseline as the forecast and present the model as exploratory" is therefore triggered by M0 only. M1 is reported next to M0 and cannot rescue it.
21. **AR(1) inner errors.** For the 80% interval (Amendment 2, item 8), AR(1) is refitted on the rows before each of the last three 12-month blocks of the training window and predicts that block, as the ridge cross-validation does. The 36 resulting errors give the 10th and 90th percentiles.
22. **Coverage boundary.** Check 2.1 passes when pooled coverage is at least 0.60. Exactly 0.60 passes.
23. **Amendment 3, item 18.** Item 18 left the commit hash blank. Amendment 3 and the power simulation code were committed together in `f3aae2a`. The committed text is not edited.

### Amendment 5 (2026-12-09): H1-H4, the coverage rule, disclosure, and the interval level shown on the page

**Why.** H1-H4 have not been run. Amendment 2, item 13 says they "run the same code with only the good and the FAO sub-index changed", but the H5 script (`scripts/run_h5.py`) fixes mutton in several places: the good, the registered sample, the output folder and a summary written for a control only. It cannot run H1-H4 without being edited, and it is frozen. H1-H4 therefore need a new runner, and the goods, samples and outputs it uses must be fixed before any of the four series is fitted. Three more points need a decision before that run:

- The section 3 rule for coverage below 60% cannot be applied as written (item 29).
- Section 5 does not list everything the author has seen since version 1 (item 31).
- The web page labels every hypothesis interval with the level of check 2.2 (item 33).

**Not yet run.** As of this entry:

- None of H1-H4 has been computed.
- No forecasting model has been fitted to the flour, sugar, vegetable oil or loose milk series.
- Checks 2.1 and 2.2 have been computed for mutton only (the H5 run).

Since Amendment 4, the real series of these four goods have been used only as follows:

- The test suite's data checks load the whole clean price table, which holds all goods. They fit nothing and display no price.
- The counts in item 25: months and units per good, with no price printed, differenced or fitted.
- The price-path file named in item 31, displayed on 2026-12-09 to the author and the assistant.

No rule in sections 0 to 5 or in Amendments 1 to 4 changes, except the section 3 row quoted in item 29 and the Amendment 2, item 13 sentence quoted in item 32.

**Commitments, numbered from Amendment 4.**

24. **Goods and FAO columns.** Each NSO series below matches exactly one good name in `src/lookups/good_groups_proposed.csv`. The FAO columns are the nominal sub-indices in `fao_ffpi_monthly`, in USD (section 1), not the deflated `*_real` columns. H5 used the nominal `meat`.

    | ID  | NSO good (exact string)                               | FAO column | Role             |
    | --- | ----------------------------------------------------- | ---------- | ---------------- |
    | H1  | `Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн` | `cereals`  | Confirmatory     |
    | H2  | `Элсэн чихэр, задгай, кг, импортын`                   | `sugar`    | Confirmatory     |
    | H3  | `Ургамлын тос, 1 л, импортын`                         | `oils`     | Confirmatory     |
    | H4  | `Сүү, үнээний, задгай, л`                             | `dairy`    | Negative control |

    The exchange-rate column is the one H5 used. The target, lags, features, ridge grid, cross-validation, scaling, bootstrap and baselines are those of section 1 and Amendment 2, items 1-8, 10 and 11, unchanged. Where Amendment 2 gives mutton's numbers (129 test months; 22 blocks cut from 132 to 129), each good uses its own count: enough 6-month blocks to reach its number of test months, cut to that number.

25. **Sample per good (facts, not changes).** Counted from months and units only (all 22 units present in each month), before any fit.

    | ID  | Panel months             | All 22 units in every month? | First row with every predictor | Initial window (60 rows) | Test months              |
    | --- | ------------------------ | ---------------------------- | ------------------------------ | ------------------------ | ------------------------ |
    | H1  | 191 (2010-12 to 2026-10) | yes                          | 2011-02                        | 2011-02 to 2016-01       | 129 (2016-02 to 2026-10) |
    | H2  | 191 (2010-12 to 2026-10) | yes                          | 2011-02                        | 2011-02 to 2016-01       | 129 (2016-02 to 2026-10) |
    | H3  | 191 (2010-12 to 2026-10) | yes                          | 2011-02                        | 2011-02 to 2016-01       | 129 (2016-02 to 2026-10) |
    | H4  | 191 (2010-12 to 2026-10) | yes                          | 2011-02                        | 2011-02 to 2016-01       | 129 (2016-02 to 2026-10) |

    Recorded 2026-12-09 by `scripts/count_h1_h4_samples.py` (months and units only; no price loaded, differenced or fitted). No gap rule was triggered: all four goods are testable.

    **Rule if units or months are missing (fixed before the counts are read).**
    - The target stays the national median of all 22 units (section 0). No unit is dropped and no value is filled in.
    - A good's sample is the longest run of consecutive months with all 22 units that ends at the origin, 2026-10. Months before a gap are not used.
    - If that run leaves fewer than 60 test months after the 60-row initial window, the hypothesis is reported as "not testable with this panel", with the counts, and is not run.
    - The Bonferroni divisor stays 3 even if one of H1-H3 is not testable.

26. **The runner.** H1-H4 are run by a new script, `scripts/run_h1_h4.py`.
    - **What it reuses.** It imports the functions of `scripts/run_h5.py` unchanged (`load_inputs`, `evaluate`, `errors`, `git_state`, `compare_hash`, `frozen_check`, `power_ranges`, `staging`). It uses `models/features.py`, `models/validation.py`, `models/power.py` and `models/regress/baselines.py` unchanged.
    - **What it does not reuse.** `run_h5.build_table` checks the mutton sample, so the runner builds each table with the same calls (`features.national_median`, `features.monthly_series` with FX and FAO cut at the origin, `features.design_matrix`), then checks the result against that good's row in item 25.
    - **What is new.** Only the per-good loop, the per-good sample check, and the report and summary for four hypotheses.
    - **One run, all four.** A single run computes H1, H2, H3 and H4, in that order, and reports all four whatever they show. H1-H3 form the Bonferroni family. H4 is run in the same call so that the leakage verdict cannot be chosen after the confirmatory results are seen.

27. **Decision and reading (restated, not changed).** Each decision is read from `power.score_pair`, the function the power simulation measured.
    - **H1-H3: the 96.7% interval.** Pass if `confirmatory_pass` is true (lower bound above 0). A failure is reported as "not detected by this design", with the power figures of Amendment 3, item 15. An interval wholly below zero is "not supported" (Amendment 2).
    - **H4: the 95% interval.** The outcome is `control_outcome`. "Includes zero" passes and is read per Amendment 3, item 16. "Above zero" triggers the section 3 leakage row for **all** FAO results, H1-H3 included. "Below zero" means "control rule not met" (Amendment 2, item 9) and does not trigger leakage.
    - **Which interval is shown.** The report and the page give each hypothesis the interval at its own registered level only. `summary.json` keeps the full output of `score_pair`, which holds both levels, for audit.

28. **Checks 2.1 and 2.2 for each good.**
    - Both checks are computed for each good on its own test months, with all five models (M0, M1, seasonal naive, last value, AR(1)) on the same folds.
    - Check 2.2 uses Amendment 4, item 19: the 95% interval, "useful" meaning a lower bound above 0, and the best baseline chosen once per good on its test months.
    - Amendment 4, item 20 is extended. The model that decides "not useful" for a good is:
      - for H1-H3, M1 if the hypothesis passed and M0 if it did not (a good whose FAO hypothesis is not supported is treated as having no FAO feature);
      - for H4, M0, as for mutton.
    - **No publication in slice 1.** No forecast for these four goods is published or frozen in slice 1. Failure-table actions are recorded in the output as "triggered" or "not triggered" and are not carried out. Publishing any of these goods later needs its own amendment.

29. **Coverage below 60% (amends a section 3 row).** The section 3 row for "Interval coverage < 60%" reads:

    > Widen intervals by a factor fitted on training folds only. If coverage is still < 60%, show direction only and no intervals.

    **The problem.** As written, this rule cannot change anything. The 80% interval is the point forecast plus the 10th and 90th percentiles of the 36 inner validation errors (Amendment 2, item 8), so those 36 errors are covered at 80% by construction. A factor fitted on the inner folds alone is therefore always 1.

    **Decision.** The widening step is not applied. For any model and good whose check 2.1 coverage is below 60%, the result is shown as direction only, with no interval. No factor is fitted. A rule built on earlier walk-forward errors would be a new procedure with its own constants, written after the H5 results were seen, so none is adopted.

    **Scope.** This changes no H1-H4 decision, because those use squared errors, not intervals. H5 and the frozen mutton forecast are not affected: all five mutton models passed check 2.1.

30. **Data, code and output.**
    - **Data.** The run uses the data vintage of the H5 run: the sha256 of each input file equals `data_vintage` in `models/out/h5/summary.json`, and the origin is 2026-10. If any clean file has changed (for example after NSO's November release is cleaned in), the run refuses. A new vintage needs a further amendment before the run.
    - **Code.** `models/features.py`, `models/validation.py` and `models/power.py` must equal the hashes in `models/out/power/config.json`. Those three, `models/regress/baselines.py` and `scripts/run_h5.py` must also equal `code_sha256` in the H5 summary. The line-ending rule of Amendment 3, item 18 applies.
    - **Refusals.** The runner refuses without `--approve-real-run`, on a dirty Git tree, and if this amendment's text is not in `docs/preregistrations.md`.
    - **Output.** The output goes to a new folder, `models/out/h1_h4/`. The runner refuses if that folder or a `.partial` copy exists, or if the folder appears anywhere in the Git history. It writes to a staging folder and renames it only when the output is complete.
    - **Testing first.** Before the real run, the runner is tested on synthetic data only and dry-run into `scratch/`.

31. **Disclosure (additions to section 5).** Since version 1, or before it but not listed in section 5, the author has seen:
    - **First-grade flour.** `docs/data_audit.md`, row 6 (2026-12-06, before version 1): first-grade flour matches data.mn weekly flour poorly, r = 0.37 on monthly changes. This is a correlation between two price series, not a forecast, but it is contact with the H1 series that section 5 does not list.
    - **The H5 results** (`models/out/h5/`), including M0's skill against the baselines for mutton.
    - **The frozen November 2026 mutton forecast** and the weekly mutton prices disclosed in `docs/notes/forecast_freeze.md`.
    - **The invented sample data** of the web prototype. It was made-up mutton values only and is now replaced by real mutton data.
    - **NSO weekly price workbooks** dated 2026-12-03 (in `data/raw/statics-center`) and 2026-12-08 (kept outside the repo) hold weekly flour, sugar and milk prices through November 2026. They fall after the test sample, which ends in 2026-10. They were not examined for these goods.
    - **The descriptive analyses** listed in section 5 covered the price panel as a whole. One output, `data/interim/nso_prices/price_paths_2021_2024.csv`, lists monthly values for March to November of 2021 to 2024 for five goods: cabbage, potato, tomato, mutton and the H1 flour. It holds no sugar, vegetable oil or loose milk. The author and the assistant saw the H1 flour path on 2026-12-09 (it rose from about 1,600 in early 2021 to about 2,800 in 2024), before this amendment was committed. No model was fitted to it.

    No model has been fitted to the H1-H4 series. The direction of none of H1-H4 has been estimated from these data.

32. **Freeze and order (amends Amendment 2, item 13).** Amendment 2, item 13 says:

    > H1-H4 run the same code with only the good and the FAO sub-index changed.

    It is replaced by:

    > H1-H4 run the same modelling code as H5 (the four model files byte for byte, item 30), through the runner of item 26.
    - **Freeze.** The runner is committed before the real run. The run records its commit hash, and the report states it.
    - **Order.** H1-H4 run once, before any other use of these four goods: no aimag forecast, no exploratory fit and no plot of fitted values for them comes first.
    - **Errors.** If the run fails part-way, nothing is kept and it is run again from the start. A result is never kept for some hypotheses and rerun for others.
    - **Bugs.** A bug found after the run is fixed by a further amendment and a full rerun. Both results are reported.

33. **The interval level shown on the page.** The page currently labels every hypothesis interval with the check 2.2 level (`evaluation.level`, 95%). For H5 that is correct only because both levels are 95%. For H1-H3 it would be wrong (`docs/notes/web_review.md`, second round, row 10).
    - **The rule.** Wherever a hypothesis is shown, its interval carries its own registered level: 96.7% for H1-H3 and 95% for H4-H5. That level is read from the run's output, not from check 2.2.
    - **In the JSON.** Each hypothesis row gives `ci` and `ci_level` in place of `ci95`.
    - **The test.** The export refuses a row whose level does not match its registered level.
    - **H5.** The H5 numbers and label on the page do not change.
