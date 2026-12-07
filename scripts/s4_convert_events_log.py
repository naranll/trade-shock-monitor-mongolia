"""Convert the events workbook to the one copy the project uses: data/reference/events_log.csv.

Run from the repo root:   py -I scripts/s4_convert_events_log.py
Input : docs/events_log_clean.xlsx   (sheet `events`; not committed, not changed)
Output: data/reference/events_log.csv   UTF-8, dates as YYYY-MM-DD, empty cells stay empty

Text is copied as it is. Nothing is corrected or filled in. The script REFUSES to overwrite an existing CSV:
after the conversion the CSV is the master copy and is edited directly.
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "events_log_clean.xlsx"
TARGET = ROOT / "data" / "reference" / "events_log.csv"
DATE_COLUMNS = {"start", "end", "date_retrieved"}


def cell_to_text(value, column):
    """One cell -> text. A date column must hold a real Excel date or be empty."""
    if value is None:
        return ""
    if column in DATE_COLUMNS:
        if not isinstance(value, datetime):
            raise ValueError(f"column {column}: {value!r} is not an Excel date")
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def read_events_xlsx(path=SOURCE):
    """The `events` sheet -> (column names, list of rows as text). Fully empty rows are skipped."""
    rows = openpyxl.load_workbook(path, data_only=True)["events"].iter_rows(values_only=True)
    columns = [str(c).strip() for c in next(rows)]
    events = [{c: cell_to_text(v, c) for c, v in zip(columns, row)}
              for row in rows if any(v is not None for v in row)]
    return columns, events


def write_events_csv(columns, events, path=TARGET):
    """Write the CSV; mode "x" makes this fail if the file already exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(events)


def main():
    if TARGET.exists():
        sys.exit(f"{TARGET} already exists and is not overwritten. Edit it directly.")
    columns, events = read_events_xlsx()
    write_events_csv(columns, events)
    print(f"{len(events)} events written to {TARGET}")


if __name__ == "__main__":
    main()
