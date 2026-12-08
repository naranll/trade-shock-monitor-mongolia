"""Add the raw files that arrived in session 5 to the hash baseline.

Run from the repo root:   py -I scripts/s5_append_raw_baseline.py
Reads data/raw/ (read-only). Appends one row, tagged 5, per raw file that is not yet listed in
data/interim/raw_sha256_session3_before.csv. Existing rows are written back as they were. Safe to run twice.
A hash taken now proves the file is unchanged FROM NOW ON, not since it was downloaded.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s4_append_raw_baseline import BASELINE, FIELDS, ROOT, new_rows  # noqa: E402


def main():
    with open(BASELINE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    added = new_rows(ROOT, {r["path"] for r in rows}, session=5)
    with open(BASELINE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows + added)
    print(f"{len(added)} rows appended; baseline now {len(rows) + len(added)} rows")
    for r in added:
        print("  ", r["path"])


if __name__ == "__main__":
    main()
