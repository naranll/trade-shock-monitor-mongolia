"""Bank of Mongolia exchange rates (MNT per 1 USD and per 1 CNY): daily file -> monthly average.

Raw input : data/raw/fx/currency-rate-USD_2010.xlsx, currency-rate-CNY.xlsx   (read-only)
            currency-rate-USD.xlsx (2015 onwards) is no longer built from: the tests use it as a cross-check.
Clean out : data/clean/fx_monthly.parquet, 2010-01 to 2026-11

What the files say and do not say:
  * columns are `Date` and `<code> - <currency name>`; newest first;
  * one row per calendar day, except that the USD file has no weekend rows before April 2011 and a few single
    days are absent. Missing days are NOT filled;
  * CNY starts in 2015, so it is empty (0 days) for 2010-2014;
  * the file does NOT say which rate type it is (official, average, end of period). Bank of Mongolia publishes
    one official rate per day, so it is most likely that, but this is an inference, not something in the file.
"""
import warnings

import pandas as pd

from . import RAW, CLEAN

FX_DIR = RAW / "fx"
CURRENCIES = {"USD": "mnt_per_usd", "CNY": "mnt_per_cny"}
SOURCE_FILES = {"USD": "currency-rate-USD_2010.xlsx", "CNY": "currency-rate-CNY.xlsx"}
OLD_USD_FILE = "currency-rate-USD.xlsx"
LAST_MONTH = "2026-11"      # the USD file also holds the first days of 2026-12; they are left out


def read_fx_daily(code, file_name=None):
    """One workbook -> DataFrame(date, rate), as stored. `file_name` reads another file than the one built from."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = pd.read_excel(FX_DIR / (file_name or SOURCE_FILES[code]), engine="openpyxl")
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
    """Arithmetic mean of every daily row the file holds for the month. Nothing is filled in.

    From April 2011 the files have a row for weekends and holidays too (carrying a published rate); before that
    the USD file has no weekend rows, so those months average fewer days.

    `n_days_<name>` is how many days the mean rests on; a month with fewer days than the calendar has is partial.
    """
    g = daily.groupby(daily["day"].dt.to_period("M"))[name]
    out = pd.DataFrame({name: g.mean(), f"n_days_{name}": g.size()}).reset_index().rename(columns={"day": "month"})
    return out


def build_fx_monthly():
    parts = []
    for code, name in CURRENCIES.items():
        parts.append(monthly_average(to_daily(read_fx_daily(code), name), name))
    m = parts[0].merge(parts[1], on="month", how="outer", validate="1:1").sort_values("month")
    m = m[m["month"] <= pd.Period(LAST_MONTH, freq="M")].reset_index(drop=True)
    m["days_in_month"] = m["month"].dt.days_in_month
    short = []
    for name in CURRENCIES.values():
        n = m[f"n_days_{name}"].fillna(0).astype("int64")      # 0 = no data for this currency in this month
        m[f"n_days_{name}"] = n
        short.append((n > 0) & (n < m["days_in_month"]))       # an absent currency does not make a month partial
    m["partial_month"] = short[0] | short[1]
    m["month"] = m["month"].astype(str)
    both = "; ".join(SOURCE_FILES.values())
    m["source_file"] = m["mnt_per_cny"].notna().map({True: both, False: SOURCE_FILES["USD"]})
    return m


def write_fx_monthly():
    CLEAN.mkdir(parents=True, exist_ok=True)
    df = build_fx_monthly()
    df.to_parquet(CLEAN / "fx_monthly.parquet", index=False)
    return df
