"""Task 1: inventory of data/raw/ -> data/interim/inventory.csv

Run from the repo root:  py -I scripts/build_inventory.py
Read-only on data/raw/. Stdlib only (see scripts/lite_excel.py for why).
Also writes data/interim/raw_sha256_before.csv so we can prove raw/ was not touched.
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # our own helper, not data
import lite_excel as lx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "interim"
SEVENZ = r"C:\Program Files\7-Zip\7z.exe"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_source(rel):
    top = rel.parts[0]
    if re.fullmatch(r"\d{4}", top):
        return "gaali"
    if top == "data-mn":
        return "data.mn"
    if top == "statics-center":
        return "NSO (table code not in filename)"
    return "other"


def period_hint(rel):
    """Read period ONLY from the filename. Returns (year, period_kind, n)."""
    name = rel.name
    stem = rel.stem
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", stem)
    if m:
        return m.group(1), "YYYY-N", m.group(2)
    m = re.fullmatch(r"(\d{4})-year-end", stem)
    if m:
        return m.group(1), "year-end", ""
    m = re.fullmatch(r"(\d{4})-dynamic", stem)
    if m:
        return m.group(1), "dynamic", ""
    m = re.fullmatch(r"(\d{4})_first_(\d+)_months?", stem)
    if m:
        return m.group(1), "first-n-months", m.group(2)
    m = re.fullmatch(r"trade-dynamic-(\d{4})-(\d{4})", stem)
    if m:
        return f"{m.group(1)}-{m.group(2)}", "trade-dynamic", ""
    m = re.fullmatch(r"gol-neriin-baraa-dynamic-(\d{4})", stem)
    if m:
        return m.group(1), "key-goods-dynamic", ""
    # inside an unpacked folder like 2016/2016-1/xx.xls
    if re.fullmatch(r"\d{4}", rel.parts[0]) and len(rel.parts) > 2:
        m = re.fullmatch(r"(\d{4})-(\d{1,2})", rel.parts[1])
        if m:
            return m.group(1), "YYYY-N (unpacked folder)", m.group(2)
        m = re.fullmatch(r"(\d{4})-year-end", rel.parts[1])
        if m:
            return m.group(1), "year-end (unpacked folder)", ""
    return "", "", ""


def archive_members(p):
    r = subprocess.run([SEVENZ, "l", "-slt", "-ba", "-sccUTF-8", str(p)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(OUT))
    if r.returncode != 0:
        return None, (r.stdout + r.stderr).strip().splitlines()[-1:] or ["7z failed"]
    names = [ln[7:] for ln in r.stdout.splitlines() if ln.startswith("Path = ")]
    return names, []


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in RAW.rglob("*") if p.is_file())
    rows, hashes = [], []
    for p in files:
        rel = p.relative_to(RAW)
        year, pkind, pn = period_hint(rel)
        ext = p.suffix.lower().lstrip(".")
        true = lx.sniff(p)
        digest = sha256(p)
        hashes.append((rel.as_posix(), p.stat().st_size, digest))
        sheets, nsheets, note = "", "", []
        members, nmem = "", ""
        if p.stat().st_size < 200 and ext in ("rar", "zip", "xls", "xlsx"):
            note.append("TINY FILE, content: " + p.read_bytes()[:120].decode("utf-8", "replace") + " (failed download?)")
        if true != ext and not (true in ("text",) and ext == "csv"):
            note.append(f"extension .{ext} but content is {true}")
        if true in ("xlsx", "xls"):
            try:
                sn = lx.sheet_names(p, true)
                sheets, nsheets = " | ".join(sn), len(sn)
            except Exception as e:  # noqa: BLE001
                note.append(f"UNREADABLE as Excel: {type(e).__name__}: {e}")
        elif true in ("rar", "zip"):
            mem, err = archive_members(p)
            if mem is None:
                note.append("UNREADABLE archive: " + " ".join(err))
            else:
                nmem = len(mem)
                members = " | ".join(mem)
        rows.append({
            "path": "data/raw/" + rel.as_posix(),
            "source": classify_source(rel),
            "ext": ext,
            "detected_type": true,
            "size_bytes": p.stat().st_size,
            "period_year_from_name": year,
            "period_kind_from_name": pkind,
            "period_n_from_name": pn,
            "n_sheets": nsheets,
            "sheet_names": sheets,
            "n_archive_members": nmem,
            "archive_members": members,
            "sha256": digest,
            "notes": "; ".join(note),
        })
    with open(OUT / "inventory.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "raw_sha256_before.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "size_bytes", "sha256"])
        w.writerows(hashes)
    print(f"{len(rows)} files -> {OUT / 'inventory.csv'}")


if __name__ == "__main__":
    main()
