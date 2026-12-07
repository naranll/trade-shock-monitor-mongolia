"""NSO key-goods exports (33 goods) and imports (48 goods): cumulative-within-year tables -> monthly values.

Raw input : data/raw/statics-center/ЭКСПОРТЫН ЗАРИМ ГОЛ НЭРИЙН ... (өссөн дүн) ... .csv  and  ИМПОРТЫН ЗАРИМ ...
            (named .csv, really .xlsx workbooks; one row per indicator x good x month)
Clean out : data/clean/nso_trade_monthly.parquet

The month column is "first n months of the year", so the value for month n is the cumulative figure of month n
minus the cumulative figure of month n-1 (January is its own cumulative figure). Revisions make this noisy:
session 2 found differences up to about 2% against revised monthly sheets (docs/session2_report.md section E).
Rule 4: quantity units live in the good's label ("(тн)", "(мян.тн)"); quantities of different goods are never added.
"""
import re
import warnings

import numpy as np
import pandas as pd

from . import RAW, CLEAN

STATS = RAW / "statics-center"
TABLES = {"export": "ЭКСПОРТЫН ЗАРИМ*", "import": "ИМПОРТЫН ЗАРИМ*"}
INDICATOR = {"Тоо хэмжээ": "qty", "Үнийн дүн(мян.ам.долл)": "value_kusd"}
LABEL_RE = re.compile(r"^(.*?)\s*\(([^()]*)\)\s*$")

# Review order requested by the owner: meat lines first, then flour, sugar, rice, fuel, then everything else.
FOCUS = [
    ("meat", ["Үхрийн хөлдүү мах", "Адууны мах", "Малын дайвар бүтээгдэхүүн", "Богийн өлөн гэдэс"]),
    ("flour", ["Гурил"]),
    ("sugar", ["Элсэн чихэр"]),
    ("rice", ["Цагаан будаа"]),
    ("fuel", ["Автобензин", "Дизель түлш", "Онгоцны түлш", "Түлшний мазут"]),
]


