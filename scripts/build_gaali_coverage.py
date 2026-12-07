"""Task 3: gaali coverage matrix (year x month) from what is actually inside the files.

Run from the repo root (after build_inventory.py and extract_gaali_archives.py):
    py -I scripts/build_gaali_coverage.py

Method: for every gaali report (raw workbook, raw unpacked folder, or extracted archive) open
"Appendix 1" (total trade turnover) and read the period the file DECLARES about itself
("First N months / Эхний N сар", or a plain year for year-end). The matrix is keyed on the
declared period, not on the filename, so mislabelled files show up.

Outputs (all under data/interim/):
    gaali_coverage_long.csv     one row per report found
    gaali_coverage_matrix.csv   year x (1..12, year-end); cell codes explained in docs/inventory_report.md
    gaali_coverage_matrix.md    the same matrix as a markdown table
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lite_excel as lx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
YEARS = list(range(2016, 2027))


def table1_header(path):
    """Return (sheet_used, header_text) for Appendix 1 of a workbook."""
    kind = lx.sniff(path)
    names = lx.sheet_names(path, kind)
    idx = 0
    if len(names) > 3:  # multi-sheet workbook (2019-10 onwards): find sheet "1"
        for i, n in enumerate(names):
            nn = n.lower().replace("[hidden]", "").strip()
            if nn in ("1", "хавсралт 1", "appendix 1") or nn.startswith("1 "):
                idx = i
                break
        else:
            return None, "NO TABLE-1 SHEET"
    _, cells = lx.first_cells(path, idx, 8, kind)
    txt = " ".join(str(v).replace("\n", " ") for _, v in sorted(cells.items()) if isinstance(v, str))
    return names[idx], txt


def declared_period(text):
    m = re.search(r"First\s+0*(\d+)\s*months?", text, re.I) or re.search(r"Эхний\s+0*(\d+)\s*сар", text, re.I)
    yrs = [int(y) for y in re.findall(r"(20\d\d)\s*он", text)]
    return (int(m.group(1)) if m else None), (max(yrs) if yrs else None)


def label_from_name(stem):
    """(year, 'N' | 'YE') implied by the filename / folder name."""
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", stem)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d{4})-year-end", stem)
    if m:
        return int(m.group(1)), "YE"
    m = re.fullmatch(r"(\d{4})_first_(\d+)_months?", stem)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


def find_table1_file(folder):
    cands = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".xls", ".xlsx"):
            continue
        n = p.name.lower()
        if n.startswith("01") or n.startswith("1-r") or n.startswith("хавсралт 1."):
            if lx.sniff(p) in ("xls", "xlsx"):
                cands.append(p)
    return cands


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    reports = []  # dicts

    # A. raw top-level workbooks
    for y in YEARS:
        d = RAW / str(y)
        if not d.exists():
            continue
        for p in sorted(d.iterdir()):
            if p.is_file() and p.suffix.lower() in (".xls", ".xlsx") and "dynamic" not in p.name:
                ly, ln = label_from_name(p.stem)
                if ly is None:
                    continue
                reports.append({"form": "raw " + p.suffix.lower().lstrip("."), "file": p, "label": (ly, ln), "t1": p})
            elif p.is_dir():  # B. unpacked folders (2016-1, 2016-year-end)
                ly, ln = label_from_name(p.name)
                c = find_table1_file(p)
                reports.append({"form": "raw folder", "file": p, "label": (ly, ln), "t1": c[0] if c else None,
                                "n_cands": len(c)})
            elif p.is_file() and p.suffix.lower() in (".rar", ".zip"):
                ly, ln = label_from_name(p.stem)
                if ly is None:
                    continue
                kind = lx.sniff(p)
                if kind not in ("rar", "zip"):
                    reports.append({"form": "FAILED archive", "file": p, "label": (ly, ln), "t1": None,
                                    "fail": f"{p.stat().st_size} bytes, content is {kind}"})
                    continue
                ex = INTERIM / "extracted" / p.stem
                c = find_table1_file(ex) if ex.exists() else []
                reports.append({"form": p.suffix.lower().lstrip(".") + " archive", "file": p, "label": (ly, ln),
                                "t1": c[0] if c else None, "n_cands": len(c)})

    rows = []
    for r in reports:
        ly, ln = r["label"]
        row = {"label_year": ly, "label_period": ln, "form": r["form"],
               "location": r["file"].relative_to(ROOT).as_posix(), "table1_file": "", "table1_sheet": "",
               "declared_year": "", "declared_first_n_months": "", "declared_kind": "", "status": "", "note": ""}
        if r.get("fail"):
            row.update(status="FAILED_DOWNLOAD", note=r["fail"])
            rows.append(row)
            continue
        if r["t1"] is None:
            row.update(status="NO_TABLE1_FOUND")
            rows.append(row)
            continue
        row["table1_file"] = r["t1"].relative_to(ROOT).as_posix()
        try:
            sheet, txt = table1_header(r["t1"])
        except Exception as e:  # noqa: BLE001
            row.update(status="UNREADABLE", note=f"{type(e).__name__}: {e}")
            rows.append(row)
            continue
        row["table1_sheet"] = sheet or ""
        n, yr = declared_period(txt)
        notes = []
        if n is not None:
            kind, key = "cumulative", n
        else:
            kind, key = "year-end", "YE"
        if yr is None:
            # fall back to filename year, and say so
            yr = ly
            notes.append("declared year not readable in table 1; year taken from filename")
        if n is None and ln != "YE":
            notes.append("no 'First n months' text in table 1 but filename says a month")
        row.update(declared_year=yr, declared_first_n_months=n if n is not None else "", declared_kind=kind)
        row["_key"] = (yr, key)
        if (yr, key) != (ly, ln):
            notes.append(f"FILENAME SAYS {ly}/{ln}, FILE DECLARES {yr}/{key}")
        if r.get("n_cands", 1) > 1:
            notes.append(f"{r['n_cands']} candidate table-1 files; first used")
        row["status"] = "OK" if not any(s.startswith("FILENAME") for s in notes) else "MISLABELLED"
        row["note"] = "; ".join(notes)
        rows.append(row)

    # duplicates by declared key
    by_key = defaultdict(list)
    for row in rows:
        if "_key" in row:
            by_key[row["_key"]].append(row)
    for k, rs in by_key.items():
        if len(rs) > 1:
            for row in rs:
                row["note"] = (row["note"] + "; " if row["note"] else "") + \
                    f"{len(rs)} files declare the same period: " + ", ".join(x["location"].split('/')[-1] for x in rs)

    # matrix
    LAST_YEAR = max(YEARS)
    LAST_YEAR_LATEST = max(k[1] for k in by_key if k[0] == LAST_YEAR and k[1] != "YE")

    def cell(y, k):
        rs = by_key.get((y, k), [])
        if rs:
            mis = all(r["status"] == "MISLABELLED" for r in rs)  # a stray mislabelled copy does not taint a correctly-labelled file
            return ("C*" if k != "YE" else "Y*") if mis else ("C" if k != "YE" else "Y")
        # failed download whose filename points here?
        for row in rows:
            if row["status"] == "FAILED_DOWNLOAD" and (row["label_year"], row["label_period"]) == (y, k):
                return "F"
        if y == LAST_YEAR and (k == "YE" or k > LAST_YEAR_LATEST):
            return "n/y"  # after the newest report in hand for the current year: assumed not published yet
        return "×"

    cols = list(range(1, 13)) + ["YE"]
    matrix = {y: {k: cell(y, k) for k in cols} for y in YEARS}

    long_fields = ["label_year", "label_period", "form", "location", "table1_file", "table1_sheet", "declared_year",
                   "declared_first_n_months", "declared_kind", "status", "note"]
    rows.sort(key=lambda r: (int(r["declared_year"] or r["label_year"]), 99 if r["declared_kind"] == "year-end" else int(r["declared_first_n_months"] or 0), r["location"]))
    with open(INTERIM / "gaali_coverage_long.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=long_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    with open(INTERIM / "gaali_coverage_matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["year"] + [str(c) for c in cols])
        for y in YEARS:
            w.writerow([y] + [matrix[y][c] for c in cols])
    md = ["| year | " + " | ".join(str(c) if c != "YE" else "year-end" for c in cols) + " |",
          "|---|" + "---|" * len(cols)]
    for y in YEARS:
        md.append(f"| {y} | " + " | ".join(matrix[y][c] for c in cols) + " |")
    (INTERIM / "gaali_coverage_matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print()
    for row in rows:
        if row["status"] != "OK" or row["note"]:
            print(row["status"], row["location"], "|", row["note"])


if __name__ == "__main__":
    main()
