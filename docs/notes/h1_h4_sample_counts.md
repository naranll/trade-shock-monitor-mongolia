# Counting the H1-H4 samples (Amendment 5, item 25)

2026-12-09. Code: `scripts/count_h1_h4_samples.py`, `tests/test_count_samples.py`. The counts are not recorded here yet.

## What it does and why

Before H1-H4 are run, each good's sample is fixed: which months have all 22 units, where the table starts, and how many test months remain. The rule for gaps was written in Amendment 5 before anyone counted, so the counts cannot influence it.

Command: `py -I scripts/count_h1_h4_samples.py`. It prints and writes nothing to disk.

- **No price is loaded.** Only `month`, `aimag` and `good` are read from the price table. A row exists only where the source had a price.
- **No value is differenced.** Row positions come from `features.design_matrix` run on constant series with the real month labels.
- **Self-check.** It first counts mutton and stops unless it gets Amendment 2's figures (191 months, first row 2011-02, 129 test months).
- **Same data as H5.** It stops if any of the three files differs from the H5 run's sha256.

There is no model here, so there is no baseline or skill score.

## What could be wrong

- Presence of a row is taken as presence of a price. That rests on the cleaning step and `tests/test_nso_prices.py`, which this script does not rerun.
- A unit can be present with a stale, repeated price. Counting months and units cannot see that.
- Fewer test months than mutton's 129 means less power than the simulation figures quoted in Amendment 3.
