"""The website's reference files (events, map, unit codes) match their sources. The forecast file: test_web_export."""
import csv
import json
import re

import pandas as pd
import pytest

from conftest import ROOT, require
from src import web_contract, web_data

PUBLIC = ROOT / "web" / "public" / "data"


def load(name):
    return json.loads((PUBLIC / name).read_text(encoding="utf-8"))


def test_reference_files_follow_the_contract_and_event_text_is_still_proposed():
    events, mapped = load("events.v1.json"), load("mn_adm1.v1.json")
    assert web_contract.check_events(events) == [] and web_contract.check_map(mapped) == []
    # the owner has not approved event_public_text_proposed.csv; change this only when they have
    assert events["text_status"] == "proposed"
    assert {events["card"], mapped["card"]} == {web_data.CARD_PUBLIC}


def test_events_file_matches_the_log_row_for_row():
    with open(web_data.EVENTS_LOG, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    events = load("events.v1.json")["events"]
    assert [e["id"] for e in events] == [r["event_id"] for r in rows]
    for event, row in zip(events, rows):
        assert (event["start"], event["end"] or "") == (row["start"], row["end"])
        assert (event["start_confidence"], event["end_confidence"] or "") == (row["start_confidence"],
                                                                             row["end_confidence"])
        assert event["name"] == row["event"]


def test_working_notes_are_not_published():
    """The log's notes quote unchecked figures: none of that text, and no percentage, may reach the browser."""
    published = (PUBLIC / "events.v1.json").read_text(encoding="utf-8")
    with open(web_data.EVENTS_LOG, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            assert row["notes_what_to_verify"][:60] not in published
    for event in load("events.v1.json")["events"]:
        assert event["note"] and event["products"]
        assert "%" not in event["note"] + event["products"]
        assert "your" not in (event["note"] + event["products"]).lower().split()


def test_events_reader_refuses_an_event_without_public_text(tmp_path):
    lines = web_data.EVENT_TEXT.read_text(encoding="utf-8").splitlines()
    path = tmp_path / "text.csv"
    path.write_text("\n".join(lines[:-1]), encoding="utf-8")
    with pytest.raises(ValueError, match="same events"):
        web_data.read_events(text_path=path)


def test_events_reader_refuses_an_unknown_confidence(tmp_path):
    text = web_data.EVENTS_LOG.read_text(encoding="utf-8").replace(",High,", ",Certain,", 1)
    path = tmp_path / "events.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="unknown"):
        web_data.read_events(path)


def test_map_has_the_same_22_units_as_the_forecast_file():
    features = load("mn_adm1.v1.json")["features"]
    codes = [f["properties"]["name"] for f in features]
    series = load("mutton_forecast.v1.json")["series"]
    assert len(codes) == 22 and sorted(codes) == sorted(s["id"] for s in series if s["id"] != "national")
    assert web_data.CAPITAL_CODE in codes


def test_each_label_point_lies_inside_its_own_unit():
    for ft in load("mn_adm1.v1.json")["features"]:
        point = pd.DataFrame([ft["properties"]["label_point"]]).to_numpy(dtype=float)
        hits = [bool(web_data._inside(point, web_data.np.asarray(part[0]))[0]
                     and not any(web_data._inside(point, web_data.np.asarray(h))[0] for h in part[1:]))
                for part in ft["geometry"]["coordinates"]]
        assert any(hits), ft["properties"]["name_en"]


@pytest.mark.needs("raw")
def test_committed_map_is_what_the_builder_makes():
    assert load("mn_adm1.v1.json") == json.loads(web_data.to_json(web_data.build_map_file()))


def test_unit_codes_match_the_price_table():
    """Only names and codes are read: no price."""
    require("clean")
    table = pd.read_parquet(ROOT / "data" / "clean" / "nso_prices_monthly.parquet", columns=["aimag", "geo_code"])
    expected = dict(table.drop_duplicates().itertuples(index=False, name=None))
    assert {u["name_mn"]: u["id"] for u in web_data.read_units()} == expected


@pytest.mark.needs("raw")
def test_the_boundary_licence_shown_is_the_one_in_its_metadata():
    metadata = (web_data.BOUNDARIES.parent / "geoBoundaries-MNG-ADM1-metaData.txt").read_text(encoding="utf-8")
    licence = re.search(r"^License: (.+?)\s*$", metadata, flags=re.M).group(1)
    for name in ("README.md", "web/src/components/SourcesFooter.tsx"):
        shown = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert licence in shown, name
