"""The walk-forward harness, on made-up series only."""
import numpy as np
import pandas as pd
import pytest

from models import features as F
from models import validation as V


def made_up_levels(n=96, seed=1):
    """Random-walk levels for price, FX and FAO. FX and FAO start one year before the price."""
    rng = np.random.default_rng(seed)

    def level(start, length):
        values = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, length)))
        return pd.Series(values, index=pd.period_range(start, periods=length, freq="M"))

    return level("2011-01", n), level("2010-01", n + 12), level("2010-01", n + 12)


# ---------------------------------------------------------------- the pre-registered constants

def test_constants_are_the_registered_ones():
    assert V.INITIAL_WINDOW == 60 and (V.BOOT_BLOCK, V.BOOT_N) == (6, 5000)
    assert len(V.RIDGE_GRID) == 13
    assert V.RIDGE_GRID[0] == pytest.approx(0.001) and V.RIDGE_GRID[-1] == pytest.approx(1000)
    assert np.allclose(np.diff(np.log10(V.RIDGE_GRID)), 0.5)
    assert V.CONTROL_LEVEL == 0.95 and (1 - V.CONFIRMATORY_LEVEL) / 2 == pytest.approx(0.05 / 3)


# ---------------------------------------------------------------- splits

def test_mutton_sized_sample_has_129_origins():
    origins = list(V.walk_forward_origins(189))           # 2011-02 .. 2026-10
    assert len(origins) == 129
    assert len(origins[0][0]) == 60 and origins[0][1] == 60 and origins[-1][1] == 188
    assert all(train.max() == target - 1 for train, target in origins)


def test_inner_folds_are_three_years_and_look_only_backwards():
    folds = list(V.inner_folds(60))
    assert [(len(fit), val[0], val[-1]) for fit, val in folds] == [(24, 24, 35), (36, 36, 47), (48, 48, 59)]
    assert all(fit.max() < val.min() for fit, val in folds)
    with pytest.raises(ValueError):
        list(V.inner_folds(36))


# ---------------------------------------------------------------- ridge

def random_problem(n=40, p=4, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(5, [1, 10, 0.1, 3], size=(n, p))
    return X, X @ np.array([1.0, -0.2, 3.0, 0.0]) + 2 + rng.normal(0, 1, n)


def test_zero_penalty_is_least_squares():
    X, y = random_problem()
    A = np.column_stack([np.ones(len(y)), X])
    expected = A @ np.linalg.lstsq(A, y, rcond=None)[0]
    assert np.allclose(V.ridge_predict(V.ridge_fit(X, y, 0.0), X)[:, 0], expected)


def test_ridge_matches_the_textbook_formula():
    X, y = random_problem()
    Z = (X - X.mean(0)) / X.std(0)
    expected = np.linalg.solve(Z.T @ Z + 7.0 * np.eye(4), Z.T @ (y - y.mean()))
    assert np.allclose(V.ridge_fit(X, y, [7.0])["coef"][0], expected)


def test_huge_penalty_predicts_the_training_mean():
    X, y = random_problem()
    assert np.allclose(V.ridge_predict(V.ridge_fit(X, y, 1e12), X), y.mean(), atol=1e-6)


def test_twelve_dummies_and_a_constant_column_do_not_break_the_fit():
    dummies = np.tile(np.eye(12), (3, 1))
    X = np.column_stack([dummies, np.ones(36)])
    y = np.tile(np.arange(12.0), 3)
    pred = V.ridge_predict(V.ridge_fit(X, y, [0.0, 0.001]), X)
    assert np.allclose(pred[:, 0], y) and np.allclose(pred[:, 1], y, atol=0.01)


def test_prediction_uses_the_training_scale_only():
    X, y = random_problem()
    model = V.ridge_fit(X, y, [1.0])
    alone = V.ridge_predict(model, X[:1])
    with_outlier = V.ridge_predict(model, np.vstack([X[:1], X[1:2] * 1000]))
    assert np.allclose(alone[0], with_outlier[0])


def test_a_tie_goes_to_the_larger_penalty():
    X, _ = random_problem(n=60)
    lam, errors = V.select_lambda(X, np.full(60, 3.0))     # every penalty is exact
    assert lam == V.RIDGE_GRID[-1] and len(errors) == 36


def test_a_clear_signal_gets_a_small_penalty_and_noise_a_large_one():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(120, 3))
    strong, _ = V.select_lambda(X, 5 * X[:, 0] + rng.normal(0, 0.1, 120))
    none, _ = V.select_lambda(X, rng.normal(size=120))
    assert strong < 1 and none >= 10          # below 1 the error curve of the signal case is almost flat


