"""Add new raw files to the hash baseline, tagged with the session that added them.

Run from the repo root:   py -I scripts/s4_append_raw_baseline.py
Reads data/raw/ (read-only). Changes data/interim/raw_sha256_session3_before.csv only by:
  * adding the column `added_in_session` (rows that were already there get 3), and
  * appending one row per raw file that is not listed yet (tagged 4).
Existing hashes are never recomputed, so a changed raw file still fails the test. Safe to run twice.
A hash taken now proves the file is unchanged FROM NOW ON, not since it was downloaded.
"""
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "data" / "interim" / "raw_sha256_session3_before.csv"
FIELDS = ["path", "size", "sha256", "added_in_session"]


def tag_existing(rows, session):
    """Give every row without a session tag the session the baseline was first written in."""
    return [{**r, "added_in_session": r.get("added_in_session") or str(session)} for r in rows]


def new_rows(root, listed, session):
    """One baseline row for every file under data/raw/ whose path is not in `listed`."""
    out = []
    for p in sorted(x for x in (root / "data" / "raw").rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel not in listed:
            data = p.read_bytes()
            out.append({"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                        "added_in_session": str(session)})
    return out


def main():
    with open(BASELINE, newline="", encoding="utf-8") as f:
        rows = tag_existing(list(csv.DictReader(f)), session=3)
    added = new_rows(ROOT, {r["path"] for r in rows}, session=4)
    with open(BASELINE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows + added)
    print(f"{len(added)} rows appended; baseline now {len(rows) + len(added)} rows")
    for r in added:
        print("  ", r["path"])


if __name__ == "__main__":
    main()
