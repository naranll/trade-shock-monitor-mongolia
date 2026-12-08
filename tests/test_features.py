"""The M0 / M1 table. Made-up series, except the last test, which counts real months and fits nothing."""
import numpy as np
import pandas as pd
import pytest

from conftest import load_clean
from models import features as F

MUTTON = "Хонины мах, ястай, кг"


def months(start, n):
    return pd.period_range(start, periods=n, freq="M")


def level_with_changes(changes, start):
    """A level series whose delta-log in the 2nd, 3rd, ... month equals `changes`."""
    values = 100 * np.exp(np.concatenate([[0.0], np.cumsum(changes)]))
    return pd.Series(values, index=months(start, len(values)))


def numbered(start, n, offset):
    """delta-log of the k-th month after `start` equals (offset + k) / 10000, so a lag can be read off."""
    return level_with_changes([(offset + k) / 10000 for k in range(1, n)], start)


def test_national_median_by_hand():
    prices = pd.DataFrame({"good": "g", "month": ["2020-01"] * 3 + ["2020-02"] * 3,
                           "aimag": list("abc") * 2, "price_mnt": [10, 30, 20, 100, 400, 200]})
    assert F.national_median(prices, "g", n_units=3).tolist() == [20, 200]


def test_national_median_refuses_a_missing_unit():
    prices = pd.DataFrame({"good": "g", "month": ["2020-01", "2020-01", "2020-02"],
                           "aimag": ["a", "b", "a"], "price_mnt": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError, match="without 2 units"):
        F.national_median(prices, "g", n_units=2)


def test_dlog_refuses_a_skipped_month():
    s = pd.Series([1.0, 2.0], index=pd.PeriodIndex(["2020-01", "2020-03"], freq="M"))
    with pytest.raises(ValueError, match="skips"):
        F.dlog(s)


def test_every_lag_is_counted_from_the_target_month():
    price, fx, fao = numbered("2015-01", 36, 100), numbered("2014-01", 48, 200), numbered("2014-01", 48, 300)
    table = F.design_matrix(price, fx, fao)
    t = pd.Period("2017-05", "M")
    k_price = (t - pd.Period("2015-01", "M")).n          # month number of t in each series
    k_driver = (t - pd.Period("2014-01", "M")).n
    row = table.loc[t]
    assert row["y"] * 10000 == pytest.approx(100 + k_price)
    assert row["price_lag1"] * 10000 == pytest.approx(100 + k_price - 1)
    for lag in (2, 3, 6):
        assert row[f"fx_lag{lag}"] * 10000 == pytest.approx(200 + k_driver - lag)
        assert row[f"fao_lag{lag}"] * 10000 == pytest.approx(300 + k_driver - lag)
    assert row["month_05"] == 1 and row[F.MONTH_COLUMNS].sum() == 1


def test_m1_adds_exactly_the_three_fao_terms():
    assert [c for c in F.M1_COLUMNS if c not in F.M0_COLUMNS] == ["fao_lag2", "fao_lag3", "fao_lag6"]
    assert set(F.M0_COLUMNS) < set(F.M1_COLUMNS) and len(F.M0_COLUMNS) == 16


def test_data_after_the_origin_does_not_reach_the_row():
    """For target t: change prices from t on, and FX and FAO from t-1 on. The predictors must not move."""
    price, fx, fao = numbered("2015-01", 36, 0), numbered("2014-01", 48, 0), numbered("2014-01", 48, 0)
    t = pd.Period("2017-05", "M")
    before = F.design_matrix(price, fx, fao).loc[:t, F.M1_COLUMNS]
    price2, fx2, fao2 = price.copy(), fx.copy(), fao.copy()
    price2[price2.index >= t] *= 3
    fx2[fx2.index >= t - 1] *= 5
    fao2[fao2.index >= t - 1] *= 7
    after = F.design_matrix(price2, fx2, fao2).loc[:t, F.M1_COLUMNS]
    pd.testing.assert_frame_equal(before, after)


def test_next_month_adds_one_row_without_y():
    price, fx, fao = numbered("2015-01", 36, 0), numbered("2014-01", 48, 0), numbered("2014-01", 48, 0)
    plain = F.design_matrix(price, fx, fao)
    extra = F.design_matrix(price, fx, fao, next_month=True)
    assert extra.index[-1] == price.index[-1] + 1 and np.isnan(extra["y"].iloc[-1])
    pd.testing.assert_frame_equal(extra.iloc[:-1], plain)


def test_a_driver_that_ends_too_early_is_an_error():
    price, fx = numbered("2015-01", 36, 0), numbered("2014-01", 48, 0)
    with pytest.raises(ValueError):
        F.design_matrix(price, fx, fx[:"2016-06"])


@pytest.mark.needs("clean")
def test_real_mutton_months_match_amendment_2():
    """Counts months only. Nothing is fitted and no value is compared."""
    prices, fx, fao = (load_clean(n) for n in ("nso_prices_monthly", "fx_monthly", "fao_ffpi_monthly"))
    price = F.national_median(prices, MUTTON)
    assert (str(price.index[0]), str(price.index[-1]), len(price)) == ("2010-12", "2026-10", 191)
    assert fx["month"].min() == "2010-01"
    table = F.design_matrix(price, F.monthly_series(fx, "mnt_per_usd"), F.monthly_series(fao, "meat"))
    assert (str(table.index[0]), str(table.index[59]), str(table.index[60]), str(table.index[-1])) == (
        "2011-02", "2016-01", "2016-02", "2026-10")
    assert len(table) - 60 == 129
