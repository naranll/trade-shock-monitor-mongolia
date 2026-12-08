"""FX monthly series, polygons and the proposed lookups."""
import csv
import hashlib

import pandas as pd
import pytest

from conftest import ROOT, require
from src import fx as fxm
from src import geo, stations

BASELINE = ROOT / "data" / "interim" / "raw_sha256_session3_before.csv"
INVENTORY = ROOT / "data" / "interim" / "inventory.csv"
NEW_USD = "data/raw/fx/currency-rate-USD_2010.xlsx"


def test_fx_starts_at_2010_01_with_no_missing_month(fx):
    expected = pd.period_range("2010-01", "2026-11", freq="M").strftime("%Y-%m").tolist()
    assert fx["month"].tolist() == expected
    assert fx["mnt_per_usd"].notna().all()


def test_fx_rates_positive_and_plausible(fx):
    assert (fx["mnt_per_usd"] > 1000).all() and (fx["mnt_per_usd"] < 4500).all()
    cny = fx["mnt_per_cny"].dropna()
    assert (cny > 200).all() and (cny < 700).all()


def test_fx_cny_is_empty_before_2015_and_complete_after(fx):
    before = fx["month"] < "2015-01"
    assert fx.loc[before, "mnt_per_cny"].isna().all() and (fx.loc[before, "n_days_mnt_per_cny"] == 0).all()
    assert fx.loc[~before, "mnt_per_cny"].notna().all() and (fx.loc[~before, "n_days_mnt_per_cny"] > 0).all()
    assert not fx.loc[before, "source_file"].str.contains("CNY").any()


def test_fx_partial_months_are_flagged(fx):
    assert (fx["n_days_mnt_per_usd"] <= fx["days_in_month"]).all()
    # the new USD file has no weekend rows until April 2011, and they were not filled
    no_weekends = pd.period_range("2010-01", "2011-04", freq="M").strftime("%Y-%m").tolist()
    later = ["2016-01", "2016-03", "2019-01", "2019-02", "2026-11"]
    assert fx.loc[fx["partial_month"], "month"].tolist() == no_weekends + later


def read_usd(file_name):
    return fxm.to_daily(fxm.read_fx_daily("USD", file_name), "mnt_per_usd")


@pytest.mark.needs("raw")
def test_new_usd_file_agrees_with_the_old_one_day_by_day():
    old, new = read_usd(fxm.OLD_USD_FILE), read_usd(fxm.SOURCE_FILES["USD"])
    both = old.merge(new, on="day", how="left", suffixes=("_old", "_new"), validate="1:1")
    assert len(both) == 4318 and both["mnt_per_usd_new"].notna().all()
    assert (both["mnt_per_usd_old"] == both["mnt_per_usd_new"]).all()


@pytest.mark.needs("raw")
def test_fx_monthly_usd_agrees_with_the_old_file(fx):
    """2026-11 is left out on purpose: the old file holds one day of it, the new file holds all 30."""
    old = fxm.monthly_average(read_usd(fxm.OLD_USD_FILE), "mnt_per_usd")
    old = old.assign(month=old["month"].astype(str)).query("month <= '2026-10'")
    both = old.merge(fx, on="month", how="left", suffixes=("_old", "_new"), validate="1:1")
    assert len(both) == 142
    assert (both["mnt_per_usd_old"] - both["mnt_per_usd_new"]).abs().max() < 1e-9
    assert (both["n_days_mnt_per_usd_old"] == both["n_days_mnt_per_usd_new"]).all()


@pytest.mark.needs("raw")
@pytest.mark.parametrize("code", ["USD", "CNY"])
def test_fx_totals_equal_the_source_rows(fx, code):
    """Mean times days, added over all months, is the sum of the daily rates from 2010-01 to 2026-11."""
    name = fxm.CURRENCIES[code]
    raw = fxm.read_fx_daily(code)
    source = raw.loc[raw["date"] < "2026-12-01", "rate"]
    assert fx[f"n_days_{name}"].sum() == len(source)
    assert (fx[name] * fx[f"n_days_{name}"]).sum() == pytest.approx(source.sum(), rel=1e-12)


@pytest.mark.parametrize("log, column, value", [(BASELINE, "added_in_session", "5"),
                                                (INVENTORY, "notes", "added in session 5")],
                         ids=["baseline", "inventory"])
def test_the_2010_usd_file_is_logged_as_session_5(log, column, value):
    with open(log, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["path"] == NEW_USD]
    assert len(rows) == 1 and len(rows[0]["sha256"]) == 64
    assert rows[0][column] == value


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
