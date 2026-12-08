"""Walk-forward testing, ridge and the bootstrap, as fixed by docs/preregistrations.md and Amendment 2.

The power simulation and the real tests call these same functions. Where this code and the
pre-registration disagree, the pre-registration governs and the code is a bug.

A FORECASTER is a function  forecaster(train, new) -> {"pred", "errors", "lam"}
    train   table of past rows, with column y
    new     one-row table of the target month WITHOUT y (it cannot be peeked at)
    errors  actual minus forecast on the last 36 training months, each forecast from earlier rows only
"""
import numpy as np
import pandas as pd

INITIAL_WINDOW = 60                          # usable rows in the first training window
CV_BLOCKS, CV_BLOCK_LEN = 3, 12              # inner cross-validation: the last three years of training
RIDGE_GRID = 10.0 ** np.linspace(-3, 3, 13)  # ascending
INTERVAL_QUANTILES = (0.10, 0.90)            # the 80% prediction interval
BOOT_BLOCK, BOOT_N, SEED = 6, 5000, 20261208
CONTROL_LEVEL = 0.95                         # H4, H5
CONFIRMATORY_LEVEL = 1 - 2 * 0.05 / 3        # H1-H3: "96.7%", one-sided 0.05/3


# ---------------------------------------------------------------- splits

def walk_forward_origins(n_rows, initial=INITIAL_WINDOW):
    """Yield (training row numbers, target row number). The window starts at `initial` rows and grows by one."""
    for target in range(initial, n_rows):
        yield np.arange(target), target


def inner_folds(n_train, n_blocks=CV_BLOCKS, block_len=CV_BLOCK_LEN):
    """Yield (fit row numbers, validation row numbers) inside one training window, oldest block first."""
    first = n_train - n_blocks * block_len
    if first < 1:
        raise ValueError(f"{n_train} training rows are too few for {n_blocks} blocks of {block_len}")
    for start in range(first, n_train, block_len):
        yield np.arange(start), np.arange(start, start + block_len)


# ---------------------------------------------------------------- ridge

def fit_scaler(X):
    """Mean and standard deviation of each column. A constant column gets scale 1, so it becomes all zeros."""
    mean, std = X.mean(axis=0), X.std(axis=0)
    return mean, np.where(std > 1e-12, std, 1.0)


def ridge_fit(X, y, lambdas):
    """Ridge for several penalties at once; the intercept is not penalised.

    Minimises  sum((y - a - Zb)^2) + lambda * sum(b^2),  Z = standardised X.
    One singular value decomposition serves every penalty. At lambda = 0 this is least squares.
    """
    X, y = np.asarray(X, float), np.asarray(y, float)
    lambdas = np.atleast_1d(np.asarray(lambdas, float))
    mean, std = fit_scaler(X)
    Z = (X - mean) / std
    U, s, Vt = np.linalg.svd(Z, full_matrices=False)
    keep = s > s.max(initial=0.0) * 1e-10            # directions that carry no information are left out
    U, s, Vt = U[:, keep], s[keep], Vt[keep]
    shrink = s / (s ** 2 + lambdas[:, None])         # [n_lambda, rank]
    coef = (shrink * (U.T @ (y - y.mean()))) @ Vt    # [n_lambda, n_columns]
    return {"mean": mean, "std": std, "intercept": y.mean(), "coef": coef}


def ridge_predict(model, X):
    """Predictions for new rows: [n_rows, n_lambda]. Uses the training mean and scale."""
    Z = (np.asarray(X, float) - model["mean"]) / model["std"]
    return model["intercept"] + Z @ model["coef"].T


def select_lambda(X, y, grid=RIDGE_GRID):
    """Pick the penalty with the smallest mean squared error on the inner blocks; a tie goes to the larger.

    Returns (penalty, the 36 errors at that penalty). `grid` must be ascending.
    """
    X, y = np.asarray(X, float), np.asarray(y, float)
    errors = np.vstack([y[val, None] - ridge_predict(ridge_fit(X[fit], y[fit], grid), X[val])
                        for fit, val in inner_folds(len(y))])          # [36, n_lambda]
    mse = (errors ** 2).mean(axis=0)
    best = np.flatnonzero(mse <= mse.min() * (1 + 1e-12))[-1]
    return float(grid[best]), errors[:, best]


