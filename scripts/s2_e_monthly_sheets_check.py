"""Session 2, task E: do the monthly ("...сараар") sheets of 2023-year-end and 2024-12 hold full monthly values?

THROWAWAY CHECK, NOT A PARSER. It reads the sheets only to count months and sum values against annual totals.
Run from repo root:  py -B -I scripts/s2_e_monthly_sheets_check.py
Reads data/raw/2023/2023-year-end.xlsx, data/raw/2024/2024-12.xlsx, data/interim/gaali_annual/01.csv (read-only).
Values are thousand USD. Totals come from file 01 (annual extract) and from each file's own Appendix 1.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import xlsx_io as xt  # noqa: E402  (pandas.read_excel reader; replaced scripts/xlsx_text.py)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "interim"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def rows_of(path, name):
    i = xt.sheet_names(path).index(name)
    return list(xt.iter_rows(path, i))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tot = {r["year"]: (float(r["export_value"]), float(r["import_value"]))
           for r in csv.DictReader(open(OUT / "gaali_annual" / "01.csv", encoding="utf-8"))}
    print("annual totals from file 01 (thousand USD):", {y: tot[y] for y in ("2023", "2024")})

    # -------- 2023-year-end: long format, one row per item x month (rows with no trade are simply absent)
    p = RAW / "2023" / "2023-year-end.xlsx"
    print("\n== 2023-year-end.xlsx")
    res = {}
    for flow, sheet, k in (("export", "Экспорт сараар", 0), ("import", "Импорт сараар", 1)):
        rs = rows_of(p, sheet)[1:]
        by_m = defaultdict(float)
        codes = set()
        n_missing_val = 0
        for _, c in rs:
            v = f(c.get(7))
            if v is None:
                n_missing_val += 1
                continue
            by_m[c.get(3)] += v
            codes.add(c.get(0))
        months = sorted(by_m)
        total = sum(by_m.values())
        res[flow] = by_m
        print(f"{flow}: rows={len(rs)}, months present={months}, distinct item codes={len(codes)}, rows without a value={n_missing_val}")
        print(f"   sum over all rows = {total:,.2f} vs file 01 {tot['2023'][k]:,.2f}  (diff {total - tot['2023'][k]:+,.2f}, {100 * (total - tot['2023'][k]) / tot['2023'][k]:+.3f}%)")
        print("   by month:", {m[4:]: round(v, 1) for m, v in sorted(by_m.items())})

    # -------- 2024-12: both years side by side
    p = RAW / "2024" / "2024-12.xlsx"
    print("\n== 2024-12.xlsx (columns: export 2023 qty/value, export 2024 qty/value, import 2023 qty/value, import 2024 qty/value)")
    sheets = {"8.1 хэсгээр сараар": (2, 3, [4, 6, 8, 10]),   # (month col, first data col, value cols) -> value columns are the 'Amount' ones
              "8.2 бүлгээр сараар": (2, 3, [4, 6, 8, 10]),
              "8.3 зүйлээр сараар": (3, 4, [5, 7, 9, 11]),
              "8.4 8 орноор сараар": (2, 3, [4, 6, 8, 10])}
    mt = {}
    for sh, (mc, _, vc) in sheets.items():
        rs = [c for rn, c in rows_of(p, sh) if rn >= 7]      # rows 1-6 are titles and headers; data starts at row 7
        agg = {k: defaultdict(float) for k in ("exp23", "exp24", "imp23", "imp24")}
        months = set()
        codes = set()
        for c in rs:
            m = c.get(mc)
            if not m or not re.fullmatch(r"\d\d", m):
                continue
            months.add(m)
            codes.add(c.get(0))
            for key, col in zip(("exp23", "exp24", "imp23", "imp24"), vc):
                v = f(c.get(col))
                if v is not None:
                    agg[key][m] += v
        mt[sh] = agg
        print(f"\n{sh}: data rows={len(rs)}, distinct codes={len(codes)}, months present={sorted(months)}")
        for key, y, k in (("exp23", "2023", 0), ("exp24", "2024", 0), ("imp23", "2023", 1), ("imp24", "2024", 1)):
            s = sum(agg[key].values())
            print(f"   {key}: sum {s:>16,.2f} vs file 01 {tot[y][k]:>16,.2f} ({100 * (s - tot[y][k]) / tot[y][k]:+.3f}%)")

    # -------- cross-check: 2023 monthly totals, three ways
    print("\n== 2023 monthly totals: 2023-year-end vs 2024-12 (chapters sheet 8.2), thousand USD")
    a = mt["8.2 бүлгээр сараар"]
    for flow, key in (("export", "exp23"), ("import", "imp23")):
        worst = 0.0
        line = []
        for m in range(1, 13):
            x = res[flow].get(f"2023{m:02d}", 0.0)
            y = a[key].get(f"{m:02d}", 0.0)
            worst = max(worst, abs(x - y))
            line.append(f"{m:02d}: {x:,.0f}/{y:,.0f}")
        print(f"{flow}: month: yearEnd/2024-12 -> " + "; ".join(line))
        print(f"   largest monthly disagreement: {worst:,.2f}")

    # -------- cross-check against differences of cumulative reports (Appendix 1: col 2 = prior year, col 3 = current year)
    print("\n== 2023 months from differencing cumulative reports (Appendix 1, current-year column) vs monthly sheets")

    def appendix1(path):
        names = xt.sheet_names(path)
        if "1" not in names:
            return None
        e = i = None
        hdr_ok = False
        for rn, c in xt.iter_rows(path, names.index("1")):
            if rn > 40:
                break
            if "он" in str(c.get(3, "")) and "он" in str(c.get(2, "")):
                hdr_ok = True
            lab = str(c.get(0, "")).strip()
            if re.fullmatch(r"[AА]\.\s*Экспорт", lab):
                e = (f(c.get(2)), f(c.get(3)))
            if re.fullmatch(r"Б\.\s*Импорт", lab):
                i = (f(c.get(2)), f(c.get(3)))
        return {"export": e, "import": i, "header_has_two_years": hdr_ok}

    cum23 = {}
    for n in (1, 2, 3, 4, 5, 7, 10, 11, 12):
        cum23[n] = appendix1(RAW / "2023" / f"2023-{n}.xlsx")
    bad = [n for n, v in cum23.items() if not v or not v["export"] or not v["import"] or not v["header_has_two_years"]]
    print("   cuts whose Appendix 1 could not be read as (prior, current) for both flows:", bad or "none")
    for flow, key in (("export", "exp23"), ("import", "imp23")):
        idx = 0 if flow == "export" else 1
        cur = {n: cum23[n][flow][1] for n in cum23}
        mon = a[key]
        print(f"   {flow}: cumulative cuts 2023 (thousand USD):", {n: round(v) for n, v in cur.items()})
        for lo, hi in ((1, 2), (2, 3), (3, 4), (4, 5), (10, 11), (11, 12)):
            d = cur[hi] - cur[lo]
            m = mon.get(f"{hi:02d}", 0.0)
            print(f"     month {hi:02d}: cut{hi} - cut{lo} = {d:>12,.1f} | monthly sheet {m:>12,.1f} | diff {m - d:+10,.1f} ({100 * (m - d) / d:+.3f}%)")
        print(f"     month 01: cut1 = {cur[1]:,.1f} | monthly sheet {mon.get('01', 0):,.1f} | diff {mon.get('01', 0) - cur[1]:+,.1f}")
        j = cur[7] - cur[5]
        m = mon.get("06", 0) + mon.get("07", 0)
        print(f"     Jun+Jul: cut7 - cut5 = {j:,.1f} | monthly sheet {m:,.1f} | diff {m - j:+,.1f} ({100 * (m - j) / j:+.3f}%)")
        j = cur[10] - cur[7]
        m = sum(mon.get(f"{x:02d}", 0) for x in (8, 9, 10))
        print(f"     Aug+Sep+Oct: cut10 - cut7 = {j:,.1f} | monthly sheet {m:,.1f} | diff {m - j:+,.1f} ({100 * (m - j) / j:+.3f}%)")
        print(f"     full year: cut12 = {cur[12]:,.1f} | monthly sheets sum {sum(mon.values()):,.1f} | file 01 {tot['2023'][idx]:,.1f}")

    # -------- the gap-fill lead: do prior-year columns of the 2023 cuts reproduce the 2022 cuts we hold?
    print("\n== lead for the 2022 hole: prior-year column of the 2023 cuts vs the 2022 cuts held (cumulative, thousand USD)")
    for n in (1, 2, 3, 4, 5, 12):
        own = appendix1(RAW / "2022" / (f"2022-{n}.xlsx" if n != 12 else "2022-year-end.xlsx"))
        for flow in ("export", "import"):
            prior = cum23[n][flow][0]
            if own and own[flow]:
                o = own[flow][1]
                print(f"   2022 first {n:>2} months, {flow}: from 2022 report {o:>14,.1f} | from 2023 report's prior-year column {prior:>14,.1f} | diff {prior - o:+,.1f}")
    print("   2022 cumulative cuts that the 2023 prior-year columns would ADD (cuts missing from data/raw/2022):",
          {n: {fl: round(cum23[n][fl][0]) for fl in ('export', 'import')} for n in (7, 10, 11)})
    print("   still missing for 2022 even after that: first 6, 8 and 9 months (2023 has no cuts 6, 8, 9 to read a prior-year column from)")


if __name__ == "__main__":
    main()