def read_cumulative_table(flow):
    """One raw workbook -> DataFrame of text: indicator_raw, good_label, month, value_raw, source_row."""
    path = next(STATS.glob(TABLES[flow]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = pd.read_excel(path, dtype=str, keep_default_na=False, engine="openpyxl")
    df.columns = ["indicator_raw", "good_label", "month", "value_raw"]
    df["source_row"] = df.index + 2                       # header is Excel row 1
    df["flow"] = flow
    df["source_file"] = path.name
    return df


def split_label(df):
    """'Үхрийн хөлдүү мах (тн)' -> good 'Үхрийн хөлдүү мах', unit_label 'тн'. A label without brackets has no unit."""
    df = df.copy()
    parts = df["good_label"].str.strip().str.extract(LABEL_RE)
    has = parts[0].notna()
    df["good"] = np.where(has, parts[0], df["good_label"].str.strip())
    df["unit_label"] = np.where(has, parts[1], "")
    return df


def map_indicator(df):
    df = df.copy()
    unknown = set(df["indicator_raw"]) - set(INDICATOR)
    if unknown:
        raise ValueError(f"unknown indicators {unknown}")
    df["indicator"] = df["indicator_raw"].map(INDICATOR)
    return df


def parse_values(df):
    """Blank -> NaN (kept as missing, not filled). Anything else must be a number."""
    df = df.copy()
    num = pd.to_numeric(df["value_raw"].replace("", None), errors="coerce")
    if (num.isna() & (df["value_raw"] != "")).any():
        raise ValueError("non-numeric value text")
    df["cum_value"] = num
    return df


def add_calendar(df):
    df = df.copy()
    df["year"] = df["month"].str[:4].astype(int)
    df["month_num"] = df["month"].str[5:7].astype(int)
    df["date"] = pd.to_datetime(df["month"] + "-01")
    return df


def complete_month_grid(df):
    """Add a row for every month that should exist (Jan..Dec; Jan..last month for the last year) so gaps are visible.

    A missing month then shows up as a row with cum_value NaN instead of silently vanishing.
    """
    keys = ["flow", "good", "unit_label", "indicator"]
    last_year, last_month = df["year"].max(), df.loc[df["year"] == df["year"].max(), "month_num"].max()
    first_year = df["year"].min()
    months = [(y, m) for y in range(first_year, last_year + 1) for m in range(1, 13)
              if (y, m) <= (last_year, last_month)]
    grid = pd.MultiIndex.from_product([df[keys].drop_duplicates().itertuples(index=False, name=None), months])
    g = pd.DataFrame([(*k, y, m) for k, (y, m) in grid], columns=keys + ["year", "month_num"])
    out = g.merge(df[keys + ["year", "month_num", "cum_value", "source_file", "source_row"]], on=keys + ["year", "month_num"],
                  how="left", validate="1:1")
    out["month"] = out["year"].astype(str) + "-" + out["month_num"].astype(str).str.zfill(2)
    out["date"] = pd.to_datetime(out["month"] + "-01")
    return out.sort_values(keys + ["year", "month_num"]).reset_index(drop=True)


def decumulate(df):
    """monthly = cum(n) - cum(n-1) inside one (flow, good, indicator, year); January = cum(1).

    flag: ok | cum_missing (this month blank) | prior_missing (previous month blank, so no difference) | negative.
    """
    keys = ["flow", "good", "unit_label", "indicator", "year"]
    df = df.sort_values(keys + ["month_num"]).copy()
    prev = df.groupby(keys)["cum_value"].shift(1)
    df["monthly_value"] = np.where(df["month_num"] == 1, df["cum_value"], df["cum_value"] - prev)
    df["monthly_value"] = df["monthly_value"].round(4)               # raw has 2 decimals; removes float noise
    flag = np.full(len(df), "ok", dtype=object)
    flag[(df["month_num"] > 1).values & prev.isna().values] = "prior_missing"
    flag[df["cum_value"].isna().values] = "cum_missing"
    flag[(df["monthly_value"] < 0).values] = "negative"
    df["flag"] = flag
    df.loc[df["flag"].isin(["cum_missing", "prior_missing"]), "monthly_value"] = np.nan
    return df.reset_index(drop=True)


def add_focus_group(df):
    """Review group: meat first, then flour, sugar, rice, fuel; everything else 'other'."""
    lookup = {g: name for name, goods in FOCUS for g in goods}
    df = df.copy()
    df["focus_group"] = df["good"].map(lookup).fillna("other")
    order = {name: i for i, (name, _) in enumerate(FOCUS)}
    df["focus_order"] = df["focus_group"].map(order).fillna(len(FOCUS)).astype(int)
    return df


def sum_back_check(df):
    """For every (flow, good, indicator, year) with no flagged month: sum of months == last cumulative figure."""
    keys = ["flow", "good", "unit_label", "indicator", "year"]
    rows = []
    for k, g in df.groupby(keys):
        if (g["flag"] != "ok").any() and not g["flag"].eq("negative").all():
            clean = g["flag"].isin(["ok", "negative"]).all()
        else:
            clean = True
        if not clean:
            continue
        last = g.sort_values("month_num").iloc[-1]
        rows.append((*k, round(g["monthly_value"].sum(), 4), last["cum_value"], last["month_num"]))
    out = pd.DataFrame(rows, columns=keys + ["sum_of_months", "last_cumulative", "last_month"])
    out["abs_diff"] = (out["sum_of_months"] - out["last_cumulative"]).abs()
    return out


def build_nso_trade_monthly():
    parts = []
    for flow in TABLES:
        d = add_calendar(parse_values(map_indicator(split_label(read_cumulative_table(flow)))))
        parts.append(d)
    raw = pd.concat(parts, ignore_index=True)
    df = decumulate(complete_month_grid(raw))
    df = add_focus_group(df)
    cols = ["flow", "focus_group", "good", "unit_label", "indicator", "year", "month_num", "month", "date",
            "cum_value", "monthly_value", "flag", "source_file", "source_row", "focus_order"]
    df = df[cols].sort_values(["flow", "focus_order", "good", "indicator", "date"]).reset_index(drop=True)
    return df.drop(columns="focus_order")


def write_nso_trade_monthly():
    CLEAN.mkdir(parents=True, exist_ok=True)
    df = build_nso_trade_monthly()
    df.to_parquet(CLEAN / "nso_trade_monthly.parquet", index=False)
    return df


def annual_figures(df, good, indicator):
    """Last cumulative figure of each year for one good (the December figure; 2026 = Jan-Oct)."""
    g = df[(df["good"] == good) & (df["indicator"] == indicator)]
    return g.sort_values("month_num").groupby("year").tail(1).set_index("year")["cum_value"]


def reconcile_with_gaali(nso, by_hs):
    """NSO annual frozen beef / horse meat quantity (tonnes) vs gaali table 02 for HS 0202 / 0205 (kg).

    Unit conversion used: gaali quantity is in kg ('кг'), NSO is in tonnes ('тн'), so gaali_tonnes = gaali_kg / 1000.
    Compared on the export side only (the NSO table is exports), HS code x unit 'кг' only (rule 4).
    """
    pairs = [("Үхрийн хөлдүү мах", "0202"), ("Адууны мах", "0205")]
    rows = []
    for good, hs4 in pairs:
        for ind, col in (("qty", "exp_qty"), ("value_kusd", "exp_value_kusd")):
            n = annual_figures(nso[nso["flow"] == "export"], good, ind)
            g = by_hs[(by_hs["hs4"] == hs4) & (by_hs["unit"] == "кг")].set_index("year")[col]
            if ind == "qty":
                g = g / 1000.0
            j = pd.concat([n.rename("nso"), g.rename("gaali")], axis=1)
            j = j[(j.index >= 2016)]
            j["good"], j["hs4"], j["indicator"] = good, hs4, ind
            j["ratio_nso_over_gaali"] = j["nso"] / j["gaali"]
            rows.append(j.reset_index().rename(columns={"index": "year"}))
    return pd.concat(rows, ignore_index=True)
