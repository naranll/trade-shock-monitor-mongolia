"""FX monthly series, polygons and the proposed lookups."""
import csv
import hashlib

import pandas as pd
import pytest

from conftest import ROOT, require
from src import geo, stations

BASELINE = ROOT / "data" / "interim" / "raw_sha256_session3_before.csv"


def test_fx_months_are_continuous(fx):
    expected = pd.period_range("2015-01", "2026-11", freq="M").strftime("%Y-%m").tolist()
    assert fx["month"].tolist() == expected


def test_fx_rates_positive_and_plausible(fx):
    assert (fx["mnt_per_usd"] > 1500).all() and (fx["mnt_per_usd"] < 4500).all()
    assert (fx["mnt_per_cny"] > 200).all() and (fx["mnt_per_cny"] < 700).all()


def test_fx_partial_months_are_flagged(fx):
    assert (fx["n_days_mnt_per_usd"] <= fx["days_in_month"]).all()
    assert fx.loc[fx["partial_month"], "month"].tolist() == ["2016-01", "2016-03", "2019-01", "2019-02", "2026-11"]


@pytest.mark.needs("geo_copy")
def test_22_polygons_one_per_aimag_plus_capital():
    p = geo.read_polygons()
    assert len(p) == 22 and p["shapeName"].is_unique and p["shapeISO"].is_unique


@pytest.mark.needs("geo_copy")
def test_polygon_mapping_is_complete_and_one_to_one(prices):
    problems = geo.check_mapping(geo.read_polygons(), geo.proposed_mapping(), prices["aimag"].unique())
    assert problems == []


@pytest.mark.needs("raw")
def test_stations_29_each_mapped_to_a_known_aimag(prices):
    s = stations.list_stations()
    t = stations.proposed_station_table(s)
    assert len(s) == 29
    assert set(t["aimag_proposed"]) <= set(prices["aimag"])
    assert (t["latitude"] == "").all() and (t["longitude"] == "").all()      # nothing invented
    assert set(t["confidence"]) <= {"high", "medium", "low"}


def read_baseline(path):
    """The list of raw files and their fingerprints. A missing or empty list is a failure, never a pass."""
    assert path.is_file(), f"hash baseline is missing: {path} (it is tracked in Git: restore it)"
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows, f"hash baseline lists no files: {path}"
    return rows


def compare_with_baseline(root, rows):
    """Check EVERY listed file and return (missing paths, changed paths)."""
    missing, changed = [], []
    for r in rows:
        p = root / r["path"]
        if not p.is_file():
            missing.append(r["path"])
        elif hashlib.sha256(p.read_bytes()).hexdigest() != r["sha256"]:
            changed.append(r["path"])
    return missing, changed


def test_raw_folder_is_untouched():
    """Every file in the hash baseline is still in data/raw with the same bytes. Reports all problems at once."""
    rows = read_baseline(BASELINE)      # before the skip: a lost baseline must fail even without raw data
    require("raw")
    missing, changed = compare_with_baseline(ROOT, rows)
    if missing or changed:
        listing = [f"MISSING {p}" for p in missing] + [f"CHANGED {p}" for p in changed]
        summary = f"data/raw: {len(missing)} missing, {len(changed)} changed"
        pytest.fail("\n".join([summary] + listing), pytrace=False)


def test_every_missing_and_changed_file_is_reported(tmp_path):
    for name in ("same", "edited"):
        (tmp_path / name).write_bytes(b"x")
    good = hashlib.sha256(b"x").hexdigest()
    rows = [{"path": n, "sha256": good} for n in ("gone_1", "same", "edited", "gone_2")]
    (tmp_path / "edited").write_bytes(b"y")
    assert compare_with_baseline(tmp_path, rows) == (["gone_1", "gone_2"], ["edited"])


@pytest.mark.parametrize("content", [None, "path,size,sha256,added_in_session"], ids=["no file", "header only"])
def test_a_missing_or_empty_baseline_fails(tmp_path, content):
    path = tmp_path / "baseline.csv"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(AssertionError):
        read_baseline(path)
