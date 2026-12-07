"""Session 2, task B (part 1): classify the gaali annual extracts by header, combine chunks per type.

Run from repo root:   py -B -I scripts/s2_gaali_annual_combine.py
Input : data/raw/gaali-extracts/*.xlsx   (read-only; moved into data/raw/ in session 3)
Output: data/interim/gaali_annual/classification.csv
        data/interim/gaali_annual/<type>.csv        type in 01 02 03 04 05 07
        data/interim/gaali_annual/combine_log.txt   what was checked and what was found

Rules (from the task, applied to the header row only; file names and sheet names are ignored):
  01 total trade        : Он, Экспорт үнийн дүн, Импорт үнийн дүн; no Барааны код, no Улс
  02 by goods           : Барааны код + Барааны нэр, no Улс
  03 by country         : Тив + Улс, no Барааны код
  04 country then goods : Улс column comes before Барааны код
  05 goods then country : Барааны код + Барааны нэр come before Улс (and no Ангилал - see note)
  07 main-goods dynamics: has an Ангилал column
Note: taken literally, the 05 rule also matches file 07 (its code and name also come before Улс).
I added "no Ангилал" to rule 05 so each file fits exactly one type; the log says so.

Numbers are read as text, commas stripped, validated with a regex, written as plain decimal text.
HS codes stay strings. Trade values are thousand USD. Quantities are never summed here.
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import xlsx_io as xt  # noqa: E402  (pandas.read_excel reader; replaced scripts/xlsx_text.py)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "gaali-extracts"
OUT = ROOT / "data" / "interim" / "gaali_annual"
NUM = re.compile(r"-?\d+(\.\d+)?")

H_YEAR, H_CODE, H_NAME, H_CTRY, H_CONT, H_CAT = "Он", "Барааны код", "Барааны нэр", "Улс", "Тив", "Ангилал"
H_XV, H_IV = "Экспорт үнийн дүн", "Импорт үнийн дүн"

LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s)


def classify(header):
    """Return list of types whose rule the header satisfies."""
    h = [x.strip() for x in header]
    pos = {n: i for i, n in enumerate(h)}
    has = lambda n: n in pos  # noqa: E731
    hits = []
    if h and set(h) == {H_YEAR, H_XV, H_IV}:
        hits.append("01")
    if has(H_CODE) and has(H_NAME) and not has(H_CTRY):
        hits.append("02")
    if has(H_CONT) and has(H_CTRY) and not has(H_CODE):
        hits.append("03")
    if has(H_CTRY) and has(H_CODE) and pos[H_CTRY] < pos[H_CODE] and not has(H_CAT):
        hits.append("04")
    if has(H_CODE) and has(H_NAME) and has(H_CTRY) and pos[H_CODE] < pos[H_CTRY] and pos[H_NAME] < pos[H_CTRY] \
            and not has(H_CAT):
        hits.append("05")
    if has(H_CAT):
        hits.append("07")
    return hits


# Output column names and the SOURCE COLUMN POSITIONS used to read each type.
# Positions are taken from the header, except file type 04 where header and data disagree (see log).
def layout(tp, header):
    h = [x.strip() for x in header]
    p = {n: i for i, n in enumerate(h)}
    if tp == "01":
        return [("year", p[H_YEAR]), ("export_value", p[H_XV]), ("import_value", p[H_IV])]
    if tp == "02":
        return [("year", p[H_YEAR]), ("hs_code", p[H_CODE]), ("hs_name", p[H_NAME]), ("unit", p["Нэгж"]),
                ("export_qty", p["Экспорт тоо хэмжээ"]), ("export_value", p[H_XV]),
                ("import_qty", p["Импорт тоо хэмжээ"]), ("import_value", p[H_IV])]
    if tp == "03":
        # Quantity columns are deliberately NOT carried over: in file 03 they add across HS codes with different
        # units and have no unit column that holds data. Values (thousand USD) only.
        return [("year", p[H_YEAR]), ("continent", p[H_CONT]), ("country", p[H_CTRY]),
                ("export_value", p[H_XV]), ("import_value", p[H_IV])]
    if tp == "04":
        # HEADER SAYS: 4=Нэгж 5=ExpQty 6=ExpValue 7=ImpQty 8=ImpValue. DATA HAS: numbers in 4,5,7,8, nothing in 6.
        # Reading used here (verified cell-by-cell against file type 05 in s2_gaali_annual_checks.py):
        #   4=ExpQty 5=ExpValue 6=(blank unit) 7=ImpQty 8=ImpValue
        return [("year", p[H_YEAR]), ("country", p[H_CTRY]), ("hs_code", p[H_CODE]), ("hs_name", p[H_NAME]),
                ("export_qty", 4), ("export_value", 5), ("import_qty", 7), ("import_value", 8)]
    if tp == "05":
        return [("year", p[H_YEAR]), ("hs_code", p[H_CODE]), ("hs_name", p[H_NAME]), ("country", p[H_CTRY]),
                ("unit", p["Нэгж"]), ("export_qty", p["Экспорт тоо хэмжээ"]), ("export_value", p[H_XV]),
                ("import_qty", p["Импорт тоо хэмжээ"]), ("import_value", p[H_IV])]
    if tp == "07":
        return [("year", p[H_YEAR]), ("category", p[H_CAT]), ("hs_code", p[H_CODE]), ("hs_name", p[H_NAME]),
                ("country", p[H_CTRY]), ("unit", p["Нэгж"]), ("export_qty", p["Экспорт тоо хэмжээ"]),
                ("export_value", p[H_XV]), ("import_qty", p["Импорт тоо хэмжээ"]), ("import_value", p[H_IV])]
    raise ValueError(tp)


NUMERIC = {"export_qty", "export_value", "import_qty", "import_value"}
# The same HS code can appear on several lines with different units (e.g. 0106 in heads and in pieces),
# so UNIT is part of the key. File 04 has no usable unit, so for 04 the only duplicate test possible is
# "identical in every numeric column too".
KEYS = {"01": ["year"], "02": ["year", "hs_code", "unit"], "03": ["year", "country"],
        "04": ["year", "country", "hs_code", "export_qty", "export_value", "import_qty", "import_value"],
        "05": ["year", "hs_code", "country", "unit"], "07": ["year", "hs_code", "country", "unit"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.xlsx"))
    log(f"{len(files)} files in {SRC.relative_to(ROOT).as_posix()}")

    cls_rows = []
    tables = defaultdict(list)       # type -> list of dict rows
    bad_numbers = []                 # (file, row, column, text)
    odd_hs = Counter()
    for f in files:
        rows = xt.iter_rows(f)
        _, hdr_cells = next(rows)
        header = [hdr_cells.get(i, "") for i in range(max(hdr_cells) + 1)]
        hits = classify(header)
        # literal rule-05 check, to report the 07 overlap honestly
        lit05 = (H_CODE in [x.strip() for x in header] and H_CTRY in [x.strip() for x in header]
                 and [x.strip() for x in header].index(H_CODE) < [x.strip() for x in header].index(H_CTRY))
        data = list(rows)
        tp = hits[0] if len(hits) == 1 else None
        years = Counter()
        if tp:
            lay = layout(tp, header)
            for rn, cells in data:
                rec = {}
                for name, i in lay:
                    v = cells.get(i)
                    v = v.strip() if isinstance(v, str) else v
                    if name in NUMERIC and v is not None:
                        v2 = v.replace(",", "")
                        if not NUM.fullmatch(v2):
                            bad_numbers.append((f.name, rn, name, v))
                        v = v2
                    rec[name] = v if v is not None else ""
                rec["source_file"] = f.name
                rec["source_row"] = rn
                years[rec["year"]] += 1
                if "hs_code" in rec and not re.fullmatch(r"\d{4}", rec["hs_code"]):
                    odd_hs[(tp, rec["hs_code"])] += 1
                tables[tp].append(rec)
        cls_rows.append({"file": f.name, "detected_type": "+".join(hits) if hits else "NONE",
                         "fits_literal_rule_05": lit05,
                         "years_found": ",".join(sorted(years)) if years else "", "rows": len(data),
                         "header": " | ".join(header)})
    with open(OUT / "classification.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cls_rows[0]))
        w.writeheader()
        w.writerows(cls_rows)

    log("\n== classification (file -> type, years, rows)")
    for r in cls_rows:
        log(f"  {r['file']:<36} {r['detected_type']:<5} years={r['years_found']:<12} rows={r['rows']}")
    nofit = [r["file"] for r in cls_rows if r["detected_type"] == "NONE"]
    two = [r["file"] for r in cls_rows if "+" in r["detected_type"]]
    log("files fitting no type:", nofit or "none")
    log("files fitting two types (after the no-Ангилал guard on 05):", two or "none")
    log("files that fit the LITERAL 05 rule:", [r["file"] for r in cls_rows if r["fits_literal_rule_05"]
                                                  and r["detected_type"] != "05"] or "none besides 05 files",
        "(these are the 07 files: literal rule would double-classify them)")
    log("non-numeric text found in numeric columns:", len(bad_numbers), bad_numbers[:5])
    log("HS codes that are not exactly 4 digits:", dict(odd_hs) or "none")

    # ------------------------------------------------------------------ combine + boundary checks
    log("\n== combined tables and chunk-boundary checks")
    for tp in sorted(tables):
        recs = tables[tp]
        cols = [k for k in recs[0].keys()]
        with open(OUT / f"{tp}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(recs)
        # year -> files
        yf = defaultdict(set)
        for r in recs:
            yf[r["year"]].add(r["source_file"])
        split = {y: sorted(s) for y, s in yf.items() if len(s) > 1}
        ys = sorted(int(y) for y in yf)
        gaps = [y for y in range(ys[0], ys[-1] + 1) if y not in ys]
        keyc = Counter(tuple(r[k] for k in KEYS[tp]) for r in recs)
        dups = {k: n for k, n in keyc.items() if n > 1}
        per_year = Counter(r["year"] for r in recs)
        log(f"[{tp}] rows={len(recs)} years {ys[0]}-{ys[-1]}; key={KEYS[tp]}")
        log(f"     year split across files: {split or 'none'}; missing years: {gaps or 'none'}; "
            f"duplicate keys: {len(dups)} {list(dups.items())[:3] if dups else ''}")
        log("     rows per year: " + ", ".join(f"{y}:{per_year[str(y)]}" for y in ys))
        # blank numeric cells
        blanks = Counter()
        for r in recs:
            for c in NUMERIC & set(r):
                if r[c] == "":
                    blanks[c] += 1
        if blanks:
            log(f"     blank numeric cells: {dict(blanks)}")
        negs = sum(1 for r in recs for c in NUMERIC & set(r) if r[c].startswith("-"))
        log(f"     negative numbers: {negs}")
        if "unit" in recs[0]:
            units = Counter(r["unit"] for r in recs)
            log(f"     distinct units ({len(units)}): " + ", ".join(f"{u or '<blank>'}:{n}" for u, n in units.most_common(25)))
            # HS codes with more than one unit inside one year
            uy = defaultdict(set)
            for r in recs:
                uy[(r["year"], r["hs_code"])].add(r["unit"])
            multi = {k: v for k, v in uy.items() if len(v) > 1}
            log(f"     (year, HS code) pairs reported in more than one unit: {len(multi)} of {len(uy)}")
            hs_multi = sorted({k[1] for k in multi})
            log(f"     distinct HS codes with that property: {len(hs_multi)}")
            blank_rows = [r for r in recs if r["unit"] == ""]
            log(f"     rows with a blank unit: {len(blank_rows)}")
        if tp == "04":
            log("     (file 04 carries no unit column that holds data; unit comes from 05)")
    (OUT / "combine_log.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
