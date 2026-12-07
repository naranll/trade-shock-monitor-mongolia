"""Session 2, task D: profile the NSO files saved as .csv that are really .xlsx workbooks.

Run from repo root:   py -B -I scripts/s2_nso_tables_profile.py
Reads data/raw/statics-center/*  (read-only). Writes data/interim/nso_tables/
    profile.csv       one row per file: title, kind, rows, columns, start, end, frequency, unit, cumulative?
    disasters.csv     the disasters table, long, non-missing rows only
    stations.csv      weather-table geography labels with row counts and non-null counts
    nso_tables_log.txt
"""
import collections
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lite_excel as lx  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import xlsx_io as xt  # noqa: E402  (pandas.read_excel reader; replaced scripts/xlsx_text.py)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "statics-center"
OUT = ROOT / "data" / "interim" / "nso_tables"
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s)


def meta_of(p):
    m = {}
    for rn, c in xt.iter_rows(p, 1):
        if 0 in c and 1 in c:
            m[c[0]] = c[1]
    return m


def table(p):
    rows = list(xt.iter_rows(p, 0))
    hdr = [rows[0][1].get(i, "") for i in range(max(rows[0][1]) + 1)]
    data = [[c.get(i) for i in range(len(hdr))] for _, c in rows[1:]]
    return hdr, data


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    prof = []
    stations = []
    for p in sorted(SRC.iterdir()):
        kind = lx.sniff(p)
        title = re.sub(r"_\d{4}-\d{2}-\d{2}_\d{4}\.csv$", "", p.name)
        if kind != "xlsx":
            prof.append({"file": p.name[:60], "title": title, "real_format": kind, "rows": "", "columns": "", "start": "",
                         "end": "", "frequency": "", "unit": "", "cumulative_in_title": "", "non_null_share": "", "note": "real text file"})
            continue
        hdr, data = table(p)
        meta = meta_of(p)
        pcol = next(i for i, h in enumerate(hdr) if h in ("Сар", "Хугацаа"))
        vcol = hdr.index("Утга")
        have = [r for r in data if r[vcol] not in (None, "")]
        per_all = sorted({r[pcol] for r in data if r[pcol]})
        per_val = sorted({r[pcol] for r in have if r[pcol]})
        prof.append({"file": p.name[:60], "title": title, "real_format": kind, "rows": len(data), "columns": " | ".join(hdr),
                     "start": per_val[0] if per_val else "", "end": per_val[-1] if per_val else "",
                     "frequency": meta.get("Үзүүлэлтийг тооцох давтамж", ""), "unit": meta.get("Хэмжих нэгж", ""),
                     "cumulative_in_title": "өссөн дүн" in p.name,
                     "non_null_share": round(len(have) / len(data), 3) if data else "",
                     "note": f"metadata says series starts {meta.get('Тооцож эхэлсэн хугацаа', '?')}; "
                             f"periods in file {per_all[0]}..{per_all[-1]}; source: {meta.get('Эх сурвалж', '?')}; "
                             f"metadata updated {meta.get('Мэдээлэл шинэчилсэн хугацаа', '?')}"})
        # geography tables (weather)
        if "Станцын байршил" in hdr:
            gi = hdr.index("Станцын байршил")
            cnt = collections.OrderedDict()
            for r in data:
                g = r[gi]
                e = cnt.setdefault(g, [0, 0])
                e[0] += 1
                e[1] += r[vcol] not in (None, "")
            for g, (n, nn) in cnt.items():
                stations.append({"file": title[:40], "label_raw": g, "label": g.strip(), "rows": n, "non_null": nn,
                                 "kind": "region" if g.strip().endswith("бүс") else ("national" if g.strip() == "Улсын дүн" else "station")})
    with open(OUT / "profile.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(prof[0]))
        w.writeheader()
        w.writerows(prof)
    with open(OUT / "stations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stations[0]))
        w.writeheader()
        w.writerows(stations)

    log("== one line per file")
    for r in prof:
        log(f"- {r['title'][:95]}\n    format={r['real_format']} rows={r['rows']} period={r['start']}..{r['end']} "
            f"frequency={r['frequency']!r} unit={r['unit']!r} cumulative={r['cumulative_in_title']} non-null={r['non_null_share']}")

    # ---- weather stations
    log("\n== weather tables: geography labels")
    for tname in sorted({s["file"] for s in stations}):
        rows = [s for s in stations if s["file"] == tname]
        st = {s["label"] for s in rows if s["kind"] == "station"}
        reg = {s["label"] for s in rows if s["kind"] == "region"}
        nat = [s for s in rows if s["kind"] == "national"]
        dup = [s["label_raw"] for s in rows if s["kind"] == "station" and s["label_raw"] != s["label"]]
        empty_st = sorted(s["label"] for s in rows if s["kind"] == "station" and s["non_null"] == 0)
        empty_reg = sorted(s["label"] for s in rows if s["kind"] == "region" and s["non_null"] == 0)
        log(f"- {tname}: {len(rows)} labels = {len(st)} distinct station names + {len(reg)} region rows + {len(nat)} national row(s); "
            f"labels with leading spaces: {dup}; stations with no values at all: {empty_st or 'none'}; "
            f"region rows with no values: {len(empty_reg)} of {len(reg)}")
    names = sorted({s["label"] for s in stations if s["kind"] == "station"})
    log(f"distinct station names across the three weather tables: {len(names)}: {names}")
    log("no latitude/longitude, elevation or station id column exists in any of these tables: only a name.")

    # ---- disasters table
    log("\n== disasters table")
    p = next(SRC.glob("ТОХИОЛДСОН ГАМШИГТ*"))
    hdr, data = table(p)
    ind = [r for r in data]
    with open(OUT / "disasters.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["indicator", "period", "value"])
        for r in data:
            if r[2] not in (None, ""):
                w.writerow(r)
    log("indicators:", sorted({r[0] for r in data}))
    live = [r for r in data if r[0].startswith("Хорогдсон")]
    vals = {r[1]: r[2] for r in live if r[2] not in (None, "")}
    log("livestock indicator label:", live[0][0], "| periods:", len(live), "| with a value:", len(vals))
    yearly = {k: v for k, v in vals.items() if re.fullmatch(r"\d{4}", k)}
    monthly = {k: v for k, v in vals.items() if re.fullmatch(r"\d{4}-\d{2}", k)}
    log("  annual-labelled periods with value:", sorted(yearly)[0] if yearly else None, "..", sorted(yearly)[-1] if yearly else None, f"({len(yearly)})")
    log("  monthly-labelled periods with value:", sorted(monthly)[0] if monthly else None, "..", sorted(monthly)[-1] if monthly else None, f"({len(monthly)})")
    mp = collections.defaultdict(list)
    for k in monthly:
        mp[k[:4]].append(k[5:])
    log("  months with a value per year:", {y: len(m) for y, m in sorted(mp.items())})
    log("  annual values (thousand head):", {k: yearly[k] for k in sorted(yearly)})
    last_by_year = {y: (sorted(m)[-1], monthly[f"{y}-{sorted(m)[-1]}"]) for y, m in mp.items()}
    log("  last monthly cumulative value in each year (month, thousand head):", dict(sorted(last_by_year.items())))
    log("  all periods for the indicator, empty ones:", sorted(r[1] for r in live if r[2] in (None, ""))[:60])
    # other indicators coverage
    for name in sorted({r[0] for r in data}):
        v = [r for r in data if r[0] == name and r[2] not in (None, "")]
        ps = sorted(r[1] for r in v)
        log(f"  {name[:60]:<60} values: {len(v):>3} periods {ps[0] if ps else ''}..{ps[-1] if ps else ''}")

    # ---- exports table: meat?
    log("\n== exports table: goods listed")
    p = next(SRC.glob("ЭКСПОРТЫН ЗАРИМ*"))
    hdr, data = table(p)
    goods = sorted({r[1] for r in data})
    log(len(goods), "goods:", goods)
    meat = [g for g in goods if re.search(r"мах|дайвар|гэдэс", g)]
    log("lines that are meat or meat by-products:", meat)
    have = [r for r in data if r[3] not in (None, "")]
    for g in meat:
        pr = sorted(r[2] for r in have if r[1] == g and r[0] == "Тоо хэмжээ")
        log(f"   {g}: quantity values for {len(pr)} months, {pr[0] if pr else ''}..{pr[-1] if pr else ''}")
    p = next(SRC.glob("ИМПОРТЫН ЗАРИМ*"))
    hdr, data = table(p)
    goods = sorted({r[1] for r in data})
    log("imports table:", len(goods), "goods; food items:", [g for g in goods if re.search(r"гурил|будаа|мах|сүү|цагаан|чихэр|өндөг|тос|алим|төмс|хүнс", g, re.I)])
    (OUT / "nso_tables_log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
