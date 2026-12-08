# Interview card: power simulation (slice 1, part 1)

## 1. What it does
It builds thousands of made-up price histories in which I know how much the world price matters, then runs the real pre-registered test on each one. It counts how often the test says "yes". When the truth is "no effect", that count is the test's false-positive rate. When the truth is "some effect", it is the test's power.

## 2. Why this method
The real test runs only once, so its error rates can only be learned on data where the answer is known. The simulation calls the same walk-forward, ridge and bootstrap code as the real run (`models/validation.py`), so its rates describe the real code, not a textbook formula. *Alternative rejected:* an analytic power formula for comparing two forecasts. It ignores the ridge penalty choice, the expanding window and the block bootstrap, which is exactly where the real test departs from the textbook.

## 3. Data and window
All synthetic. The calendar is the real one: 189 rows, 2011-02 to 2026-10, a 60-month first window and 129 test months. Every value of the process is an assumed round number (`models/power.py`, `ASSUMED`), and none was estimated from mutton, FX or FAO data. There are three noise cases: normal; half the months carried forward unchanged; Student-t noise whose scale doubles from 2021-06. The effect sizes are 0, 1, 2, 5 and 10% of M0's error variance. There are 1000 replications per effect-0 cell and 300 per other cell. Not simulated: the median over 22 units, effects at other lags, a link between FX and FAO, and data revisions.

## 4. Baseline and result
The "baseline" here is the nominal rate each rule promises at effect 0. The source is `models/out/power/pass_rates.csv`. Each rate is followed by its Monte Carlo standard error.
- **False positives are below nominal.** The confirmatory rule (H1-H3) fired 0.000 (normal), 0.009 ± 0.003 (zero changes) and 0.003 ± 0.002 (fat tails), against a nominal 0.0167. The control's false leakage alarm was at most 0.011 ± 0.003, against a nominal 0.025.
- **The control often lands below zero with no effect at all.** This happened in 0.107 ± 0.010 (normal), 0.037 ± 0.006 (zero changes) and 0.126 ± 0.011 (fat tails) of runs, against a nominal 0.025. So the control "passes" only 0.89, 0.95 and 0.87 of the time, against 0.95. The reason is that M1 pays for three useless coefficients, so its expected skill is negative (mean -0.016 for normal noise).
- **Power is low.** At a 5% effect the confirmatory rule fires in 0.08 (normal), 0.07 (zero changes) and 0.23 (fat tails) of runs. At 10% the figures are 0.31, 0.25 and 0.50 (standard errors 0.015 to 0.029). At 1-2%, power is about the same as the false-positive rate.
- **The control is weak.** With a true 10% effect, the control still "passes" in 0.64 (normal), 0.68 and 0.46 of runs.

## 5. How it could be wrong
- Assumed worlds, not Mongolia. The effect sits at exactly the lags M1 uses, which is the best case. Real power is likely lower.
- The effect size is fixed on four long series of 100,000 months each. The tests recover it on fresh seeds within 20% (`test_a_large_sample_recovers_the_stated_effect_size`, a 40,000-month check). The auditor's one-off check at full settings gave 0.0100 and 0.0101 for two 1% cells; that check was not saved to a file.
- Every replication uses the same bootstrap resamples (seed 20261208), as the real run does. The rates are conditional on that one set.
- Tested: no data from later months reaches a forecast; the code reads nothing under `data/`; the seeds are distinct; the registered numbers are pinned; saved cells are refused if the rules or the code change (`tests/test_power.py`, `tests/test_validation.py`).
- Not checked: why the fat-tail case has *more* power. A likely reason is that most training windows lie before the break, where the FAO signal is about twice as large a share of the variance.

## 6. Learned or assumed?
All assumed. Nothing here is learned from Mongolian data. The simulation describes the test, not the economy.

## 7. Three hard questions
**If H5 passes, does that show world meat prices do not move mutton?** No. A pass is weak evidence: at a true 10% effect the control interval still included zero in 46% to 68% of simulated runs (the three noise cases), so a pass does not rule out an effect of that size.

**Your false-positive rate is 0 in the normal case. Is the test broken?** No. It is conservative. Under the null, M1's three extra coefficients make its forecasts slightly worse, so the skill is centred below zero, not at zero. The cost shows up in the other tail: about 11% of null runs land "wholly below zero".

**Why not a neural network for the simulation or the model?** The question is whether three lagged columns add forecast skill on 129 months. A linear model with a known, testable rule answers that. A network would add parameters that 60-188 training rows cannot pin down. A causal question would not be answered by a better forecaster either: a skill gain shows that the FAO series carries information, not that it causes the price.

## 8. The 30-second version
"Before touching real prices, I ran the exact pre-registered test on synthetic worlds where I set the truth. With no effect it almost never cries wolf, at 1% or less against a promised 1.7%. But with a real effect worth 10% of the forecast error, it detects it only a third of the time. So a negative result on mutton will mean 'not detectable with 129 months', not 'no effect'."

To reproduce: `py -I scripts/run_power_sim.py --reps 300 --reps-null 1000` (about 36 minutes on 8 processes), then `py -I -m pytest tests/test_power.py -q`
