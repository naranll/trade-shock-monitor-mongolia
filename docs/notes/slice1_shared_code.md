# Slice 1, step 1: shared code

2026-12-08. No model has been fitted to a real price series.

## What was built and why

- `models/features.py` turns monthly levels into one table: one row per target month, with the M0 and M1 columns.
- `models/validation.py` does the walk-forward splits, ridge, the penalty choice, the 80% interval, the skill score, the block bootstrap and the two pass rules.

The power simulation and the real tests will call the same functions. If the simulation used its own copy, its power figures would describe different code.

Ridge is least squares with a penalty on large coefficients. It is written with numpy, so nothing new is installed.

**Baseline.** None yet: the three baselines come with part 2. For H5 the reference model is M0.

## Learn each function

All values are made up. From the repo root start `py -I`, then:

```python
import sys; sys.path.insert(0, ".")
import numpy as np, pandas as pd
from models import features as F, validation as V
```

### 1. `national_median`, `dlog`

```python
prices = pd.DataFrame({"good": "g", "month": ["2020-01"]*3 + ["2020-02"]*3 + ["2020-03"]*3,
                       "aimag": list("abc")*3, "price_mnt": [90,100,130, 95,110,120, 99,110,200]})
median = F.national_median(prices, "g", n_units=3)
print(median.tolist(), F.dlog(median).round(4).tolist())
```

You should get `[100.0, 110.0, 110.0]` and `[0.0953, 0.0]`. Work both out by hand: the median ignores the jump to 200.

### 2. `design_matrix`

```python
idx = pd.period_range("2015-01", periods=24, freq="M")
level = pd.Series(100*np.exp(np.cumsum(np.arange(24)/1000)), index=idx)   # change in month k is k/1000
table = F.design_matrix(level, level, level)
print((table[["y","price_lag1","fx_lag2","fx_lag6","fao_lag3"]].head(2)*1000).round(1))
```

The first row is 2015-08 and reads 7, 6, 5, 1, 4: each number is the month the value came from, counted from January 2015. Ask yourself why the table cannot start earlier.

### 3. `walk_forward_origins`

```python
o = list(V.walk_forward_origins(189))
print(len(o), [(len(train), target) for train, target in o[:3] + o[-3:]])
```

129 splits. The training rows always end one row before the target.

### 4. `fit_scaler`, `ridge_fit`, `ridge_predict`

```python
rng = np.random.default_rng(0)
X = rng.normal(size=(30, 2)); y = 1 + 2*X[:, 0] + rng.normal(0, 1, 30)
m = V.ridge_fit(X, y, [0, 10, 1e9])
print(m["coef"].round(3), y.mean().round(3))
```

One row of coefficients per penalty. They shrink from least squares (1.406, -0.03) to zero, and then every prediction is the mean of `y`.

### 5. `select_lambda`

```python
X = rng.normal(size=(120, 3))
print(V.select_lambda(X, 5*X[:, 0] + rng.normal(0, 0.1, 120))[0])   # clear signal
print(V.select_lambda(X, rng.normal(size=120))[0])                  # pure noise
```

A tiny penalty for the signal, a very large one for noise. Exercise: change `inner_folds` to one block and run again with several seeds. The choice jumps more.

### 6. `block_bootstrap_skill`

```python
rng = np.random.default_rng(0)
vol = np.empty(129); state = 0.0
for i in range(129):
    state = 0.9*state + rng.normal(0, 0.4); vol[i] = np.exp(state)   # error size comes in waves
e_ref = vol*rng.normal(size=129)
e_model = e_ref*np.where(vol > np.median(vol), 0.9, 1.1)             # better in turbulent months only
for block in (1, 6, 12):
    print(block, V.block_bootstrap_skill(e_model, e_ref, 0.95, block=block))
```

The skill is 0.182 each time. The lower bound falls from 0.150 (block 1) to 0.128 (block 6): keeping neighbouring months together admits more uncertainty.

### 7. `forecast_one`, `walk_forward`

Read `test_walk_forward_cannot_see_the_target_or_the_future` in `tests/test_validation.py`. It changes the future and checks that no earlier forecast moves. Then break it yourself: in `design_matrix`, change `p.shift(1)` to `p.shift(0)`, run the tests, see which fail, and undo.

## What was checked

- `py -I -m pytest tests -q`: 129 passed (95 earlier, 34 new).
- Deliberate bugs are caught: putting the target row into training, and using a driver lag of 1 instead of 2. This was a one-off check, not part of the test suite.
- One assertion of mine was wrong on first run: it expected a penalty of at most 0.1 for a clear signal, and the code chose 0.32. The error curve is almost flat below 1, so the assertion was changed to "below 1".

## What could be wrong

- **The penalty choice is noisy.** It rests on 36 months, and the first fit inside the first window has 24 rows for up to 19 columns.
- **The 80% interval is rough.** Its 10th and 90th percentiles rest on about four errors each. The errors come from the penalty that did best on them, so they may be a little too small.
- **Ridge pulls a real FAO effect towards zero,** which costs power. Part 1 measures this together with everything else.
- **The bootstrap resamples errors, not the fitting.** It does not show how different the models would be on another history.
- **Tests on made-up data** show the code does what I meant, not that what I meant fits Mongolian prices.
