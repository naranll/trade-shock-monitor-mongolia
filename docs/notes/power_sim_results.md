# Power simulation: what was built, what it found

2026-12-08. The spec was written before the run: `docs/notes/power_sim_spec.md`. Card: `docs/cards/power_simulation.md`. Results: `models/out/power/` (`pass_rates.csv`, `replications.csv`, `config.json`). No real price, FX or FAO value was read by the simulation, and H1-H5 have not been run.

## What was built

- `models/power.py` generates synthetic worlds, fixes the FAO weight for each effect size, scores M1 against M0 with the real harness (`score_pair`), saves each cell and counts the rates.
- `scripts/run_power_sim.py` times the run, calibrates, runs the cells with 8 processes and saves checkpoints to `scratch/power_sim/`.
- `notebooks/06_power_simulation.ipynb` is the teaching notebook.

**Run.** There were 1000 replications per effect-0 cell and 300 per power cell (the owner's choice, given the runtime). Wall time was 2142 s in total: 888 s for the effect-0 cells and 1254 s for the rest, calibration included.

## Findings

1. **False positives are below nominal.** The confirmatory rule fired 0-0.9% of the time against a nominal 1.67%. The control's false leakage alarm fired 0.1-1.1% against a nominal 2.5%.
2. **"Wholly below zero" is common under the null.** It happened in 10.7% (normal) and 12.6% (fat tails) of runs against a nominal 2.5%. M1's three useless coefficients make it slightly worse than M0, so the mean skill at effect 0 is -0.016.
3. **Power is low.** At a 10% effect it is 31% (normal), 25% (zero changes) and 50% (fat tails). At 5% it is 7-23%. At 1-2% it is about the false-positive rate.
4. **The negative control is weak.** At a 10% effect, the control still "passes" in 46-68% of runs.
5. **The 80% intervals cover 72-75% of outcomes.** That is above the 60% floor of check 2.1, but short of 80%.

## What this means for the real tests

- A failed H1-H3 says "not detectable with 129 months", as the pre-registration already says.
- A passed H5 is weak evidence: at a true 10% effect the control interval still included zero in 46-68% of simulated runs, so a pass does not rule out an effect of that size.
- An H5 "wholly below zero" outcome is an expected consequence of M1's extra columns (about 1 in 9 under the null). It does not by itself indicate a problem.

These are observations, and no rule has been changed. Amendment 2, item 12 says that any change to a rule, prompted by this simulation, goes in by amendment before the H5 run. That decision is the owner's.

## What was checked

- `py -I -m pytest tests -q`: 189 passed.
- Deliberate bugs that the tests catch: a replication seed without the replication number (2 tests fail), and a bootstrap block of 1 instead of 6 (`test_score_pair_is_the_registered_test` fails).
- A real bug caught by a test: `Path.with_suffix` turned "effect0.05" into "effect0", so all cells of a case shared one checkpoint file. Fixed before any run.
- An independent auditor ran one round and found 3 high findings, all about stale saved results, which were fixed. Medium and low findings are listed in the session report.

## What could be wrong

- The worlds are assumed. The effect sits exactly at the M1 lags, which is the best case.
- The rates are conditional on the one fixed set of bootstrap resamples.
- With 300 replications, power figures carry a Monte Carlo standard error of up to 0.029.
- The higher power in the fat-tail case is not explained. A likely reason is that most training windows lie before the break, where FAO explains about twice the share.
