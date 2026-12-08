"""The website's JSON files: they follow the contract, they match their sources, and the sample is not real."""
import copy
import csv
import json

import pandas as pd
import pytest

from conftest import ROOT, require
from src import web_contract, web_data

PUBLIC = ROOT / "web" / "public" / "data"


def load(name):
    return json.loads((PUBLIC / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sample():
    return web_data.build_sample_payload()


def test_sample_follows_the_contract(sample):
    assert web_contract.check_payload(sample) == []
    assert sample["metadata"]["is_fixture"] is True


def test_committed_sample_file_is_what_the_builder_makes(sample):
    """Guards against hand edits of the JSON."""
    assert load("mutton_forecast.sample.v1.json") == json.loads(web_data.to_json(sample))


def test_sample_never_reads_a_price_table(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("the sample builder must not read data tables")
    monkeypatch.setattr(pd, "read_parquet", forbidden)
    web_data.build_sample_payload()


def test_sample_shows_rises_falls_and_unchanged_units(sample):
    changes = [s["summary"]["change_1m_pct"] for s in sample["series"] if s["id"] != "national"]
    assert any(c > 0 for c in changes) and any(c < 0 for c in changes) and any(c == 0 for c in changes)


def break_it(sample, edit):
    broken = copy.deepcopy(sample)
    edit(broken)
    return web_contract.check_payload(broken)


@pytest.mark.parametrize("edit, expected", [
    (lambda p: p["metadata"].pop("is_fixture"), "is_fixture"),
    (lambda p: p["series"][3]["history"][5].update(price_mnt=float("nan")), "finite"),
    (lambda p: p["series"][3]["history"].pop(7), "every month"),
    (lambda p: p["series"][3]["forecast"].update(lo80=10 ** 9), "lo80 <= price"),
    (lambda p: p["series"][3]["quality"].update(zero_change_share_36m=0.99), "quality"),
    (lambda p: p["series"][3]["summary"].update(change_1m_pct=99.0), "change_1m_pct"),
    (lambda p: p["series"][0]["history"][-5].update(price_mnt=1.0), "median"),
    (lambda p: p["series"].pop(), "22 different units"),
    (lambda p: p["metadata"]["method"].update(name="M0"), "M0 is published"),
    (lambda p: p["metadata"].update(is_fixture=False), "sha256"),
])
def test_the_check_catches_a_broken_payload(sample, edit, expected):
    problems = break_it(sample, edit)
    assert any(expected in p for p in problems), problems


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


def test_map_has_the_same_22_units_as_the_sample(sample):
    features = load("mn_adm1.v1.json")["features"]
    codes = [f["properties"]["name"] for f in features]
    assert len(codes) == 22 and sorted(codes) == sorted(s["id"] for s in sample["series"] if s["id"] != "national")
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
