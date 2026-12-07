"""FX monthly series, polygons and the proposed lookups."""
import pandas as pd

from conftest import ROOT
from src import geo, stations


def test_fx_months_are_continuous(fx):
    expected = pd.period_range("2015-01", "2026-11", freq="M").strftime("%Y-%m").tolist()
    assert fx["month"].tolist() == expected


def test_fx_rates_positive_and_plausible(fx):
    assert (fx["mnt_per_usd"] > 1500).all() and (fx["mnt_per_usd"] < 4500).all()
    assert (fx["mnt_per_cny"] > 200).all() and (fx["mnt_per_cny"] < 700).all()


def test_fx_partial_months_are_flagged(fx):
    assert (fx["n_days_mnt_per_usd"] <= fx["days_in_month"]).all()
    assert fx.loc[fx["partial_month"], "month"].tolist() == ["2016-01", "2016-03", "2019-01", "2019-02", "2026-11"]


def test_22_polygons_one_per_aimag_plus_capital():
    p = geo.read_polygons()
    assert len(p) == 22 and p["shapeName"].is_unique and p["shapeISO"].is_unique


def test_polygon_mapping_is_complete_and_one_to_one(prices):
    problems = geo.check_mapping(geo.read_polygons(), geo.proposed_mapping(), prices["aimag"].unique())
    assert problems == []


def test_stations_29_each_mapped_to_a_known_aimag(prices):
    s = stations.list_stations()
    t = stations.proposed_station_table(s)
    assert len(s) == 29
    assert set(t["aimag_proposed"]) <= set(prices["aimag"])
    assert (t["latitude"] == "").all() and (t["longitude"] == "").all()      # nothing invented
    assert set(t["confidence"]) <= {"high", "medium", "low"}


def test_raw_folder_is_untouched():
    """The hash baseline taken at the start of session 3 still matches every file in data/raw."""
    import csv
    import hashlib
    base = ROOT / "data" / "interim" / "raw_sha256_session3_before.csv"
    if not base.exists():
        return
    for r in csv.DictReader(open(base, encoding="utf-8")):
        h = hashlib.sha256((ROOT / r["path"]).read_bytes()).hexdigest()
        assert h == r["sha256"], r["path"]
