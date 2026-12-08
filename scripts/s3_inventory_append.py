"""Add the raw files that arrived after session 1 to data/interim/inventory.csv (written in session 3).

Run from the repo root:   py -I scripts/s3_inventory_append.py
Reads data/raw/ (read-only). Appends one row per file that is not yet in inventory.csv (idempotent: a second run adds nothing).
Added in session 3: data/raw/gaali-extracts/ (moved in), data/raw/fx/, data/raw/geoboundaries/. In session 4: data/raw/fao/.
In session 5: data/raw/fx/currency-rate-USD_2010.xlsx.
Each row's note names the session that added it. The hash baseline for all of data/raw is
data/interim/raw_sha256_session3_before.csv (see scripts/s4_append_raw_baseline.py).
"""
import csv
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lite_excel as lx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INV = ROOT / "data" / "interim" / "inventory.csv"
SOURCE = {"gaali-extracts": "gaali (annual extracts 01-07)", "fx": "Bank of Mongolia FX (daily)",
          "geoboundaries": "geoBoundaries ADM1 MNG (OpenStreetMap-based)", "fao": "FAO Food Price Index"}
SESSION = {"gaali-extracts": 3, "fx": 3, "geoboundaries": 3, "fao": 4}   # which session added each folder
SESSION_BY_FILE = {"data/raw/fx/currency-rate-USD_2010.xlsx": 5}         # files added to a folder later


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with open(INV, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        fields, rows = rd.fieldnames, list(rd)
    have = {r["path"] for r in rows}
    added = []
    for top in SOURCE:
        d = RAW / top
        for p in sorted(x for x in d.rglob("*") if x.is_file()) if d.exists() else []:
            rel = "data/raw/" + p.relative_to(RAW).as_posix()
            if rel in have:
                continue
            ext = p.suffix.lstrip(".").lower()
            true = lx.sniff(p) if ext in ("xlsx", "xls", "csv", "zip", "rar") else ext
            sheets = ""
            if true in ("xlsx", "xls"):
                sheets = " | ".join(lx.sheet_names(p, true))
            row = {k: "" for k in fields}
            row.update({"path": rel, "source": SOURCE[top], "ext": ext, "detected_type": true,
                        "size_bytes": p.stat().st_size, "n_sheets": len(sheets.split(" | ")) if sheets else "",
                        "sheet_names": sheets, "sha256": sha256(p),
                        "notes": f"added in session {SESSION_BY_FILE.get(rel, SESSION[top])}" + ("; gaali-extracts moved here from data/gaali-extracts/" if top == "gaali-extracts" else "")})
            added.append(row)
    with open(INV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows + added)
    print(f"{len(added)} rows appended; inventory now {len(rows) + len(added)} rows")


if __name__ == "__main__":
    main()
