"""FAO Food Price Index (FFPI): monthly nominal and real series, one row per month.

Raw input : data/raw/fao/ffpi-data-2026-12.xlsx   (read-only; sheets Indices_Monthly and Indices_Monthly_Real)
Clean out : data/clean/fao_ffpi_monthly.parquet
Checks    : food_price_indices_data.csv (nominal only) and the Annual / Annual_Real sheets.

Columns are picked by their HEADER NAME, never by position: the two monthly sheets do not line up (the real
sheet has an extra year column on the left), and both can hold stray cells far to the right.
The index is 2014-2016 = 100. It is a world price index in no currency: it is not a Mongolian price.
"""
import warnings
from datetime import datetime

import pandas as pd

from . import RAW, CLEAN

FAO_DIR = RAW / "fao"
WORKBOOK = FAO_DIR / "ffpi-data-2026-12.xlsx"
CSV_FILE = FAO_DIR / "food_price_indices_data.csv"
BASE_PERIOD = "2014-2016=100"

SERIES = ["fpi", "meat", "dairy", "cereals", "oils", "sugar"]
SHORT_NAMES = ["Food Price Index", "Meat", "Dairy", "Cereals", "Oils", "Sugar"]          # nominal sheet and CSV
LONG_NAMES = ["Food Price Index", "Meat Price Index", "Dairy Price Index",
              "Cereals Price Index", "Oils Price Index", "Sugar Price Index"]            # the other three sheets

# sheet name -> (header of the period column, the six header names we require, in SERIES order)
SHEETS = {"Indices_Monthly": ("Date", SHORT_NAMES), "Indices_Monthly_Real": ("Month", LONG_NAMES),
          "Annual": ("Year", LONG_NAMES), "Annual_Real": ("Year", LONG_NAMES)}


def select_by_header(grid, period_name, names):
    """Find the header row and return the period column plus the six series, picked by header name.

    `grid` is a sheet read with no header. Raises if a name is missing or appears twice, so a changed layout
    stops the build instead of silently shifting a column.
    """
    wanted = [period_name] + list(names)
    header_rows = [i for i, row in grid.head(10).iterrows() if period_name in [str(v).strip() for v in row]]
    if len(header_rows) != 1:
        raise ValueError(f"expected one header row holding '{period_name}', found {len(header_rows)}")
    head = header_rows[0]
    labels = [str(v).strip() for v in grid.loc[head]]
    counts = {n: labels.count(n) for n in wanted}
    if any(c != 1 for c in counts.values()):
        raise ValueError(f"header names must each appear exactly once, got {counts}")
    out = grid.loc[head + 1:, [labels.index(n) for n in wanted]].copy()
    out.columns = ["period"] + SERIES
    return out


def read_sheet(sheet, path=WORKBOOK):
    """One sheet of the workbook -> DataFrame(period, six series, source_row). Still has blank rows."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        grid = pd.read_excel(path, sheet_name=sheet, header=None, engine="openpyxl")
    out = select_by_header(grid, *SHEETS[sheet])
    out["source_row"] = out.index + 1                  # Excel row number
    return out


def parse_monthly(raw):
    """Keep the rows that hold a month, type the values and add `month` (YYYY-MM)."""
    d = raw[raw["period"].map(lambda v: isinstance(v, datetime) and pd.notna(v))].copy()
    d["date"] = pd.to_datetime(d["period"])
    d[SERIES] = d[SERIES].apply(pd.to_numeric)         # raises on text in a value cell
    if d[SERIES].isna().any().any():
        raise ValueError("a month has a blank index value")
    d["month"] = d["date"].dt.strftime("%Y-%m")
    return d[["month", "date"] + SERIES + ["source_row"]].reset_index(drop=True)


def check_continuous(months):
    """Raise unless the months are in order with no gap and no repeat."""
    expected = pd.period_range(months.iloc[0], months.iloc[-1], freq="M").strftime("%Y-%m").tolist()
    if months.tolist() != expected:
        raise ValueError("FAO months are not continuous")


def check_base_period(path=WORKBOOK):
    """Both monthly sheets must say 2014-2016=100 near the top; FAO changes its base from time to time."""
    for sheet in ("Indices_Monthly", "Indices_Monthly_Real"):
        top = pd.read_excel(path, sheet_name=sheet, header=None, nrows=3, engine="openpyxl")
        if BASE_PERIOD not in [str(v).strip() for v in top.values.ravel()]:
            raise ValueError(f"{sheet}: base period is not {BASE_PERIOD}")


def build_fao_ffpi_monthly():
    """Nominal and real monthly indices side by side. Real columns end in `_real`."""
    check_base_period()
    nominal = parse_monthly(read_sheet("Indices_Monthly"))
    real = parse_monthly(read_sheet("Indices_Monthly_Real"))
    check_continuous(nominal["month"])
    if nominal["month"].tolist() != real["month"].tolist():
        raise ValueError("nominal and real sheets cover different months")
    real = real.drop(columns="date").rename(columns={**{s: f"{s}_real" for s in SERIES},
                                                    "source_row": "source_row_real"})
    out = nominal.merge(real, on="month", validate="1:1")
    out["base_period"] = BASE_PERIOD
    out["source_file"] = WORKBOOK.name
    return out[["month", "date"] + SERIES + [f"{s}_real" for s in SERIES]
               + ["base_period", "source_file", "source_row", "source_row_real"]]


def read_ffpi_csv(path=CSV_FILE):
    """The CSV copy of the nominal monthly series (rounded values), columns picked by header name."""
    grid = pd.read_csv(path, header=None, dtype=str, encoding="utf-8-sig")
    d = select_by_header(grid, "Date", SHORT_NAMES)
    d = d[d["period"].str.fullmatch(r"\d{4}-\d{2}", na=False)].rename(columns={"period": "month"})
    d[SERIES] = d[SERIES].apply(pd.to_numeric)
    return d.reset_index(drop=True)


def csv_differences(monthly, csv_table):
    """Largest absolute difference per series between the workbook and the CSV, on the same months."""
    if monthly["month"].tolist() != csv_table["month"].tolist():
        raise ValueError("the CSV and the workbook cover different months")
    return (monthly[SERIES] - csv_table[SERIES]).abs().max()


def annual_vs_monthly(monthly, real=False):
    """For each year: Annual sheet value minus the mean of that year's months, and how many months there are."""
    raw = read_sheet("Annual_Real" if real else "Annual")
    annual = raw[raw["period"].map(lambda v: isinstance(v, int))]      # skips blanks and stray dates
    annual = annual.set_index(annual["period"].astype(int))[SERIES].astype(float)
    cols = [f"{s}_real" for s in SERIES] if real else SERIES
    by_year = monthly.groupby(monthly["date"].dt.year)[cols]
    means = by_year.mean()
    means.columns = SERIES
    if annual.index.tolist() != means.index.tolist():
        raise ValueError("the annual sheet and the monthly sheet cover different years")
    out = annual - means
    out["n_months"] = by_year.size()
    return out


def write_fao_ffpi_monthly():
    CLEAN.mkdir(parents=True, exist_ok=True)
    df = build_fao_ffpi_monthly()
    df.to_parquet(CLEAN / "fao_ffpi_monthly.parquet", index=False)
    return df
