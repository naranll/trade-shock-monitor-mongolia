# Power simulation: specification

Written 2026-12-08, before any code of the simulation exists and before anything has run. Section numbers refer to `docs/preregistrations.md` (PR). That file governs; where this note disagrees with it, this note is wrong.

## 1. Question

How often do the pre-registered rules pass when the truth is known? Effect 0 gives the false-positive rate; effects above 0 give power. The rules are the confirmatory rule (H1-H3) and the control rule (H4, H5). Planned in `docs/slice1_plan.md` section 4; required by PR Amendment 2, item 12.

## 2. Data-generating process (all values assumed, none estimated)

Calendar as in PR Amendment 2 (sample facts): FX and FAO from 2010-01, price from 2010-12, last month 2026-10. That gives 189 table rows (2011-02 to 2026-10), a 60-row initial window and 129 test months. Every series also has a 36-month burn-in, which is thrown away. The simulation generates one national series. The real target is a median over 22 units (PR section 0), and that step is not simulated.

Monthly log changes, with t a month:

```text
fx_t   = 0.3 fx_{t-1}  + 0.02 eta_t
fao_t  = 0.3 fao_{t-1} + 0.03 xi_t
y*_t   = s_{month(t)} + 0.3 y*_{t-1} + 0.15 (fx_{t-2} + fx_{t-3} + fx_{t-6}) + c (fao_{t-2} + fao_{t-3} + fao_{t-6}) + sigma_t e_t
s_m    = 0.01 sin(2 pi m / 12)
```

The FAO terms use the lags of M1 (PR section 1), with equal weights. This is the best case for power: an effect at other lags would be harder to find. FX and FAO are independent. The series are turned into levels and passed to `features.design_matrix`, which rebuilds every lag.

All the numbers above (0.3, 0.02, 0.03, 0.15, 0.01) are round values I chose. None was estimated from, or compared with, the real mutton, FX or FAO series (PR Amendment 2, item 12). Most do not matter: the effect is defined as a share of variance, and ridge standardises every column.

**Effect size** (PR section 0 and `slice1_plan.md` section 4): f = 1 - MSE*(M1) / MSE*(M0). Here MSE* is the error of the best linear predictor with the M0 or the M1 columns, which means least squares with known coefficients. It is the population version of the skill score. f takes the values **0, 0.01, 0.02, 0.05 and 0.10**. For each noise case, c is found so that f is hit on four independent long series of 100,000 months each, stacked and fitted together with `validation.ridge_fit` at penalty 0. The search starts at c = 0.1 and repeatedly rescales c by the square root of the gap in f/(1-f), stopping when f is within 0.00001 of the target. Four segments instead of one: a first check showed that one 40,000-month series gave the 1% fat-tail effect only to within about 30%. This was changed before the simulation ran. At f = 0, c is exactly 0.

**Noise cases** (`slice1_plan.md` section 4):

| Case              | e_t               | sigma_t                                                       | Observed price                                                                                                  |
| ----------------- | ----------------- | ------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `normal`          | N(0, 1)           | 0.02                                                          | latent                                                                                                          |
| `zero_changes`    | N(0, 1)           | 0.02                                                          | each month, with probability 0.5 the log price stays at last month's value; otherwise it jumps to the latent level |
| `fat_tails_break` | Student t, 3 df, scaled to variance 1 | 0.02 before 2021-06, 0.04 from 2021-06 on | latent                                                                                                          |

2021-06 is the middle of the 129 test months (64 before, 65 from it on). It was chosen for that reason, not taken from the level shift seen in the real panel. The 0.5 share of unchanged months was not looked up in the data. In the long calibration series the two volatility regimes alternate in blocks of 64 and 65 months, so f refers to the same mix of months as the test.

## 3. Pass rules (copied from PR section 1 and Amendment 2)

- Skill score = 1 - MSE(M1) / MSE(M0) over the 129 walk-forward test months.
- Interval: moving-block bootstrap, block 6, 5000 resamples, seed 20261208, percentile interval (Amendment 2, item 7).
- **Confirmatory pass (H1-H3):** "the lower bound of the 96.7% two-sided interval is above zero". The interval runs from the 0.05/3 quantile to the 1 - 0.05/3 quantile.
- **Control pass (H4, H5):** "the 95% interval includes zero". Outcomes: `includes_zero` (pass), `above_zero` (the leakage failure rule), `below_zero` (Amendment 2: "control rule not met, M1 worse than M0").

H1-H5 run the same code. One simulated pair therefore gives both rules.

## 4. Nominal rates at effect 0 (stated before running)