# ---------------------------------------------------------------- leakage

def test_walk_forward_cannot_see_the_target_or_the_future():
    """Change prices from month T on, and FX and FAO from T-1 on: no forecast up to T may change."""
    price, fx, fao = made_up_levels()
    T = pd.Period("2018-03", "M")
    forecaster = V.ridge_forecaster(F.M1_COLUMNS)
    before = V.walk_forward(F.design_matrix(price, fx, fao), forecaster).loc[:T]
    price2, fx2, fao2 = price.copy(), fx.copy(), fao.copy()
    price2[price2.index >= T] *= 2
    fx2[fx2.index >= T - 1] *= 3
    fao2[fao2.index >= T - 1] *= 4
    after = V.walk_forward(F.design_matrix(price2, fx2, fao2), forecaster).loc[:T]
    assert len(before) > 5
    pd.testing.assert_frame_equal(before.drop(columns="actual"), after.drop(columns="actual"))
    assert before.loc[T, "actual"] != after.loc[T, "actual"]      # the change really happened


def test_the_forecaster_never_receives_the_target_y():
    price, fx, fao = made_up_levels(n=70)
    seen = []

    def spy(train, new):
        seen.append(("y" in new.columns, train.index.max() < new.index.min()))
        return {"pred": 0.0, "errors": np.zeros(36), "lam": np.nan}

    V.walk_forward(F.design_matrix(price, fx, fao), spy)
    assert seen and all(has_y is False and earlier for has_y, earlier in seen)


def test_forecast_one_refuses_a_training_row_from_the_target_month():
    price, fx, fao = made_up_levels(n=70)
    table = F.design_matrix(price, fx, fao)
    with pytest.raises(ValueError, match="later than"):
        V.forecast_one(table, table.iloc[[-1]], V.ridge_forecaster(F.M0_COLUMNS))


def test_interval_is_the_forecast_plus_the_inner_error_quantiles():
    price, fx, fao = made_up_levels(n=70)
    table = F.design_matrix(price, fx, fao)
    errors = np.linspace(-1, 1, 36)
    out = V.forecast_one(table.iloc[:-1], table.iloc[[-1]],
                         lambda train, new: {"pred": 10.0, "errors": errors, "lam": 1.0})
    assert out["lo80"] == pytest.approx(9.2) and out["hi80"] == pytest.approx(10.8)


def test_the_real_forecast_row_works_without_y():
    price, fx, fao = made_up_levels(n=70)
    table = F.design_matrix(price, fx, fao, next_month=True)
    out = V.forecast_one(table.iloc[:-1], table.iloc[[-1]], V.ridge_forecaster(F.M0_COLUMNS))
    assert out["lo80"] < out["hi80"] and np.isfinite(out["pred"])


# ---------------------------------------------------------------- scores and rules

def test_skill_score_by_hand():
    assert V.skill_score([1, 1], [2, 2]) == pytest.approx(0.75)


def test_blocks_are_consecutive_months_inside_the_sample():
    idx = V.moving_block_indices(129, n_boot=200)
    assert idx.shape == (200, 129) and idx.min() >= 0 and idx.max() <= 128
    inside_block = np.arange(128) % 6 != 5
    assert (np.diff(idx, axis=1)[:, inside_block] == 1).all()
    assert idx.max() == 128 and idx.min() == 0             # both ends can be drawn


