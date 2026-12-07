#!/usr/bin/env python3
"""Download open files into data/raw/ and record provenance.

Run from the repo root:  python scripts/fetch_open_data.py [--dry-run]

- Never overwrites an existing file.
- Appends url, status, bytes, sha256 and time to data/raw/_manifest.csv.
- A failure is reported as MANUAL; it never stops the other downloads.
Status labels: VERIFIED = link was opened by hand-check before; GUESS = same naming pattern, may 404.
"""
import csv
import hashlib
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAW = Path("data/raw")
MANIFEST = RAW / "_manifest.csv"
UA = {"User-Agent": "Mozilla/5.0 (research; Mongolia Trade Shock Monitor)"}

# (folder, filename, url, status)
SOURCES = [
    ("fao", "food_price_indices_data.csv",
     "https://www.fao.org/media/docs/worldfoodsituationlibraries/wfs-library/food_price_indices_data.csv?sfvrsn=523ebd2a_85&download=true",
     "VERIFIED"),
    ("datamn", "weekly-mutton-prices-aimags-all-mn.csv",
     "https://data.mn/datasets/weekly-mutton-prices-aimags-all-mn.csv", "VERIFIED"),
    ("datamn", "weekly-beef-prices-aimags-all-mn.csv",
     "https://data.mn/datasets/weekly-beef-prices-aimags-all-mn.csv", "GUESS"),
    ("datamn", "weekly-milk-prices-aimags-all-mn.csv",
     "https://data.mn/datasets/weekly-milk-prices-aimags-all-mn.csv", "GUESS"),
    ("datamn", "weekly-flour-prices-aimags-all-mn.csv",
     "https://data.mn/datasets/weekly-flour-prices-aimags-all-mn.csv", "GUESS"),
    ("datamn", "cpi-national-by-category-monthly-all-mn.csv",
     "https://data.mn/datasets/cpi-national-by-category-monthly-all-mn.csv", "GUESS"),
    ("fred", "MCOILBRENTEU.csv",
     "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCOILBRENTEU", "GUESS"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log(row: list) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    new = not MANIFEST.exists()
    with MANIFEST.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "folder", "file", "url", "label", "result", "bytes", "sha256"])
        w.writerow(row)


def main() -> int:
    dry = "--dry-run" in sys.argv
    manual = []
    for folder, name, url, label in SOURCES:
        dest = RAW / folder / name
        if dest.exists():
            print(f"SKIP   {dest} (already exists)")
            continue
        if dry:
            print(f"PLAN   {label:8} {url} -> {dest}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) < 200 or data.lstrip()[:1] == b"<":
                raise ValueError(f"does not look like a data file ({len(data)} bytes)")
            dest.write_bytes(data)
            print(f"OK     {label:8} {dest} ({len(data):,} bytes)")
            log([now, folder, name, url, label, "ok", len(data), sha256(dest)])
        except Exception as e:  # keep going; report at the end
            print(f"MANUAL {label:8} {url}\n       reason: {e}")
            log([now, folder, name, url, label, f"failed: {e}", 0, ""])
            manual.append((name, url))
        time.sleep(1)
    if manual:
        print("\nDownload these by hand from the dataset pages and save them in the same folders:")
        for name, url in manual:
            print(f"  - {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
