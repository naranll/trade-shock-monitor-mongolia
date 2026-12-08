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

    | ID  | Panel months | All 22 units in every month? | First row with every predictor | Initial window (60 rows) | Test months |
    | --- | ------------ | ---------------------------- | ------------------------------ | ------------------------ | ----------- |
    | H1  | [to fill]    | [to fill]                    | [to fill]                      | [to fill]                | [to fill]   |
    | H2  | [to fill]    | [to fill]                    | [to fill]                      | [to fill]                | [to fill]   |
    | H3  | [to fill]    | [to fill]                    | [to fill]                      | [to fill]                | [to fill]   |
    | H4  | [to fill]    | [to fill]                    | [to fill]                      | [to fill]                | [to fill]   |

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
