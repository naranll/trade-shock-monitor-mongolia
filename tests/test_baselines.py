"""The three baselines and the best-baseline choice (docs/preregistrations.md, Amendment 2, items 1-3, 8 and 10).

Made-up series only.
"""
import numpy as np
import pandas as pd
import pytest

from models import features as F
from models import validation as V
from models.regress import baselines as B


def toy_table(y, start="2011-02", lag0=0.0):
    """A table with y and price_lag1 only (all the baselines use). Row k has y[k]; price_lag1 is the previous y,
    and lag0 is the change before the first row."""
    y = np.asarray(y, float)
    idx = pd.period_range(start, periods=len(y), freq="M")
    return pd.DataFrame({"y": y, "price_lag1": np.concatenate([[lag0], y[:-1]])}, index=idx)


def split(table, n_train):
    """Training rows, and the target row without y, as walk_forward hands them to a forecaster."""
    return table.iloc[:n_train], table.iloc[[n_train]].drop(columns="y")


def made_up_levels(n=96, seed=1):
    rng = np.random.default_rng(seed)

    def level(start, length):
        return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, length))),
                         index=pd.period_range(start, periods=length, freq="M"))

    return level("2011-01", n), level("2010-01", n + 12), level("2010-01", n + 12)


# ---------------------------------------------------------------- the registered list

def test_the_three_registered_baselines_in_the_registered_order():
    assert B.BASELINES == ("seasonal_naive", "last_value", "ar1")       # section 2.2 lists them in this order
    assert B.FORECASTERS == {"seasonal_naive": B.seasonal_naive, "last_value": B.last_value, "ar1": B.ar1}


# ---------------------------------------------------------------- item 1: last value

def test_last_value_forecasts_no_change_and_its_errors_are_the_last_36_changes():
    y = np.random.default_rng(0).normal(size=61)
    train, new = split(toy_table(y), 60)
    out = B.last_value(train, new)
    assert out["pred"] == 0.0 and np.isnan(out["lam"])
    assert np.array_equal(out["errors"], y[24:60])                     # actual minus 0, inner months 24..59


# ---------------------------------------------------------------- item 2: seasonal naive

def test_seasonal_naive_is_the_change_one_year_before_the_target():
    y = np.arange(1, 74) / 1000                                        # change of row k is (k + 1) / 1000
    train, new = split(toy_table(y), 72)
    out = B.seasonal_naive(train, new)
    assert out["pred"] == pytest.approx(y[60])                         # row 72 - 12
    assert np.allclose(out["errors"], 12 / 1000)                       # y_s - y_(s-12) on rows 36..71
    assert len(out["errors"]) == 36 and np.isnan(out["lam"])


def test_seasonal_naive_looks_up_the_calendar_month_not_a_row_offset():
    table = toy_table(np.arange(1, 74) / 1000)
    train, new = split(table, 72)
    train = train.drop(index=pd.Period("2015-02", "M"))                # the month one year before the target
    with pytest.raises(ValueError, match="2015-02"):
        B.seasonal_naive(train, new)


# ---------------------------------------------------------------- item 3: AR(1)

def test_ar1_recovers_an_exact_ar1():
    """y_t = 0.002 - y_(t-1) exactly. (A slope inside (-1, 1) settles to a constant, and a constant lag has no slope.)"""
    y = [0.01]
    for _ in range(72):
        y.append(0.002 - y[-1])
    train, new = split(toy_table(y, lag0=0.002 - y[0]), 72)
    out = B.ar1(train, new)
    assert out["pred"] == pytest.approx(0.002 - y[71], abs=1e-12)
    assert np.allclose(out["errors"], 0, atol=1e-12) and np.isnan(out["lam"])


def test_ar1_is_least_squares_with_an_intercept_by_hand():
    """Forecast from a fit on every training row; inner errors from a fit on the rows before each 12-month block."""
    rng = np.random.default_rng(4)
    y = rng.normal(size=81)
    table = toy_table(y)
    train, new = split(table, 80)
    out = B.ar1(train, new)

    def fit(rows):
        A = np.column_stack([np.ones(len(rows)), rows["price_lag1"]])
        return np.linalg.lstsq(A, rows["y"], rcond=None)[0]

    a, b = fit(train)
    assert out["pred"] == pytest.approx(a + b * y[79])
    expected = []
    for start in (44, 56, 68):                                         # the last three blocks of 12 in 80 rows
        a, b = fit(train.iloc[:start])
        block = train.iloc[start:start + 12]
        expected.extend(block["y"] - (a + b * block["price_lag1"]))
    assert np.allclose(out["errors"], expected)


# ---------------------------------------------------------------- the forecaster contract and leakage

@pytest.mark.parametrize("name", ["seasonal_naive", "last_value", "ar1"])
def test_every_baseline_runs_in_the_harness_with_the_same_36_inner_months(name):
    price, fx, fao = made_up_levels()
    table = F.design_matrix(price, fx, fao)
    train, new = table.iloc[:70], table.iloc[[70]].drop(columns="y")
    out = B.FORECASTERS[name](train, new)
    assert len(out["errors"]) == 36 and np.isfinite(out["pred"])
    result = V.walk_forward(table, B.FORECASTERS[name])
    assert len(result) == len(table) - V.INITIAL_WINDOW and (result["lo80"] <= result["hi80"]).all()


@pytest.mark.parametrize("name", ["seasonal_naive", "last_value", "ar1"])
def test_a_baseline_forecast_does_not_move_when_the_future_changes(name):
    price, fx, fao = made_up_levels()
    T = pd.Period("2018-03", "M")
    before = V.walk_forward(F.design_matrix(price, fx, fao), B.FORECASTERS[name]).loc[:T]
    price2 = price.copy()
    price2[price2.index >= T] *= 2
    after = V.walk_forward(F.design_matrix(price2, fx, fao), B.FORECASTERS[name]).loc[:T]
    pd.testing.assert_frame_equal(before.drop(columns="actual"), after.drop(columns="actual"))
    assert before.loc[T, "actual"] != after.loc[T, "actual"]


# ---------------------------------------------------------------- item 10: the best baseline

def test_best_baseline_has_the_lowest_mse_over_the_test_months():
    errors = {"seasonal_naive": np.array([1.0, -1.0]), "last_value": np.array([0.5, 0.5]),
              "ar1": np.array([0.9, 0.0])}
    best, mse = B.best_baseline(errors)
    assert best == "last_value" and mse == pytest.approx({"seasonal_naive": 1.0, "last_value": 0.25, "ar1": 0.405})


def test_a_tie_goes_to_the_first_baseline_in_the_registered_order():
    e = np.array([1.0, 2.0])
    assert B.best_baseline({"ar1": e, "last_value": e, "seasonal_naive": e})[0] == "seasonal_naive"
    assert B.best_baseline({"ar1": e, "last_value": e, "seasonal_naive": e + 1})[0] == "last_value"


def test_best_baseline_needs_all_three_on_the_same_months():
    e = np.ones(3)
    with pytest.raises(ValueError):
        B.best_baseline({"last_value": e, "ar1": e})
    with pytest.raises(ValueError):
        B.best_baseline({"seasonal_naive": e, "last_value": e, "ar1": np.ones(4)})
