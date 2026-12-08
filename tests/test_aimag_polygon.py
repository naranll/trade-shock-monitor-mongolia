"""The owner approved the aimag-polygon mapping on condition that these checks pass."""
import json

import pandas as pd
import pytest

from conftest import ROOT, require
from src import geo

MAPPING = geo.APPROVED_MAPPING
BOUNDARY_FILES = ("geoBoundaries-MNG-ADM1.geojson", "geoBoundaries-MNG-ADM1_simplified.geojson")


def panel_unit_names():
    """One name per (name, code, level) unit of the price panel. No price is read."""
    require("clean")
    units = pd.read_parquet(ROOT / "data" / "clean" / "nso_prices_monthly.parquet",
                            columns=["aimag", "geo_code", "level"]).drop_duplicates()
    return list(units["aimag"])


def boundary_isos(name):
    require("raw")
    source = json.loads((geo.GEO_RAW / name).read_text(encoding="utf-8"))
    return [f["properties"]["shapeISO"] for f in source["features"]]


@pytest.mark.parametrize("boundary_file", BOUNDARY_FILES)
def test_mapping_meets_the_approval_condition(boundary_file):
    mapping = pd.read_csv(MAPPING, encoding="utf-8")
    assert len(mapping) == 22
    assert geo.approval_failures(mapping, panel_unit_names(), boundary_isos(boundary_file)) == []


UNITS = [f"unit{i}" for i in range(22)]
ISOS = [f"MN-{i}" for i in range(22)]


def good():
    return pd.DataFrame({"nso_name": UNITS, "shapeISO": ISOS})


@pytest.mark.parametrize("edit, panel, file_isos, expected", [
    (lambda m: m.loc.__setitem__((3, "nso_name"), "typo"), UNITS, ISOS, "row 5: nso_name 'typo' appears 0 times"),
    (lambda m: m.loc.__setitem__((3, "nso_name"), "unit4"), UNITS, ISOS, "'unit4' is used 2 times"),
    (lambda m: None, UNITS + ["unit7"], ISOS, "'unit7' appears 2 times"),
    (lambda m: None, UNITS, ISOS[1:], "shapeISO 'MN-0' appears 0 times"),
    (lambda m: None, UNITS, ISOS + ["MN-2"], "shapeISO 'MN-2' appears 2 times"),
    (lambda m: m.loc.__setitem__((3, "shapeISO"), "MN-4"), UNITS, ISOS, "is used by 2 rows"),
    (lambda m: m.drop(index=9, inplace=True), UNITS, ISOS, "'unit9' is used 0 times"),
])
def test_the_condition_can_fail(edit, panel, file_isos, expected):
    mapping = good()
    edit(mapping)
    failures = geo.approval_failures(mapping, panel, file_isos)
    assert any(expected in f for f in failures), failures


def test_the_approved_file_is_the_mapping_in_the_code():
    """One mapping, two places (the notebook shows the one in the code): they must not drift apart."""
    approved = pd.read_csv(geo.APPROVED_MAPPING, encoding="utf-8").fillna("")
    assert approved.to_dict("records") == geo.proposed_mapping().to_dict("records")


def test_a_clean_mapping_has_no_failures():
    assert geo.approval_failures(good(), UNITS, ISOS) == []
