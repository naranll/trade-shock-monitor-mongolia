"""Session 2, task C: NSO monthly price panel (43 goods x 27 geographies x 191 months).

Run from repo root:   py -B -I scripts/s2_nso_price_panel.py
Input : data/raw/statics-center/ГОЛ НЭРИЙН ЗАРИМ БАРААНЫ ДУНДАЖ ҮНЭ ... .csv   (really an .xlsx workbook)
        data/raw/data-mn/weekly-{mutton,beef,flour}-prices-aimags-all-mn.csv     (real CSV)
Output: data/interim/nso_prices/
    nso_prices_long.csv           one row per NON-MISSING (geo, good, month); missing cells are not written
    coverage_by_series.csv        per (aimag, good): non-null months, first/last, longest gap
    coverage_by_good.csv          per good, summarised over the 21 aimags
    coverage_by_aimag.csv         per aimag, summarised over the 43 goods
    level_shift_2022_08.csv       per good: robust z of the cross-aimag median monthly change, months around 2022-08
    weekly_vs_nso.csv             per (good pair, aimag): correlation and mean abs difference, 2024-01..2026-10
    panel_log.txt                 everything printed

Prices are Mongolian tugrik (the file's Metadata sheet says "Хэмжих нэгж: Төгрөг"). Not thousand USD.
"""
import csv
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import xlsx_io as xt  # noqa: E402  (pandas.read_excel reader; replaced scripts/xlsx_text.py)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "interim" / "nso_prices"
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s)


# Unit as STATED in the good's own label. Blank = the label does not say (we do not guess).
UNIT = {
    "Цагаан будаа, кг": "кг", "Шар будаа, задгай, кг, импортын": "кг",
    "Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн": "кг", "Гурил, 2-р зэрэг, савласан, кг, дотоодын үйлдвэрийн": "кг",
    "Талх, зүсээгүй, ш": "ш", "Үхрийн мах, ястай, кг": "кг", "Үхрийн мах, гуяны цул, кг": "кг",
    "Хонины мах, ястай, кг": "кг", "Ямааны мах, ястай, кг": "кг", "Тахианы мах, гуя, кг, импортын": "кг",
    "Адууны мах, ястай, кг": "кг", "Сүү, үнээний, задгай, л": "л", "Сүү, савласан, хайрцагтай, 1 л, дотоодын үйлдвэрийн": "1 л",
    "Тараг, задгай, 1 л": "1 л", "Өндөг, ш, дотоодын": "ш", "Ургамлын тос, 1 л, импортын": "1 л",
    "Мандарин, кг, импортын": "кг", "Алим, шар, кг, импортын": "кг", "Үзэм, кг, импортын": "кг",
    "Байцаа, кг, импортын": "кг", "Улаан лооль, бөөрөнхий, кг, импортын": "кг", "Амтат чинжүү, кг, импортын": "кг",
    "Лууван, кг, импортын": "кг", "Сонгино, кг, БНХАУ": "кг", "Сармис, 1 булцуу, БНХАУ": "1 булцуу",
    "Төмс, дотоод, кг": "кг", "Элсэн чихэр, задгай, кг, импортын": "кг", "Цагаан архи, 0.75л": "0.75 л",
    "Шар айраг, 0.5 л, шилтэй": "0.5 л", "Янжуур тамхи, импортын": "", "Янжуур тамхи, дотоод": "",
    "Цемент, 1уут, БНХАУ": "1 уут", "Түлшний мод, шуудайгаар": "шуудай", "Эдийн саван": "",
    "Угаалгын нунтаг, 800 гр": "800 гр", "Аяга, таваг угаагч шингэн, 500мл": "500 мл", "Шүдэнз, толгой, ОХУ": "",
    "Бензин, А-92, 1 литр": "1 л", "Дизелийн түлш, 1 литр": "1 л", "Гуанзны хоолны үнэ": "", "Гар нүүрийн саван": "",
    "Эрэгтэй үс засуулах хөлс": "", "Эмэгтэй үс засуулах хөлс, энгийн тайралт": "",
}
# Latin look-alikes found in this file: only "Y" (in "Yхрийн", "Yзэм"); Latin Y stands for Mongolian Ү.
LATIN_TO_CYR = {"Y": "Ү"}


