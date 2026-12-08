"""Counts for Amendment 5, item 25: months and units per good. No price is loaded; nothing is fitted or differenced.

    py -I scripts/count_h1_h4_samples.py

Reads `month`, `aimag` and `good` from the price table (not `price_mnt`), and the FX and FAO files to know which
months they cover. Prints counts and month labels only. Writes nothing.

A row of the clean price table is one unit-month WITH a price: empty source cells are dropped by the cleaning step,
and tests/test_nso_prices.py checks that every price is present and positive and that no unit-month repeats.

Which months get a row is taken from features.design_matrix itself, run on constant dummy series that carry the
real month labels, so the answer is the one the runner will get and no real value is differenced.

Before printing H1-H4 the script counts mutton the same way and stops unless it reproduces Amendment 2.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from models import features as F  # noqa: E402
from models import validation as V  # noqa: E402

DATA_DIR = ROOT / "data" / "clean"
H5_SUMMARY = ROOT / "models" / "out" / "h5" / "summary.json"
ORIGIN = pd.Period("2026-10", "M")                 # Amendment 5, items 25 and 30
MIN_TEST_MONTHS = 60                               # item 25: fewer than this is "not testable with this panel"
FX_COLUMN = "mnt_per_usd"
GOODS = (                                          # Amendment 5, item 24
    ("H1", "first-grade flour", "Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн", "cereals"),
    ("H2", "sugar", "Элсэн чихэр, задгай, кг, импортын", "sugar"),
    ("H3", "vegetable oil", "Ургамлын тос, 1 л, импортын", "oils"),
    ("H4", "loose milk", "Сүү, үнээний, задгай, л", "dairy"),
)
MUTTON = ("Хонины мах, ястай, кг", "meat")
MUTTON_AMENDMENT_2 = {"panel_months": 191, "panel_first": "2010-12", "panel_last": "2026-10", "n_short": 0,
                      "first_row": "2011-02", "window_last": "2016-01", "n_test": 129}


def count_good(units_table, good, fx_s, fao_s, origin=ORIGIN):
    """Counts for one good. units_table holds month, aimag, good only; fx_s and fao_s are cut at the origin."""
    rows = units_table[units_table["good"] == good]
    if rows.empty:
        raise ValueError(f"no rows for good {good!r}")
    rows = rows.assign(month=pd.PeriodIndex(rows["month"], freq="M"))
    n_after = int((rows["month"] > origin).sum())
    rows = rows[rows["month"] <= origin]
    units = rows.groupby("month")["aimag"].nunique()
    panel_first, panel_last, panel_months = units.index.min(), units.index.max(), len(units)
    units = units.reindex(pd.period_range(panel_first, origin, freq="M"), fill_value=0)  # a month with no row: 0 units
    short = units[units != F.N_UNITS]

    # item 25: the longest run of consecutive months with all 22 units that ends at the origin
    start = (short.index.max() + 1) if len(short) else panel_first
    run = pd.period_range(start, origin, freq="M")

    out = {"panel_months": panel_months, "panel_first": str(panel_first), "panel_last": str(panel_last),
           "n_short": len(short), "short": {str(m): int(n) for m, n in short.items()},
           "unit_names": int(rows["aimag"].nunique()), "duplicates": int(rows.duplicated(["month", "aimag"]).sum()),
           "rows_after_origin": n_after, "run_first": str(run[0]) if len(run) else None, "run_months": len(run),
           "n_rows": 0, "first_row": None, "window_last": None, "first_test": None, "last_row": None}
    if len(run) >= 3:                               # fewer months cannot give one row with price_lag1
        ones = [pd.Series(1.0, index=i) for i in (run, fx_s.index, fao_s.index)]
        table = F.design_matrix(*ones)
        out.update(n_rows=len(table), first_row=str(table.index[0]), last_row=str(table.index[-1]))
        if len(table) >= V.INITIAL_WINDOW:
            out["window_last"] = str(table.index[V.INITIAL_WINDOW - 1])
        if len(table) > V.INITIAL_WINDOW:
            out["first_test"] = str(table.index[V.INITIAL_WINDOW])
    out["n_test"] = max(out["n_rows"] - V.INITIAL_WINDOW, 0)
    out["testable"] = out["n_test"] >= MIN_TEST_MONTHS
    return out


def table_row(ident, c):
    """One row of the item 25 table."""
    panel = f"{c['panel_months']} ({c['panel_first']} to {c['panel_last']})"
    if c["n_short"] == 0:
        complete = "yes"
    elif c["run_months"]:
        complete = (f"no: {c['n_short']} months short; used {c['run_first']} to {ORIGIN} "
                    f"({c['run_months']} months)")
    else:
        complete = f"no: {c['n_short']} months short, the origin among them"
    window = f"{c['first_row']} to {c['window_last']}" if c["window_last"] else "none"
    test = f"{c['n_test']} ({c['first_test']} to {c['last_row']})" if c["n_test"] else "0"
    if not c["testable"]:
        test += ": not testable with this panel"
    return f"| {ident} | {panel} | {complete} | {c['first_row'] or 'none'} | {window} | {test} |"


def detail_lines(ident, name, c):
    lines = [f"{ident} {name}: {c['unit_names']} distinct unit names, {c['duplicates']} repeated unit-months, "
             f"{c['rows_after_origin']} rows after {ORIGIN}, {c['n_rows']} table rows"]
    if c["n_short"]:
        shown = list(c["short"].items())[-12:]
        more = f" (latest {len(shown)} of {c['n_short']})" if c["n_short"] > len(shown) else ""
        lines.append("    months without 22 units, with the unit count" + more + ": "
                     + ", ".join(f"{m} ({n})" for m, n in shown))
    return lines


def check_vintage(data_dir, summary_path):
    """Item 30: the same three files the H5 run used."""
    recorded = json.loads(Path(summary_path).read_text(encoding="utf-8"))["data_vintage"]
    for name in ("prices", "fx", "fao"):
        path = Path(data_dir) / recorded[name]["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != recorded[name]["sha256"]:
            raise ValueError(f"{path.name} is not the file the H5 run used (sha256 differs); counts not taken")


def report(data_dir=DATA_DIR, summary_path=H5_SUMMARY):
    data_dir = Path(data_dir)
    check_vintage(data_dir, summary_path)
    units = pd.read_parquet(data_dir / "nso_prices_monthly.parquet", columns=["month", "aimag", "good"])
    fx = pd.read_parquet(data_dir / "fx_monthly.parquet", columns=["month", FX_COLUMN])
    fao_columns = [g[3] for g in GOODS] + [MUTTON[1]]
    fao = pd.read_parquet(data_dir / "fao_ffpi_monthly.parquet", columns=["month"] + fao_columns)

    def count(good, fao_column):
        fx_s, fao_s = F.monthly_series(fx, FX_COLUMN), F.monthly_series(fao, fao_column)
        fx_s, fao_s = fx_s[fx_s.index <= ORIGIN], fao_s[fao_s.index <= ORIGIN]
        for s in (fx_s, fao_s):
            F.check_no_gaps(s)                      # no hole, no empty value; raises without showing any value
        return count_good(units, good, fx_s, fao_s)

    mutton = count(*MUTTON)
    got = {k: mutton[k] for k in MUTTON_AMENDMENT_2}
    if got != MUTTON_AMENDMENT_2:
        raise ValueError(f"self-check failed: mutton counts {got} are not Amendment 2's {MUTTON_AMENDMENT_2}")

    counts = [(ident, name, count(good, column)) for ident, name, good, column in GOODS]
    lines = [f"Counts for Amendment 5, item 25. Origin {ORIGIN}. No price loaded, nothing fitted or differenced.",
             "Data files: same sha256 as the H5 run.",
             "Self-check: mutton reproduces Amendment 2 (191 months, first row 2011-02, 129 test months).",
             "FX and the five FAO columns used: no missing month and no empty value up to the origin.",
             "",
             "| ID | Panel months | All 22 units in every month? | First row with every predictor "
             "| Initial window (60 rows) | Test months |",
             "|---|---|---|---|---|---|"]
    lines += [table_row(ident, c) for ident, _, c in counts]
    lines.append("")
    for ident, name, c in counts:
        lines += detail_lines(ident, name, c)
    return "\n".join(lines)


def main():
    try:
        print(report())
    except ValueError as err:
        sys.exit(f"refusing: {err}")


if __name__ == "__main__":
    main()
