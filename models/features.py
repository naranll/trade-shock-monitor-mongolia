"""Turn monthly levels into the M0 / M1 table of docs/preregistrations.md section 1.

One row = one TARGET month t.
    y            delta-log price of month t
    month_01..12 which calendar month t is
    price_lag1   delta-log price of t-1
    fx_lag2/3/6  delta-log MNT per USD of t-2, t-3, t-6
    fao_lag2/3/6 delta-log FAO sub-index of t-2, t-3, t-6   (M1 only)
Lags are counted from the target month. The forecast origin is t-1, so no column uses data after the origin.
These functions build tables only. They fit nothing.
"""
import numpy as np
import pandas as pd

LAGS = (2, 3, 6)
MONTH_COLUMNS = [f"month_{m:02d}" for m in range(1, 13)]
M0_COLUMNS = MONTH_COLUMNS + ["price_lag1"] + [f"fx_lag{k}" for k in LAGS]
M1_COLUMNS = M0_COLUMNS + [f"fao_lag{k}" for k in LAGS]
N_UNITS = 22                                   # 21 aimags and Ulaanbaatar


def monthly_series(table, column):
    """One column of a clean table with a `month` text column, indexed by calendar month."""
    s = table.set_index(pd.PeriodIndex(table["month"], freq="M"))[column].astype(float)
    return s.sort_index()


def national_median(prices, good, n_units=N_UNITS):
    """Median price over all units, month by month. Raises if any month does not have every unit."""
    rows = prices[prices["good"] == good]
    if rows.empty:
        raise ValueError(f"no rows for good {good!r}")
    count = rows.groupby("month")["aimag"].nunique()
    short = count[count != n_units]
    if len(short):
        raise ValueError(f"months without {n_units} units: {dict(short)}")
    median = rows.groupby("month")["price_mnt"].median()
    median.index = pd.PeriodIndex(median.index, freq="M")
    return median.sort_index()


def check_no_gaps(s):
    """A lag of k rows is a lag of k months only if no month is skipped and no value is empty."""
    expected = pd.period_range(s.index.min(), s.index.max(), freq="M")
    if not s.index.equals(expected):
        raise ValueError("the series skips or repeats a month, or is not sorted")
    if s.isna().any() or (s <= 0).any():
        raise ValueError("a level is empty or not positive")


def dlog(s):
    """Month-on-month log change. The first month has none and is dropped."""
    check_no_gaps(s)
    return np.log(s).diff().iloc[1:]


def design_matrix(price, fx, fao, next_month=False):
    """The table described at the top, with the columns of M1 (M0 uses a subset, so both share every row).

    price, fx, fao: monthly LEVELS indexed by month.
    next_month=True adds one row for the month after the last price (the real forecast); its y is empty.
    """
    d_price, d_fx, d_fao = dlog(price), dlog(fx), dlog(fao)
    end = d_price.index[-1] + (1 if next_month else 0)
    months = pd.period_range(d_price.index[0], end, freq="M")
    # start every column from the earliest month any series has, so that early lags are not lost
    first = min(d_price.index[0], d_fx.index[0], d_fao.index[0])
    full = pd.period_range(first, end, freq="M")
    p, x, a = d_price.reindex(full), d_fx.reindex(full), d_fao.reindex(full)

    table = pd.DataFrame(index=full)
    table["y"] = p
    for m, name in enumerate(MONTH_COLUMNS, start=1):
        table[name] = (full.month == m).astype(float)
    table["price_lag1"] = p.shift(1)
    for k in LAGS:
        table[f"fx_lag{k}"] = x.shift(k)
        table[f"fao_lag{k}"] = a.shift(k)
    table = table.loc[months, ["y"] + M1_COLUMNS].dropna(subset=M1_COLUMNS)

    observed = table["y"].notna()
    if observed.sum() != len(table) - int(next_month):
        raise ValueError("a predictor series ends too early, or y is empty inside the sample")
    if not table.index.equals(pd.period_range(table.index[0], end, freq="M")):
        raise ValueError("rows are missing inside the sample (a predictor series has a hole)")
    return table
