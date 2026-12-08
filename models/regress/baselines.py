"""The three baselines of docs/preregistrations.md, Amendment 2, items 1-3, and the best-baseline choice of item 10.

Each baseline is a FORECASTER in the sense of models/validation.py:  forecaster(train, new) -> {"pred", "errors", "lam"}.
It therefore runs in validation.walk_forward on exactly the folds M0 and M1 use (section 2.2), and its 80% interval
comes from its errors on the same 36 inner months (item 8). The fold rule and least squares are called from
models/validation.py, not copied.
"""
import numpy as np

from models import validation as V

BASELINES = ("seasonal_naive", "last_value", "ar1")       # the order of section 2.2; it also breaks exact ties


def inner_rows(train):
    """Row numbers of the 36 inner validation months: the last three 12-month blocks of the harness (items 5, 8)."""
    return np.concatenate([val for _, val in V.inner_folds(len(train))])


def last_value(train, new):
    """Item 1: no price change. The forecast of delta-log p is 0, so each inner error is the change itself."""
    y = train["y"].to_numpy(float)
    return {"pred": 0.0, "errors": y[inner_rows(train)] - 0.0, "lam": np.nan}


def year_before(train, months):
    """delta-log p of the same calendar month one year earlier, looked up by month (not by row)."""
    wanted = [m - 12 for m in months]
    missing = [str(m) for m in wanted if m not in train.index]
    if missing:
        raise ValueError(f"seasonal naive needs the change of {missing} in the training rows")
    return train.loc[wanted, "y"].to_numpy(float)


def seasonal_naive(train, new):
    """Item 2: delta-log p of the same month one year before the target."""
    val = inner_rows(train)
    errors = train["y"].to_numpy(float)[val] - year_before(train, train.index[val])
    return {"pred": float(year_before(train, [new.index[0]])[0]), "errors": errors, "lam": np.nan}


def ar1(train, new):
    """Item 3: least squares with an intercept of delta-log p on its first lag, refitted on the expanding window.

    Least squares is validation.ridge_fit at penalty 0 (tested equal to least squares in test_validation.py).
    Inner errors: each 12-month block is predicted by a fit on the rows before it, as for the ridge models.
    """
    X, y = train[["price_lag1"]].to_numpy(float), train["y"].to_numpy(float)
    errors = np.concatenate([y[val] - V.ridge_predict(V.ridge_fit(X[fit], y[fit], 0.0), X[val])[:, 0]
                             for fit, val in V.inner_folds(len(y))])
    pred = V.ridge_predict(V.ridge_fit(X, y, 0.0), new[["price_lag1"]].to_numpy(float))[0, 0]
    return {"pred": float(pred), "errors": errors, "lam": np.nan}


FORECASTERS = {"seasonal_naive": seasonal_naive, "last_value": last_value, "ar1": ar1}


def best_baseline(errors):
    """Item 10: the baseline with the lowest MSE over the test months, chosen once (not inside each resample).

    `errors` maps each of the three names to its test-month errors (actual minus forecast), all on the same months.
    Returns (name, {name: mse}). An exact tie goes to the earlier name in BASELINES.
    """
    if set(errors) != set(BASELINES):
        raise ValueError(f"need errors for exactly {BASELINES}")
    if len({len(np.asarray(errors[b])) for b in BASELINES}) != 1:
        raise ValueError("the baselines were not scored on the same number of months")
    mse = {b: float(np.mean(np.square(errors[b]))) for b in BASELINES}
    return min(BASELINES, key=lambda b: mse[b]), mse