def norm_label(s):
    s = re.sub(r"\s+", " ", s.strip())            # leading spaces, double spaces
    return "".join(LATIN_TO_CYR.get(ch, ch) for ch in s)


def find_panel():
    return next((RAW / "statics-center").glob("ГОЛ НЭРИЙН ЗАРИМ*"))


def parse_panel():
    p = find_panel()
    rows = xt.iter_rows(p, 0)
    _, hdr = next(rows)
    hdr = [hdr[i] for i in sorted(hdr)]
    assert hdr == ["Бүс", "Код", "Бараа, үйлчилгээ", "Сар", "Утга"], hdr
    recs = []
    for rn, c in rows:
        recs.append((rn, c.get(0), c.get(1), c.get(2), c.get(3), c.get(4)))
    df = pd.DataFrame(recs, columns=["source_row", "geo_raw", "geo_code", "good_raw", "month", "price_raw"])
    return p, df


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    p, df = parse_panel()
    log(f"panel file: {p.name} | sheets: {xt.sheet_names(p)} | rows read: {len(df)}")

    # ---- labels -------------------------------------------------------------------------------
    df["geo_name"] = df.geo_raw.map(lambda s: s.strip())
    df["indented"] = df.geo_raw.map(lambda s: s != s.lstrip())
    df["good"] = df.good_raw.map(norm_label)
    log("raw good labels:", df.good_raw.nunique(), "| after trimming spaces + Latin Y->Ү:", df.good.nunique())
    unit_missing = sorted(set(df.good) - set(UNIT))
    assert not unit_missing, unit_missing
    df["unit"] = df.good.map(UNIT)
    log("goods whose label states no unit (unit left blank):", sorted(g for g in df.good.unique() if UNIT[g] == ""))
    # one code per geography?
    gc = df.groupby(["geo_raw"]).geo_code.nunique()
    log("geography labels with more than one code:", gc[gc > 1].to_dict() or "none")

    # level / parent region. File order is region, its aimags, next region ...
    order = list(dict.fromkeys(df.geo_raw))
    level, parent = {}, {}
    cur = ""
    for g in order:
        n = g.strip()
        if n.endswith("бүс"):
            level[g], cur = "region", n
            parent[g] = n
        elif n == "Улаанбаатар" and not g.startswith(" "):
            level[g], cur = "capital_group", "Улаанбаатар"
            parent[g] = n
        elif n == "Улаанбаатар":
            level[g], parent[g] = "capital", "Улаанбаатар"
        else:
            level[g], parent[g] = "aimag", cur
    df["level"] = df.geo_raw.map(level)
    df["region"] = df.geo_raw.map(parent)
    log("geography levels:", df.drop_duplicates("geo_raw").level.value_counts().to_dict())
    zav = [g for g in order if g.strip() == "Завхан"]
    log("Завхан label has leading spaces:", zav[0] != zav[0].lstrip(),
        "(it is the only one of the 21 aimags without them; selecting aimags by indentation would drop it)")
    n_aimag = df[df.level == "aimag"].geo_name.nunique()
    log("aimags:", n_aimag, "| regions:", df[df.level == "region"].geo_name.nunique())

    # ---- values / months ----------------------------------------------------------------------
    num = pd.to_numeric(df.price_raw, errors="coerce")
    log("non-numeric price text:", int((num.isna() & df.price_raw.notna()).sum()), "| missing (no Утга cell):",
        int(df.price_raw.isna().sum()), f"({df.price_raw.isna().mean():.1%} of {len(df)})")
    df["price"] = num
    by_level = df.groupby("level").price.agg(cells="size", non_null="count")
    log("non-null cells by geography level (the empty cells are header rows, not missing data):")
    log(by_level.to_string())
    log("zero or negative prices:", int((df.price <= 0).sum()))
    months = sorted(df.month.unique())
    allm = pd.period_range(months[0], months[-1], freq="M").strftime("%Y-%m").tolist()
    log(f"months: {len(months)} from {months[0]} to {months[-1]}; contiguous calendar:", months == allm)
    key = ["geo_raw", "good", "month"]
    log("duplicate (geography, good, month):", int(df.duplicated(key).sum()))

    # ---- the duplicate Улаанбаатар ------------------------------------------------------------
    ub_g = df[df.level == "capital_group"].set_index(["good", "month"]).price
    ub_c = df[df.level == "capital"].set_index(["good", "month"]).price
    j = pd.concat([ub_g.rename("group"), ub_c.rename("unit")], axis=1)
    both = j.dropna()
    log("Улаанбаатар appears twice: once as a group header (no indent) and once as the unit under it (indented).")
    log(f"  cells: both present {len(both)}, only group row {int((j['group'].notna() & j['unit'].isna()).sum())}, "
        f"only unit row {int((j['group'].isna() & j['unit'].notna()).sum())}, both missing {int((j.isna().all(axis=1)).sum())}")
    log(f"  where both exist: identical in {(both['group'] == both['unit']).mean():.2%} of cells; "
        f"max abs difference {float((both['group'] - both['unit']).abs().max())}")
    log("  codes:", df[df.level == "capital_group"].geo_code.iloc[0], "(group) and", df[df.level == "capital"].geo_code.iloc[0], "(unit)")

    # ---- write long (non-missing only) --------------------------------------------------------
    keep = df[df.price.notna()][["geo_code", "geo_name", "level", "region", "good", "unit", "month", "price", "source_row"]]
    keep.to_csv(OUT / "nso_prices_long.csv", index=False, encoding="utf-8")
    log("wrote nso_prices_long.csv rows:", len(keep), "(missing cells are not written)")

    # ---- coverage -----------------------------------------------------------------------------
    A = df[df.level == "aimag"]
    mi = {m: i for i, m in enumerate(allm)}

    def gap_stats(sub):
        have = np.zeros(len(allm), bool)
        for m in sub.loc[sub.price.notna(), "month"]:
            have[mi[m]] = True
        n = int(have.sum())
        if n == 0:
            return dict(non_null=0, first="", last="", leading_missing=len(allm), trailing_missing=0, longest_internal_gap=0)
        idx = np.flatnonzero(have)
        first, last = idx[0], idx[-1]
        longest = cur = 0
        for h in have[first:last + 1]:
            cur = 0 if h else cur + 1
            longest = max(longest, cur)
        return dict(non_null=n, first=allm[first], last=allm[last], leading_missing=int(first),
                    trailing_missing=int(len(allm) - 1 - last), longest_internal_gap=int(longest))

    rows = []
    for (aim, good), sub in A.groupby(["geo_name", "good"]):
        r = gap_stats(sub)
        win = sub[(sub.month >= "2024-01") & (sub.month <= "2026-10")]
        r.update(aimag=aim, good=good, non_null_2024_2026=int(win.price.notna().sum()))
        ps = sub.set_index("month").price.reindex(allm)
        d = ps.diff()
        valid = d.notna()
        r["unchanged_share"] = float((d[valid] == 0).mean()) if valid.any() else np.nan
        run = best = 0
        prev = None
        for v in ps.values:
            if pd.isna(v):
                run, prev = 0, None
                continue
            run = run + 1 if (prev is not None and v == prev) else 1
            prev = v
            best = max(best, run)
        r["longest_flat_run_months"] = best
        rows.append(r)
    ser = pd.DataFrame(rows)[["aimag", "good", "non_null", "first", "last", "leading_missing", "trailing_missing",
                              "longest_internal_gap", "non_null_2024_2026", "unchanged_share", "longest_flat_run_months"]]
    ser.to_csv(OUT / "coverage_by_series.csv", index=False, encoding="utf-8")
    log(f"\n== coverage ({n_aimag} aimags x {A.good.nunique()} goods = {len(ser)} series, {len(allm)} months each)")
    log("series with zero observations:", int((ser.non_null == 0).sum()), "| series complete (191/191):", int((ser.non_null == len(allm)).sum()))
    log(f"overall non-null share, aimag rows only: {ser.non_null.sum() / (len(ser) * len(allm)):.1%}; "
        f"in 2024-01..2026-10 (34 months): {ser.non_null_2024_2026.sum() / (len(ser) * 34):.1%}")
    bg = ser.groupby("good").agg(series=("aimag", "size"), median_non_null=("non_null", "median"), min_non_null=("non_null", "min"),
                                  share_full=("non_null", lambda s: (s == len(allm)).mean()),
                                  median_longest_gap=("longest_internal_gap", "median"), max_longest_gap=("longest_internal_gap", "max"),
                                  median_leading_missing=("leading_missing", "median"),
                                  median_non_null_2024_2026=("non_null_2024_2026", "median"),
                                  median_unchanged_share=("unchanged_share", "median"),
                                  max_flat_run_months=("longest_flat_run_months", "max")).reset_index()
    ba = ser.groupby("aimag").agg(goods=("good", "size"), median_non_null=("non_null", "median"), min_non_null=("non_null", "min"),
                                   share_full=("non_null", lambda s: (s == len(allm)).mean()),
                                   median_longest_gap=("longest_internal_gap", "median"), max_longest_gap=("longest_internal_gap", "max"),
                                   median_non_null_2024_2026=("non_null_2024_2026", "median"),
                                   median_unchanged_share=("unchanged_share", "median"),
                                   max_flat_run_months=("longest_flat_run_months", "max")).reset_index()
    bg.to_csv(OUT / "coverage_by_good.csv", index=False, encoding="utf-8")
    ba.to_csv(OUT / "coverage_by_aimag.csv", index=False, encoding="utf-8")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 48)
    pd.set_option("display.max_rows", 100)
    log("\nper good (over the 21 aimags), sorted by median non-null months:")
    log(bg.sort_values("median_non_null").assign(good=lambda d: d.good.str[:44]).round(2).to_string(index=False))
    log("\nper aimag (over the 43 goods):")
    log(ba.sort_values("median_non_null").round(2).to_string(index=False))

    # ---- level shift around 2022-08 -----------------------------------------------------------
    # Many series are step-like (unchanged month to month), so a MAD-based z-score is often 0/0.
    # Distribution-free version: for each good take the cross-aimag MEDIAN month-on-month log change, and ask how
    # unusual month t is among all ~190 months of the same good (empirical two-sided exceedance p).
    log("\n== level shift test around 2022-08")
    piv = {g: A[A.good == g].pivot_table(index="geo_name", columns="month", values="price", aggfunc="first").reindex(columns=allm)
           for g in A.good.unique()}
    target = ["2022-05", "2022-06", "2022-07", "2022-08", "2022-09", "2022-10", "2022-11"]
    med_d = {}
    for g, P in piv.items():
        D = np.log(P.where(P > 0)).diff(axis=1)
        med_d[g] = D.median(axis=0).where(D.notna().sum() >= 10)     # cross-aimag median change, needs 10+ aimags
    Md = pd.DataFrame(med_d)                                          # months x goods

    def seasonal_adjust(M):
        """subtract, from each month's change, the median change of the same calendar month in OTHER years"""
        out = M.copy()
        for m in M.index:
            same = [x for x in M.index if x[5:] == m[5:] and x[:4] != m[:4]]
            out.loc[m] = M.loc[same].median(axis=0, skipna=True).rsub(M.loc[m]) if len(same) >= 5 else np.nan
        return out

    def rank_test(M, label):
        pm = {}
        for g in M.columns:
            dev = (M[g] - M[g].median()).abs()
            arr = dev.dropna().values
            pm[g] = dev.map(lambda x: float((arr >= x).mean()) if pd.notna(x) else np.nan)
        Pm = pd.DataFrame(pm)
        elig = Pm.notna().sum(axis=1)
        cnt = (Pm <= 0.02).sum(axis=1)      # goods whose change is in that good's own top 2 % of months
        others = [m for m in Pm.index if m not in target and elig[m] >= 30]
        log(f"\n-- {label}: number of goods (of {int(elig['2022-08'])}) whose change is in that good's own top 2% of months. "
            "With no event a month flags about 2% x 43 = 0.9 goods.")
        for m in target:
            pct = float((cnt[others] < cnt[m]).mean()) * 100
            log(f"   {m}: {int(cnt[m]):>2} flagged | other months: median {cnt[others].median():.0f}, 95th pct "
                f"{cnt[others].quantile(.95):.0f}, max {int(cnt[others].max())} | above {pct:.0f}% of {len(others)} other months")
        C = M.mean(axis=1)
        dv = (C - C.median()).abs()
        rk = dv.rank(ascending=False)
        log(f"   average over goods of the change (rank of |deviation| among {int(dv.notna().sum())} months): " +
            "; ".join(f"{m} {C[m]:+.4f} (rank {int(rk[m])})" for m in target))
        return Pm

    Pm_raw = rank_test(Md, "raw monthly changes")
    Mad = seasonal_adjust(Md)
    Pm_adj = rank_test(Mad, "seasonally adjusted (minus same-calendar-month median of other years)")
    lv = pd.DataFrame({"good": list(piv)})
    for m in target:
        lv[f"dlog_{m}"] = [round(float(Md.at[m, g]), 4) for g in piv]
        lv[f"p_raw_{m}"] = [round(float(Pm_raw.at[m, g]), 3) for g in piv]
        lv[f"dlog_seasadj_{m}"] = [round(float(Mad.at[m, g]), 4) for g in piv]
        lv[f"p_seasadj_{m}"] = [round(float(Pm_adj.at[m, g]), 3) for g in piv]
    lv.to_csv(OUT / "level_shift_2022_08.csv", index=False, encoding="utf-8")
    log("goods with the most unusual seasonally adjusted 2022-08 change:")
    for _, r in lv.sort_values("p_seasadj_2022-08").head(8).iterrows():
        log(f"   {r.good[:46]:<46} p={r['p_seasadj_2022-08']:<6} seas-adj dlog={r['dlog_seasadj_2022-08']:>8}")
    log(f"goods whose raw 2022-08 median change is positive: {int((Md.loc['2022-08'] > 0).sum())} of "
        f"{int(Md.loc['2022-08'].notna().sum())}; exactly zero: {int((Md.loc['2022-08'] == 0).sum())}")
    # spike or step? national median price level, Mar-Nov, 2021..2024, for the produce that moved plus two stable goods
    paths = []
    for g in ["Байцаа, кг, импортын", "Төмс, дотоод, кг", "Улаан лооль, бөөрөнхий, кг, импортын", "Хонины мах, ястай, кг",
              "Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн"]:
        s = piv[g].median(axis=0)
        for y in (2021, 2022, 2023, 2024):
            paths.append({"good": g, "year": y, **{f"{m:02d}": round(float(s.get(f"{y}-{m:02d}", np.nan))) for m in range(3, 12)}})
    pd.DataFrame(paths).to_csv(OUT / "price_paths_2021_2024.csv", index=False, encoding="utf-8")
    log("national median price paths (Mar-Nov) saved to price_paths_2021_2024.csv")

    # ---- reconcile with weekly -----------------------------------------------------------------
    log("\n== reconcile 2024-01..2026-10: NSO monthly vs mean of data.mn weekly")
    pairs = [("mutton", "Хонины мах, ястай, кг"), ("beef", "Үхрийн мах, ястай, кг"), ("beef", "Үхрийн мах, гуяны цул, кг"),
             ("flour", "Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн"),
             ("flour", "Гурил, 2-р зэрэг, савласан, кг, дотоодын үйлдвэрийн")]
    nso_names = set(A.geo_name)
    out_rows, summary = [], []
    for wk, good in pairs:
        w = pd.read_csv(RAW / "data-mn" / f"weekly-{wk}-prices-aimags-all-mn.csv", encoding="utf-8")
        w.columns = ["aimag", "date", "price"]
        w["aimag"] = w.aimag.str.strip()
        w["month"] = w.date.str[:7]
        wm = w.groupby(["aimag", "month"]).agg(weekly_mean=("price", "mean"), n_weeks=("price", "size")).reset_index()
        unmatched_w = sorted(set(w.aimag) - nso_names)
        unmatched_n = sorted(nso_names - set(w.aimag))
        nm = A[(A.good == good) & A.price.notna()][["geo_name", "month", "price"]].rename(columns={"geo_name": "aimag", "price": "nso"})
        j = wm.merge(nm, on=["aimag", "month"], how="inner")
        j = j[(j.month >= "2024-01") & (j.month <= "2026-10")]
        # weekly months beyond NSO end (2026-11) are simply absent from the inner join
        j["diff"] = j.weekly_mean - j.nso
        j = j.sort_values(["aimag", "month"])
        j["dl_w"] = j.groupby("aimag").weekly_mean.transform(lambda s: np.log(s).diff())
        j["dl_n"] = j.groupby("aimag").nso.transform(lambda s: np.log(s).diff())
        # consecutive-month differences only (a missing month would make diff() span two months)
        mo = pd.PeriodIndex(j.month, freq="M")
        consec = pd.Series(mo.astype("int64")).diff().values == 1
        same_a = (j.aimag.values[1:] == j.aimag.values[:-1])
        ok = np.concatenate([[False], same_a]) & consec
        j.loc[~ok, ["dl_w", "dl_n"]] = np.nan
        for a, s in j.groupby("aimag"):
            r_lev = s.weekly_mean.corr(s.nso) if len(s) >= 6 else np.nan
            d = s.dropna(subset=["dl_w", "dl_n"])
            r_d = d.dl_w.corr(d.dl_n) if len(d) >= 6 else np.nan
            out_rows.append({"weekly_series": wk, "nso_good": good, "aimag": a, "months_compared": len(s),
                             "r_levels": r_lev, "r_monthly_change": r_d, "mean_abs_diff_tugrik": s["diff"].abs().mean(),
                             "mean_abs_diff_pct_of_nso": (s["diff"].abs() / s.nso).mean() * 100,
                             "mean_signed_diff_pct": (s["diff"] / s.nso).mean() * 100})
        d_all = j.dropna(subset=["dl_w", "dl_n"])
        summary.append({"weekly": wk, "nso_good": good[:34], "aimags": j.aimag.nunique(), "pairs": len(j),
                        "pooled_r_levels": j.weekly_mean.corr(j.nso), "pooled_r_monthly_change": d_all.dl_w.corr(d_all.dl_n),
                        "mean_abs_diff_tugrik": j["diff"].abs().mean(),
                        "mean_abs_diff_pct_of_nso": (j["diff"].abs() / j.nso).mean() * 100,
                        "mean_signed_diff_pct": (j["diff"] / j.nso).mean() * 100,
                        "weeks_per_month_median": float(wm[(wm.month >= '2024-01') & (wm.month <= '2026-10')].n_weeks.median())})
        log(f"[{wk} vs {good[:40]}] aimag names only in weekly: {unmatched_w or 'none'}; only in NSO aimag list: {unmatched_n or 'none'}")
    pd.DataFrame(out_rows).to_csv(OUT / "weekly_vs_nso.csv", index=False, encoding="utf-8")
    S = pd.DataFrame(summary)
    log(S.round(3).to_string(index=False))
    O = pd.DataFrame(out_rows)
    log("\nper-aimag medians (over aimags):")
    log(O.groupby(["weekly_series", "nso_good"]).agg(median_r_levels=("r_levels", "median"), min_r_levels=("r_levels", "min"),
                                                      median_r_change=("r_monthly_change", "median"),
                                                      min_r_change=("r_monthly_change", "min"),
                                                      median_abs_diff_pct=("mean_abs_diff_pct_of_nso", "median"),
                                                      max_abs_diff_pct=("mean_abs_diff_pct_of_nso", "max")).round(3).to_string())
    (OUT / "panel_log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
