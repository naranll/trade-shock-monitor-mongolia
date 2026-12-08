# H5: mutton against FAO meat (REAL RUN)

Commit 0dc867004f174a18c50c321f0d28b09d99581753, generated 2026-12-08T11:47:31+00:00. Sample: 2016-02 to 2026-10, 129 test months, origin 2026-10.

## H5 (negative control): M1 against M0

Skill = 1 - MSE(M1)/MSE(M0) = -0.0378, 95% block-bootstrap interval [-0.0772, +0.0007] (block 6, 5000 resamples, seed 20261208). Outcome: **includes_zero**.

Control rule passes: the 95% interval includes zero. A control interval that includes zero is weak evidence: at a true 10% effect it still included zero in 46% to 68% of simulated runs, so it does not rule out an effect of that size (Amendment 3, item 16).

## Check 2.2: against the best baseline

Best baseline (lowest test MSE, chosen once): **seasonal_naive**. Interval level 95% (useful = lower bound above zero; level and reading registered in Amendment 4).

| model | MSE | MAE | skill vs best baseline | interval | useful |
|---|---|---|---|---|---|
| m0 | 0.001501 | 0.02943 | +0.4433 | [+0.2912, +0.5838] | yes |
| m1 | 0.001558 | 0.03011 | +0.4222 | [+0.2621, +0.5685] | yes |
| seasonal_naive | 0.002697 | 0.04028 | | | |
| last_value | 0.004331 | 0.05257 | | | |
| ar1 | 0.002844 | 0.04015 | | | |

Beat the best baseline with an interval above zero: M0, M1

## Check 2.1: 80% interval coverage (floor 60%)

| model | coverage | mean width | passes |
|---|---|---|---|
| m0 | 0.760 | 0.09193 | yes |
| m1 | 0.760 | 0.09166 | yes |
| seasonal_naive | 0.767 | 0.12790 | yes |
| last_value | 0.791 | 0.15642 | yes |
| ar1 | 0.767 | 0.12785 | yes |

## Failure-table actions triggered

- none

## Leakage checklist

- Random shuffling nowhere: walk-forward splits; the bootstrap resamples blocks of test-month errors only.
- Scalers and penalties fitted inside each training window (validation.py).
- Features lagged from the target month: FX and FAO at least 2 months (tested). FX and FAO are also cut at the origin; that cut is defensive, since the table already stops at the last price month.
- The same 129 test months for all five models (checked in the run).
- No test month used to choose a penalty (inner folds lie inside the training window).

Code hashes against the power simulation: {'models/power.py': 'equal', 'models/validation.py': 'equal', 'models/features.py': 'equal'}.
