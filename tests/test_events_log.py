"""data/reference/events_log.csv: hand-researched events. These tests check FORM, not whether an event is true."""
import calendar
import csv
import re
from datetime import date

import pytest

from conftest import ROOT

LOG = ROOT / "data" / "reference" / "events_log.csv"
CONFIDENCE = {"High", "Medium-High", "Medium", "Low"}
PRECISION = {"day", "month", "year"}
COLUMNS = ["event_id", "event", "start", "end", "start_precision", "end_precision", "products_affected",
           "source_urls", "date_retrieved", "start_confidence", "end_confidence", "notes_what_to_verify"]


def parse_iso(text):
    """A date written exactly as YYYY-MM-DD. Raises on anything else (for example 1/5/2024)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError(f"not an ISO date: {text!r}")
    return date.fromisoformat(text)


def fits_precision(d, precision, side):
    """Does the written day match how precisely the date is known?

    A date known only to the month or year is stored as the edge of that period: its first day for a start,
    its last day for an end. So the window never claims more exactness than the source gives.
    """
    if precision == "day":
        return True
    if precision == "month":
        return d.day == (1 if side == "start" else calendar.monthrange(d.year, d.month)[1])
    if precision == "year":
        return (d.month, d.day) == ((1, 1) if side == "start" else (12, 31))
    return False


@pytest.fixture(scope="module")
def events():
    with open(LOG, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == COLUMNS
        return list(reader)


def test_there_are_events_with_unique_ids(events):
    ids = [e["event_id"] for e in events]
    assert ids and all(ids) and len(ids) == len(set(ids))
    assert all(e["event"] for e in events)


def test_dates_parse_and_start_is_not_after_end(events):
    """A blank end means the event is still running (it must not be used for 'unknown')."""
    for e in events:
        start = parse_iso(e["start"])
        if e["end"]:
            assert start <= parse_iso(e["end"]), e["event_id"]


def test_url_and_retrieval_date_present(events):
    for e in events:
        assert re.search(r"https?://\S+", e["source_urls"]), e["event_id"]
        parse_iso(e["date_retrieved"])


def test_confidence_labels(events):
    for e in events:
        assert e["start_confidence"] in CONFIDENCE, e["event_id"]
        if e["end"]:
            assert e["end_confidence"] in CONFIDENCE, e["event_id"]
        else:
            assert e["end_confidence"] == "" and e["end_precision"] == "", e["event_id"]


def test_precision_matches_the_date(events):
    for e in events:
        for side in ("start", "end"):
            if not e[side]:
                continue
            precision = e[f"{side}_precision"]
            assert precision in PRECISION, (e["event_id"], side)
            assert fits_precision(parse_iso(e[side]), precision, side), (e["event_id"], side, e[side], precision)


@pytest.mark.parametrize("day,precision,side,ok", [
    ("2025-01-01", "year", "start", True), ("2025-12-31", "year", "end", True),
    ("2025-05-14", "year", "start", False), ("2025-01-01", "year", "end", False),
    ("2024-02-01", "month", "start", True), ("2024-02-29", "month", "end", True),
    ("2024-02-28", "month", "end", False), ("2024-05-01", "day", "start", True),
    ("2024-05-01", "week", "start", False),
])
def test_precision_rule_itself(day, precision, side, ok):
    assert fits_precision(parse_iso(day), precision, side) is ok


def test_only_one_copy_is_tracked_in_reference():
    """One file per hand-made table: a stray copy (events_log (1).csv, an .xlsx) fails."""
    assert sorted(p.name for p in LOG.parent.iterdir()) == ["aimag_polygon.csv", "events_log.csv"]
