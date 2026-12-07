"""Session 2, task B (part 2): cross-checks on the combined gaali annual tables.

Run after s2_gaali_annual_combine.py:   py -B -I scripts/s2_gaali_annual_checks.py
Reads  data/interim/gaali_annual/{01,02,03,04,05,07}.csv   (all text; numbers parsed here)
Writes data/interim/gaali_annual/
    checks_log.txt                      everything printed below
    recon_year.csv                      per year, exports and imports: 01 vs 02 vs 03 vs 04 vs 05 vs 07 sums
    recon_partner.csv                   per (year, country): 03 vs 05 value totals, flagged rows only
    recon_goods.csv                     per (year, HS code): 02 vs 05 value totals, flagged rows only
    diff_07_vs_05_only07.csv / only05   rows present in one of 07 / 05 but not the other
    country_lookup_proposed.csv         PROPOSED spelling lookup. NOT applied to any table.
    country_lookup_ambiguous.csv        the entries that need a human decision

Units: trade values are thousand USD. Quantities are compared only inside one HS code + unit
(they are never summed across HS codes). 2026 is year-to-date and is never compared to a full year.
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "interim" / "gaali_annual"
NUM = ["export_qty", "export_value", "import_qty", "import_value"]
TOL = 0.005  # 0.5 %

LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s)


def rd(t):
    df = pd.read_csv(D / f"{t}.csv", dtype=str, keep_default_na=False)
    for c in NUM + ["export_value", "import_value"]:
        if c in df:
            df[c] = df[c].astype(float)
    df["year"] = df["year"].astype(int)
    return df


# Latin look-alikes that appear inside Cyrillic country names (only H and K occur; checked below).
HOMOGLYPH = {"H": "Н", "K": "К"}


def fix_glyphs(s):
    return "".join(HOMOGLYPH.get(ch, ch) for ch in s)


def rel(a, b):
    """relative difference of a to reference b"""
    return (a - b) / b if b else float("nan")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    t01, t02, t03, t04, t05, t07 = (rd(t) for t in ("01", "02", "03", "04", "05", "07"))

    # ------------------------------------------------------------------ 04 vs 05
    log("== 04 vs 05: same rows, different column order?")
    k = ["year", "country", "hs_code"] + NUM
    a = t04[k + ["hs_name"]].copy()
    b = t05[k + ["hs_name"]].copy()
    for df in (a, b):
        for c in NUM:
            df[c] = df[c].round(2)
    a["n"] = a.groupby(k).cumcount()
    b["n"] = b.groupby(k).cumcount()
    m = a.merge(b, on=k + ["n"], how="outer", suffixes=("_04", "_05"), indicator=True)
    log("rows only in 04:", int((m["_merge"] == "left_only").sum()), "| rows only in 05:",
        int((m["_merge"] == "right_only").sum()), "| rows in both:", int((m["_merge"] == "both").sum()))
    both = m[m["_merge"] == "both"]
    log("hs_name differs among matched rows:", int((both.hs_name_04 != both.hs_name_05).sum()))
    log("=> under the reading 4=ExpQty 5=ExpValue 7=ImpQty 8=ImpValue, 04 and 05 hold the SAME rows."
        if (m["_merge"] != "both").sum() == 0 else "=> 04 and 05 DIFFER; see counts above")
    log("   (matched on year, country, HS code and all four numbers; 04 has no unit, so unit comes from 05)")

    # ------------------------------------------------------------------ 07 vs 05
    log("\n== 07 vs 05")
    units = pd.read_csv  # placeholder to keep linters quiet
    # 07 -> 05 unit aliases, learned from rows whose numbers are identical (see report); L/LTR and M/MTR both occur
    ualias = {"TUN": "Тун", "BL": "Хавтас", "2U": "Хос", "BLL": "баррель", "DTM": "дм.кв", "SET": "иж бүрдэл",
              "KG": "кг", "L": "л", "LTR": "л", "M": "м", "MTR": "м", "M2": "м2", "M3": "м3", "MGM": "мг",
              "MW": "мегаватт", "mL": "мл", "NX": "мян.ш", "4B": "толг", "PR": "хос", "U": "ш"}
    t07 = t07.copy()
    t07["unit05"] = t07["unit"].map(ualias)
    log("07 rows whose unit has no alias:", int(t07["unit05"].isna().sum()),
        sorted(set(t07.loc[t07["unit05"].isna(), "unit"])))
    cat_ok = (t07["category"].str.zfill(2) == t07["hs_code"].str[:2]).mean()
    log(f"07 'Ангилал' equals the first 2 digits of the HS code in {cat_ok:.4%} of rows "
        "(i.e. it is the HS chapter and adds no information beyond the code)")
    k2 = ["year", "hs_code", "unit"] + NUM
    x05 = t05.assign(unit=t05["unit"]).copy()
    x07 = t07.assign(unit=t07["unit05"].fillna("")).copy()
    for df in (x05, x07):
        for c in NUM:
            df[c] = df[c].round(2)
    x05["n"] = x05.groupby(k2).cumcount()
    x07["n"] = x07.groupby(k2).cumcount()
    cols05 = k2 + ["n", "country", "hs_name", "source_file", "source_row"]
    mm = x05[cols05].merge(x07[cols05], on=k2 + ["n"], how="outer", suffixes=("_05", "_07"), indicator=True)
    only05 = mm[mm["_merge"] == "left_only"]
    only07 = mm[mm["_merge"] == "right_only"]
    log("matching key: year, HS code, unit (07 unit mapped to 05 spelling), and all four numbers; country ignored")
    log("rows in both:", int((mm["_merge"] == "both").sum()), "| only in 05:", len(only05), "| only in 07:", len(only07))
    o07 = x07.merge(only07[k2 + ["n"]], on=k2 + ["n"])
    o05 = x05.merge(only05[k2 + ["n"]], on=k2 + ["n"])
    o07[["year", "hs_code", "unit", "country", "hs_name", "category"] + NUM + ["source_file", "source_row"]].to_csv(
        D / "diff_07_vs_05_only07.csv", index=False, encoding="utf-8")
    o05[["year", "hs_code", "unit", "country", "hs_name"] + NUM + ["source_file", "source_row"]].to_csv(
        D / "diff_07_vs_05_only05.csv", index=False, encoding="utf-8")
    log("only-in-07 rows per year:", o07.groupby("year").size().to_dict())
    log("only-in-05 rows per year:", o05.groupby("year").size().to_dict() or "none")
    if len(o07):
        log("only-in-07: export_value total", round(o07.export_value.sum(), 2), "| import_value total",
            round(o07.import_value.sum(), 2), "(thousand USD)")
        log("only-in-07: rows with all four numbers = 0:", int((o07[NUM].sum(axis=1) == 0).sum()))
        log("only-in-07: largest by import value + export value:")
        top = o07.assign(tot=o07.export_value + o07.import_value).sort_values("tot", ascending=False).head(8)
        for _, r in top.iterrows():
            log(f"    {r.year} {r.hs_code} {r.unit:<6} {r.country[:26]:<26} exp {r.export_value:>10.2f} imp {r.import_value:>10.2f}")
    # for the only-in-07 rows: is the same (year, code, country-spelling-aside) present in 05 under a different number?
    # i.e. numeric disagreement rather than a genuinely extra row
    if len(o07) and len(o05):
        j = o07.merge(o05, on=["year", "hs_code", "unit"], suffixes=("_07", "_05"))
        log("only-in-07 rows that share (year, HS code, unit) with an only-in-05 row (possible value disagreement):", len(j))

    # ------------------------------------------------------------------ reconciliation by year
    log("\n== reconciliation by year (thousand USD; exports and imports separately)")
    ys = sorted(t01.year)
    rows = []
    for flow in ("export", "import"):
        col = f"{flow}_value"
        ref = t01.set_index("year")[col]
        for name, df in (("02", t02), ("03", t03), ("04", t04), ("05", t05), ("07", t07)):
            s = df.groupby("year")[col].sum()
            for y in ys:
                rows.append({"flow": flow, "year": y, "table": name, "sum": round(s.get(y, float("nan")), 2),
                             "total_01": ref[y], "diff_vs_01": round(s.get(y, float("nan")) - ref[y], 2),
                             "pct_vs_01": rel(s.get(y, float("nan")), ref[y]) * 100})
    rc = pd.DataFrame(rows)
    rc["flag_over_0.5pct"] = rc["pct_vs_01"].abs() > TOL * 100
    rc["period"] = rc["year"].map(lambda y: "YTD (partial year)" if y == 2026 else "full year")
    rc.to_csv(D / "recon_year.csv", index=False, encoding="utf-8")
    log("reference = file 01 (total trade). Cells where |diff| > 0.5 %:",
        int(rc["flag_over_0.5pct"].sum()), "of", len(rc))
    log("max |diff| per table (%):", rc.groupby("table")["pct_vs_01"].apply(lambda s: round(s.abs().max(), 4)).to_dict())
    log("max |diff| per table (thousand USD):", rc.groupby("table")["diff_vs_01"].apply(lambda s: round(s.abs().max(), 2)).to_dict())
    bad = rc[rc["flag_over_0.5pct"]]
    if len(bad):
        log(bad[["flow", "year", "table", "sum", "total_01", "diff_vs_01", "pct_vs_01"]].to_string(index=False))
    # 05 vs 02 directly (goods totals, partners summed out)
    for flow in ("export", "import"):
        col = f"{flow}_value"
        s5, s2 = t05.groupby("year")[col].sum(), t02.groupby("year")[col].sum()
        d = ((s5 - s2) / s2 * 100).round(4)
        log(f"05 vs 02, {flow}, % diff by year:", d.to_dict())

    # ------------------------------------------------------------------ 03 vs 05 partner totals (exact names)
    log("\n== partner totals: 03 vs 05, exact name match (03, 04, 05 use one identical spelling set)")
    pr = []
    for flow in ("export", "import"):
        col = f"{flow}_value"
        g3 = t03.groupby(["year", "country"])[col].sum().rename("v03")
        g5 = t05.groupby(["year", "country"])[col].sum().rename("v05")
        j = pd.concat([g3, g5], axis=1).fillna(0.0).reset_index()
        j["flow"] = flow
        j["diff"] = (j.v05 - j.v03).round(2)
        j["pct"] = j.apply(lambda r: rel(r.v05, r.v03) * 100 if r.v03 else (0.0 if r.v05 == 0 else float("inf")), axis=1)
        pr.append(j)
    pr = pd.concat(pr)
    onlyone = pr[(pr.v03 == 0) ^ (pr.v05 == 0)]
    flagged = pr[(pr.pct.abs() > TOL * 100)]
    log("(year, country, flow) cells compared:", len(pr), "| present in only one of 03/05 (non-zero vs zero):", len(onlyone),
        "| |diff| > 0.5 %:", len(flagged), "| of those with |diff| >= 1 thousand USD:", int((flagged["diff"].abs() >= 1).sum()))
    flagged.sort_values("diff", key=lambda s: -s.abs()).to_csv(D / "recon_partner.csv", index=False, encoding="utf-8")
    log("largest 6 partner disagreements:")
    for _, r in flagged.sort_values("diff", key=lambda s: -s.abs()).head(6).iterrows():
        log(f"    {r.year} {r.flow:<6} {r.country[:30]:<30} 03={r.v03:>12.2f}  05={r.v05:>12.2f}  diff={r['diff']:>10.2f}  ({r.pct:.2f}%)")

    # ------------------------------------------------------------------ 02 vs 05 per HS code
    log("\n== goods totals: 02 vs 05 per (year, HS code)")
    gr = []
    for flow in ("export", "import"):
        col = f"{flow}_value"
        g2 = t02.groupby(["year", "hs_code"])[col].sum().rename("v02")
        g5 = t05.groupby(["year", "hs_code"])[col].sum().rename("v05")
        j = pd.concat([g2, g5], axis=1).fillna(0.0).reset_index()
        j["flow"] = flow
        j["diff"] = (j.v05 - j.v02).round(2)
        j["pct"] = j.apply(lambda r: rel(r.v05, r.v02) * 100 if r.v02 else (0.0 if r.v05 == 0 else float("inf")), axis=1)
        gr.append(j)
    gr = pd.concat(gr)
    gflag = gr[gr.pct.abs() > TOL * 100]
    log("(year, HS code, flow) cells:", len(gr), "| |diff| > 0.5 %:", len(gflag), "| of those |diff| >= 1 thousand USD:",
        int((gflag["diff"].abs() >= 1).sum()))
    gflag.sort_values("diff", key=lambda s: -s.abs()).to_csv(D / "recon_goods.csv", index=False, encoding="utf-8")
    if len(gflag):
        for _, r in gflag.sort_values("diff", key=lambda s: -s.abs()).head(5).iterrows():
            log(f"    {r.year} {r.flow:<6} {r.hs_code}  02={r.v02:>12.2f} 05={r.v05:>12.2f} diff={r['diff']:>10.2f}")

    # ------------------------------------------------------------------ country lookup (PROPOSED)
    log("\n== country-name lookup (proposal only; not applied to any table)")
    allnames = {}
    for tp, df in (("03", t03), ("04", t04), ("05", t05), ("07", t07)):
        for n, g in df.groupby("country"):
            e = allnames.setdefault(n, {"files": set(), "years": set(), "rows": 0})
            e["files"].add(tp)
            e["years"].update(g.year.unique())
            e["rows"] += len(g)
    latin_left = sorted(n for n in allnames if re.search(r"[A-Za-z]", fix_glyphs(n)))
    log("names that still contain Latin letters after mapping H->Н, K->К:", latin_left or "none")
    # evidence: rows whose numbers are identical in 05 and 07
    kk = ["year", "hs_code", "unit"] + NUM
    y5 = x05.groupby(kk).size().rename("n5").reset_index()
    y7 = x07.groupby(kk).size().rename("n7").reset_index()
    u5 = x05.merge(y5, on=kk)
    u5 = u5[u5.n5 == 1]
    u7 = x07.merge(y7, on=kk)
    u7 = u7[u7.n7 == 1]
    pairs = u5.merge(u7, on=kk, suffixes=("_05", "_07")).groupby(["country_05", "country_07"]).size().rename("n").reset_index()
    log("rows paired by identical numbers (unique on both sides):", int(pairs.n.sum()))
    # 03/04/05 spelling is the base; 07 spelling is mapped to it through the evidence
    best = pairs.sort_values("n", ascending=False)
    out = []
    base = {n for n, e in allnames.items() if e["files"] & {"03", "04", "05"}}
    for n, e in sorted(allnames.items()):
        canon_glyph = fix_glyphs(n)
        rec = {"variant": n, "files": "+".join(sorted(e["files"])), "years": f"{min(e['years'])}-{max(e['years'])}",
               "rows": e["rows"], "latin_letters_in_variant": n != canon_glyph}
        if n in base and "07" in e["files"]:
            rec.update(canonical=canon_glyph, rule="same spelling in 03/04/05 and 07; only Latin H/K fixed", evidence_rows="",
                       decision_needed="no")
        elif n in base:
            # 05 spelling that 07 spells differently
            cand = best[best.country_05 == n]
            rec.update(canonical=canon_glyph, rule="03/04/05 spelling = base" + ("; Latin H/K fixed" if n != canon_glyph else ""),
                       evidence_rows="", decision_needed="no")
        else:
            cand = best[best.country_07 == n]
            if len(cand) == 0:
                rec.update(canonical="", rule="NO EVIDENCE: no row of this 07 spelling has an identical-number row in 05",
                           evidence_rows=0, decision_needed="YES")
            else:
                top = cand.iloc[0]
                others = cand.iloc[1:]
                need = "no"
                why = "numbers pair this 07 spelling with one 05 spelling"
                if top.n <= 5 or len(others):
                    need = "YES"
                    why = f"weak or split evidence ({int(top.n)} paired rows" + (f", {len(others)} other candidates" if len(others) else "") + ")"
                rec.update(canonical=fix_glyphs(top.country_05), rule=why, evidence_rows=int(top.n), decision_needed=need)
        out.append(rec)
    lk = pd.DataFrame(out)
    # a 05 spelling that has no 07 counterpart but also 07 spellings that point to it: show the reverse count
    rev = pairs[pairs.country_05 != pairs.country_07].groupby("country_05").country_07.nunique()
    multi = rev[rev > 1]
    log("05 spellings paired with more than one different 07 spelling:", multi.to_dict() or "none")
    # semantic traps: 07 spelling that equals an existing 05 spelling of a DIFFERENT country
    trap = []
    for _, r in pairs[pairs.country_05 != pairs.country_07].iterrows():
        if r.country_07 in base:
            trap.append((r.country_05, r.country_07))
    log("07 spellings that are ALSO a 03/04/05 spelling of another country (name collision):", trap or "none")
    for v, c in trap:
        lk.loc[lk.variant == v, "decision_needed"] = "YES"
    # 05-only spellings must map exactly one way; flag 07 canonical collisions
    colli = lk[lk.canonical != ""].groupby("canonical").variant.nunique()
    log("canonical names reached by 3+ variants:", colli[colli > 2].to_dict() or "none")
    lk["ambiguity_note"] = ""
    # hand-written, evidence-based notes for the ones a reader should look at
    notes = {
        "Доминикан": "07 spelling reads like the Dominican Republic, but its numbers equal those of 05 'Доминик' (Dominica); "
                     "the Dominican Republic is spelled 'Бүгд Hайрамдах Доминикан Улс' in both files",
        "Францын чөлөөт бүс": "pairs with 05 'Францын өмнөд ба Антарктидын газар нутаг' on only a couple of rows; the meaning of 'free zone' is unclear",
        "Францын Гвиана": "pairs with 05 'Гвиана' on one row; Guyana vs French Guiana cannot be told from one row",
        "Свазиленд": "same country as 05 'Эсватини' (renamed 2018); spelling choice is a policy decision, not a data fact",
        "Гренада": "LOW RISK: same name, 05 adds the word 'Улс'; flagged only because 4 rows pair",
        "Реюньон": "LOW RISK: same name, 05 adds the word 'арал'; flagged only because 5 rows pair",
        "Соломоны арлууд": "LOW RISK: same name, different grammatical form of 'islands'; 3 rows pair",
        "Ногоон Хушууны Арал": "one row of evidence (Cabo Verde); the Mongolian name is a literal translation, so plausible",
        "Рождествийн арал": "one row of evidence (Christmas Island)",
        "Сент-Лүси": "one row of evidence (Saint Lucia)",
        "Фолкландын арлууд": "one row of evidence (Falkland Islands)",
    }
    for v, t in notes.items():
        lk.loc[lk.variant == v, "ambiguity_note"] = t
        if v in set(lk.variant):
            lk.loc[lk.variant == v, "decision_needed"] = "YES"
    lk["status"] = "PROPOSED - not applied"
    lk.to_csv(D / "country_lookup_proposed.csv", index=False, encoding="utf-8")
    amb = lk[lk.decision_needed == "YES"]
    amb.to_csv(D / "country_lookup_ambiguous.csv", index=False, encoding="utf-8")
    log(f"variants: {len(lk)} | distinct canonical names: {lk.canonical.nunique()} | need a human decision: {len(amb)}")
    for _, r in amb.iterrows():
        log(f"    [{r.files}] {r.variant}  ->  {r.canonical or '?'}   ({r.evidence_rows} rows) {r.ambiguity_note or r.rule}")

    # ------------------------------------------------------------------ 2026 label
    log("\n== 2026")
    log("2026 rows are year-to-date. Every table carries year=2026 for a partial year; never compare it to a full year.")
    (D / "checks_log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
