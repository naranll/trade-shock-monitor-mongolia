"""Task 2: extract COPIES of the gaali 2016-2019 archives into data/interim/extracted/<archive stem>/

Run from the repo root:  py -I scripts/extract_gaali_archives.py
- Reads data/raw/ only; writes only under data/interim/.
- Uses the already-installed 7-Zip (reads RAR and ZIP). Installs nothing.
- Stops without changing anything if any destination folder already holds files.
- Writes data/interim/extraction_log.csv (one row per archive) and
  data/interim/extracted_inventory.csv (one row per extracted file).
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lite_excel as lx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
DEST_ROOT = INTERIM / "extracted"
SEVENZ = r"C:\Program Files\7-Zip\7z.exe"
YEARS = {"2016", "2017", "2018", "2019"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def natural(p):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)]


def main():
    DEST_ROOT.mkdir(parents=True, exist_ok=True)
    archives = []
    for y in sorted(YEARS):
        archives += sorted([p for p in (RAW / y).iterdir()
                            if p.is_file() and p.suffix.lower() in (".rar", ".zip")], key=natural)
    # Check before extracting: a partial run would overwrite both CSV logs with partial results.
    done = [a.stem for a in archives if (DEST_ROOT / a.stem).exists() and any((DEST_ROOT / a.stem).iterdir())]
    if done:
        sys.exit(f"{len(done)} destination folders already hold files. Nothing was extracted or rewritten. "
                 "To rebuild, delete data/interim/extracted/ and run again.")
    log, inv = [], []
    for a in archives:
        dest = DEST_ROOT / a.stem
        row = {"archive": a.relative_to(ROOT).as_posix(), "dest": dest.relative_to(ROOT).as_posix(),
               "status": "", "exit_code": "", "n_files": "", "bytes": "", "detail": ""}
        kind = lx.sniff(a)
        if kind not in ("rar", "zip"):
            row["status"] = "SKIPPED_NOT_AN_ARCHIVE"
            row["detail"] = f"detected content type: {kind}; size {a.stat().st_size} bytes"
            log.append(row)
            continue
        dest.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([SEVENZ, "x", "-y", f"-o{dest}", str(a)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(INTERIM))
        files = sorted(p for p in dest.rglob("*") if p.is_file())
        escaped = [p for p in files if dest.resolve() not in p.resolve().parents]
        row["exit_code"] = r.returncode
        row["n_files"] = len(files)
        row["bytes"] = sum(p.stat().st_size for p in files)
        nested = [p.name for p in files if p.suffix.lower() in (".rar", ".zip")]
        if r.returncode == 0 and not escaped:
            row["status"] = "OK"
        else:
            row["status"] = "ERROR"
            row["detail"] = (r.stderr or r.stdout).strip().replace("\n", " ")[:300]
        if escaped:
            row["detail"] += " PATH ESCAPE: " + ", ".join(map(str, escaped))
        if nested:
            row["detail"] += " nested archives: " + ", ".join(nested)
        log.append(row)
        for p in files:
            t = lx.sniff(p)
            sheets = ""
            note = ""
            if t in ("xls", "xlsx"):
                try:
                    sheets = " | ".join(lx.sheet_names(p, t))
                except Exception as e:  # noqa: BLE001
                    note = f"UNREADABLE as Excel: {type(e).__name__}: {e}"
            if p.suffix.lower().lstrip(".") != t and t not in ("text",):
                note += f" ext .{p.suffix.lower().lstrip('.')} but content {t}"
            inv.append({"archive": a.name, "path": p.relative_to(ROOT).as_posix(),
                        "rel_in_archive": p.relative_to(dest).as_posix(), "ext": p.suffix.lower().lstrip("."),
                        "detected_type": t, "size_bytes": p.stat().st_size, "sheet_names": sheets,
                        "sha256": sha256(p), "notes": note.strip()})
    with open(INTERIM / "extraction_log.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)
    with open(INTERIM / "extracted_inventory.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(inv[0]))
        w.writeheader()
        w.writerows(inv)
    from collections import Counter
    print(Counter(r["status"] for r in log), f"{len(inv)} extracted files")


if __name__ == "__main__":
    main()