def ridge_forecaster(columns, grid=RIDGE_GRID):
    """A forecaster that uses `columns` (M0_COLUMNS or M1_COLUMNS) and chooses its own penalty each time."""
    def forecast(train, new):
        X, y = train[columns].to_numpy(float), train["y"].to_numpy(float)
        lam, errors = select_lambda(X, y, grid)
        pred = ridge_predict(ridge_fit(X, y, lam), new[columns].to_numpy(float))
        return {"pred": float(pred[0, 0]), "errors": errors, "lam": lam}
    return forecast


# ---------------------------------------------------------------- walk-forward

def forecast_one(train, new, forecaster):
    """One forecast with its 80% interval. `train` must end before `new` starts."""
    if len(new) != 1 or not train.index.max() < new.index.min():
        raise ValueError("need exactly one new row, later than every training row")
    if train["y"].isna().any():
        raise ValueError("a training row has no y")
    out = forecaster(train, new.drop(columns="y", errors="ignore"))
    lo, hi = out["pred"] + np.quantile(out["errors"], INTERVAL_QUANTILES)
    return {"pred": out["pred"], "lo80": float(lo), "hi80": float(hi), "lam": out["lam"]}


def walk_forward(table, forecaster, initial=INITIAL_WINDOW):
    """Forecast every month after the initial window, one step ahead. `table` must have y in every row."""
    if table["y"].isna().any() or not table.index.is_monotonic_increasing:
        raise ValueError("walk_forward needs time order and an observed y in every row")
    rows = []
    for train_rows, target in walk_forward_origins(len(table), initial):
        new = table.iloc[[target]]
        out = forecast_one(table.iloc[train_rows], new, forecaster)
        rows.append({"target": new.index[0], "actual": float(new["y"].iloc[0]),
                     "n_train": len(train_rows), **out})
    return pd.DataFrame(rows).set_index("target")


# ---------------------------------------------------------------- scores and rules

def skill_score(e_model, e_ref):
    """1 - MSE(model) / MSE(reference). Positive means the model has the smaller squared error."""
    return float(1 - np.mean(np.square(e_model)) / np.mean(np.square(e_ref)))


def moving_block_indices(n, block=BOOT_BLOCK, n_boot=BOOT_N, seed=SEED):
    """[n_boot, n] row numbers: random blocks of consecutive months, joined and cut to length n."""
    if not 1 <= block <= n:
        raise ValueError("block length must be between 1 and the number of months")
    rng = np.random.default_rng(seed)
    n_blocks = -(-n // block)                                     # rounded up
    starts = rng.integers(0, n - block + 1, size=(n_boot, n_blocks))
    return (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]


def block_bootstrap_skill(e_model, e_ref, level, block=BOOT_BLOCK, n_boot=BOOT_N, seed=SEED):
    """Skill score with a percentile interval. Both error series are resampled with the SAME months."""
    e_model, e_ref = np.asarray(e_model, float), np.asarray(e_ref, float)
    if e_model.shape != e_ref.shape or e_model.ndim != 1 or np.isnan(e_model + e_ref).any():
        raise ValueError("need two error series of the same months, with no gaps")
    idx = moving_block_indices(len(e_model), block, n_boot, seed)
    boot = 1 - (e_model[idx] ** 2).mean(axis=1) / (e_ref[idx] ** 2).mean(axis=1)
    lo, hi = np.quantile(boot, [(1 - level) / 2, (1 + level) / 2])
    return {"skill": skill_score(e_model, e_ref), "lo": float(lo), "hi": float(hi),
            "level": level, "n_months": len(e_model)}


def confirmatory_pass(lo):
    """H1-H3: the lower bound of the 96.7% interval is above zero."""
    return lo > 0


def control_outcome(lo, hi):
    """H4, H5, from the 95% interval.

    'includes_zero'  control passes
    'above_zero'     positive effect: leakage failure rule
    'below_zero'     control rule not met, M1 worse than M0 (Amendment 2; not the leakage rule)
    """
    if lo > 0:
        return "above_zero"
    if hi < 0:
        return "below_zero"
    return "includes_zero"


def interval_coverage(actual, lo, hi):
    """Share of outcomes inside the interval, and its mean width (check 2.1)."""
    actual, lo, hi = (np.asarray(v, float) for v in (actual, lo, hi))
    return {"coverage": float(np.mean((actual >= lo) & (actual <= hi))),
            "mean_width": float(np.mean(hi - lo)), "n_months": len(actual)}
