"""Bank of Mongolia exchange rates (MNT per 1 USD and per 1 CNY): daily file -> monthly average.

Raw input : data/raw/fx/currency-rate-USD.xlsx, currency-rate-CNY.xlsx   (read-only)
Clean out : data/clean/fx_monthly.parquet

What the files say and do not say:
  * columns are `Date` and `<code> - <currency name>`; one row per calendar day, newest first;
  * the file does NOT say which rate type it is (official, average, end of period). Bank of Mongolia publishes
    one official rate per day, so it is most likely that, but this is an inference, not something in the file.
"""
import warnings

import pandas as pd

from . import RAW, CLEAN

FX_DIR = RAW / "fx"
CURRENCIES = {"USD": "mnt_per_usd", "CNY": "mnt_per_cny"}


def read_fx_daily(code):
    """One workbook -> DataFrame(date, rate). The timestamp 08:00 is dropped: the rate belongs to the calendar day."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = pd.read_excel(FX_DIR / f"currency-rate-{code}.xlsx", engine="openpyxl")
    raw.columns = ["date", "rate"]
    return raw


def profile_fx(raw):
    """Facts about one raw daily file: rows, range, duplicates, missing calendar days, time-of-day, carried values."""
    d = pd.to_datetime(raw["date"])
    days = d.dt.normalize()
    full = pd.date_range(days.min(), days.max(), freq="D")
    s = raw.assign(day=days).sort_values("day")
    return {"rows": len(raw), "first_day": days.min().date(), "last_day": days.max().date(),
            "duplicate_days": int(days.duplicated().sum()), "missing_calendar_days": int(len(full.difference(days))),
            "time_of_day_values": sorted(d.dt.strftime("%H:%M").unique()),
            "null_rates": int(raw["rate"].isna().sum()),
            "share_equal_to_previous_day": round(float((s["rate"].diff() == 0).mean()), 3),
            "min": float(raw["rate"].min()), "max": float(raw["rate"].max())}


def to_daily(raw, name):
    """Typed daily series: calendar day (no time) and a float rate."""
    out = pd.DataFrame({"day": pd.to_datetime(raw["date"]).dt.normalize(), name: pd.to_numeric(raw["rate"])})
    if out["day"].duplicated().any():
        raise ValueError("duplicate days in FX file")
    return out.sort_values("day").reset_index(drop=True)


def monthly_average(daily, name):
    """Arithmetic mean of every calendar day in the month (weekends and holidays carry the last published rate).

    `n_days_<name>` is how many days the mean rests on; a month with fewer days than the calendar has is partial.
    """
    g = daily.groupby(daily["day"].dt.to_period("M"))[name]
    out = pd.DataFrame({name: g.mean(), f"n_days_{name}": g.size()}).reset_index().rename(columns={"day": "month"})
    return out


def build_fx_monthly():
    parts = []
    for code, name in CURRENCIES.items():
        parts.append(monthly_average(to_daily(read_fx_daily(code), name), name))
    m = parts[0].merge(parts[1], on="month", how="outer", validate="1:1").sort_values("month").reset_index(drop=True)
    m["days_in_month"] = m["month"].dt.days_in_month
    m["partial_month"] = (m["n_days_mnt_per_usd"] < m["days_in_month"]) | (m["n_days_mnt_per_cny"] < m["days_in_month"])
    m["month"] = m["month"].astype(str)
    m["source_file"] = "currency-rate-USD.xlsx; currency-rate-CNY.xlsx"
    return m


def write_fx_monthly():
    CLEAN.mkdir(parents=True, exist_ok=True)
    df = build_fx_monthly()
    df.to_parquet(CLEAN / "fx_monthly.parquet", index=False)
    return df