def test_identical_errors_give_zero_skill_and_a_zero_interval():
    e = np.random.default_rng(0).normal(size=129)
    out = V.block_bootstrap_skill(e, e, V.CONTROL_LEVEL)
    assert (out["skill"], out["lo"], out["hi"], out["n_months"]) == (0.0, 0.0, 0.0, 129)


def test_bootstrap_is_reproducible_and_sees_a_clearly_better_model():
    e = np.random.default_rng(0).normal(size=129)
    a = V.block_bootstrap_skill(0.5 * e, e, V.CONFIRMATORY_LEVEL)
    assert a == V.block_bootstrap_skill(0.5 * e, e, V.CONFIRMATORY_LEVEL)
    assert a["skill"] == pytest.approx(0.75) and V.confirmatory_pass(a["lo"])


def test_the_confirmatory_interval_is_wider_than_the_control_one():
    rng = np.random.default_rng(5)
    e_ref, e_model = rng.normal(size=129), rng.normal(size=129)
    c = V.block_bootstrap_skill(e_model, e_ref, V.CONTROL_LEVEL)
    k = V.block_bootstrap_skill(e_model, e_ref, V.CONFIRMATORY_LEVEL)
    assert k["lo"] < c["lo"] and k["hi"] > c["hi"]


@pytest.mark.parametrize("lo, hi, expected", [(-0.1, 0.1, "includes_zero"), (0.01, 0.1, "above_zero"),
                                              (-0.1, -0.01, "below_zero"), (0.0, 0.0, "includes_zero")])
def test_control_outcome(lo, hi, expected):
    assert V.control_outcome(lo, hi) == expected


def test_coverage_and_width_by_hand():
    out = V.interval_coverage(actual=[0, 5, 2], lo=[-1, 0, 2], hi=[1, 4, 3])
    assert out["coverage"] == pytest.approx(2 / 3) and out["mean_width"] == pytest.approx(7 / 3)


# ---------------------------------------------------------------- added after the power-simulation audit (2026-12-08)

def test_the_window_expands_from_the_first_row():
    origins = list(V.walk_forward_origins(189))
    assert all(train[0] == 0 and len(train) == target for train, target in origins)
    assert len(origins[-1][0]) == 188


def test_the_defaults_the_simulation_relies_on_are_the_registered_ones():
    """power.py calls these with their defaults, so a changed default must fail here."""
    assert V.SEED == 20261208
    assert V.ridge_forecaster.__defaults__[0] is V.RIDGE_GRID
    assert V.select_lambda.__defaults__[0] is V.RIDGE_GRID
    assert V.moving_block_indices.__defaults__ == (6, 5000, 20261208)
    assert V.block_bootstrap_skill.__defaults__ == (6, 5000, 20261208)
    assert V.walk_forward.__defaults__ == (60,) and V.inner_folds.__defaults__ == (3, 12)


def test_bootstrap_bounds_use_linear_interpolation_by_hand():
    """Amendment 2, item 11: percentiles interpolate linearly between order statistics."""
    rng = np.random.default_rng(2)
    e_ref, e_model = rng.normal(size=20), rng.normal(size=20)
    out = V.block_bootstrap_skill(e_model, e_ref, 0.95, block=6, n_boot=7, seed=11)
    idx = V.moving_block_indices(20, 6, 7, 11)
    boot = np.sort(1 - (e_model[idx] ** 2).mean(axis=1) / (e_ref[idx] ** 2).mean(axis=1))
    pos = 0.025 * 6                                               # (n_boot - 1) * q
    expected_lo = boot[0] + (pos - 0) * (boot[1] - boot[0])
    assert out["lo"] == pytest.approx(expected_lo, abs=1e-15)
    assert out["lo"] != pytest.approx(boot[0], abs=1e-6)           # 'lower' or 'nearest' would give boot[0]


def test_the_confirmatory_rule_is_strict_at_zero():
    assert not V.confirmatory_pass(0.0) and V.confirmatory_pass(1e-12)