| Rule                        | Event       | Nominal rate        |
| --------------------------- | ----------- | ------------------- |
| Confirmatory (96.7%)        | lo > 0      | 0.05/3 = **0.0167** |
| Control (95%): false alarm  | lo > 0      | **0.025**           |
| Control (95%): pass         | lo <= 0 <= hi | **0.95**          |
| Control (95%): below zero   | hi < 0      | **0.025**           |

These nominal rates assume an interval that is exact and centred on a true skill of 0. Two things move the real rates, in opposite directions:

1. At f = 0, M1 estimates three useless coefficients, so its out-of-sample MSE is a little larger. The expected skill is therefore **below** 0. This lowers the false-alarm rates and raises the below-zero rate.
2. A percentile block bootstrap on 129 months tends to give intervals that are **too narrow**. This raises every exclusion rate.

My prediction is that the false-alarm rates come out at or below nominal and the below-zero rate comes out above 0.025. The simulation decides.

## 5. Real pipeline called (nothing re-implemented)

- `features.design_matrix` (with `dlog` and `check_no_gaps`), `M0_COLUMNS`, `M1_COLUMNS`
- `validation.walk_forward` and `ridge_forecaster` (through `forecast_one`, `walk_forward_origins`, `select_lambda`, `inner_folds`, `ridge_fit`, `ridge_predict`, `fit_scaler`)
- `validation.block_bootstrap_skill` (through `moving_block_indices`, `skill_score`), called with its defaults and the levels `CONTROL_LEVEL` and `CONFIRMATORY_LEVEL`
- `validation.confirmatory_pass`, `control_outcome`, `interval_coverage`
- `validation.ridge_fit` and `ridge_predict` at penalty 0, for the effect size

`models/power.py` contains only data generation, the calibration of c, the replication loop, checkpointing and the counting of rates. It contains no lag, ridge, bootstrap or pass rule of its own. `features.py` and `validation.py` are not changed.

## 6. Seeds

- **Data seed:** `DATA_SEED = 314159`. It is different from the bootstrap seed 20261208.
- **Replication r of noise case k:** `numpy.random.SeedSequence([DATA_SEED, 1, k, r])`. The effect size is not part of the seed. All five effect sizes therefore see the same shocks (common random numbers), and only c differs. This makes the power curve smooth across effects. Each cell's Monte Carlo error is still binomial.
- **Calibration segment j (0-3) of case k:** `SeedSequence([DATA_SEED, 2, k, j])`. The tests check recovery on a fresh series with a different seed.
- **Bootstrap:** seed 20261208 in every replication, exactly as in the real run. The simulation measures the rule as it will be applied, with its one fixed set of resamples.

## 7. Counts, output, Monte Carlo error

**Replications (decided 2026-12-08, before the run).** There are **1000 per effect-0 cell** and **300 per cell with effect > 0**.

- *Deviation from the plan.* `slice1_plan.md` (sections 1 and 4) asks for at least 1000 in each effect-0 cell, which is kept. It sets no count for the other cells. The target in this spec was 1000 everywhere.
- *Why fewer.* 10 replications took 9.9 s on one core. Eight processes on 4 physical cores run at 0.237 s per replication. 1000 everywhere (15,000 replications) would take about 61 minutes, over the 30-minute budget the owner set. The owner chose 300 per power cell: 3000 + 12 x 300 = 6600 replications, about 28 minutes. The 5000 bootstrap resamples are not reduced.
- *Precision.* At p = 0.0167 and n = 1000, the Monte Carlo standard error is 0.004. At p = 0.5 and n = 300 it is 0.029. That is enough to tell a power of 10% from 50%, but not 45% from 50%.

**Adding replications later.** The seed of replication r depends only on the noise case and r (section 6). `run_cell` extends a saved cell by running r = n_old .. n_new - 1 only. Earlier rows are neither recomputed nor changed, and a longer run gives the same rows as extending a shorter one (tested).

**Error formula.** A rate p from n replications has Monte Carlo standard error sqrt(p(1-p)/n). When p = 0 the error is 0, and the rule-of-three upper bound 3/n is given beside it.

**Where results go.** Each finished cell goes to `scratch/power_sim/` (ignored by Git) with its config and seeds. The combined results go to `models/out/power/`.

## 8. Limits

These are assumed worlds, not Mongolia. The simulation leaves out lags other than 2, 3 and 6, a correlation between FX and FAO, the median over 22 units, and revisions of the data vintage. A "pass" rate measured here says how often the rule fires in these worlds. It says nothing about whether mutton follows the world meat price.
