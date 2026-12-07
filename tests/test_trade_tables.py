"""Checks on the four gaali tables (CLAUDE.md rules 4 and 7). Reference totals come from table 01."""
import pandas as pd
import pytest

from conftest import TOL, ROOT
from src import gaali

VALUE = ["exp_value_kusd", "imp_value_kusd"]


def _rel_diff(df, total):
    s = df.groupby("year")[VALUE].sum()
    t = total.set_index("year")[VALUE]
    return ((s - t) / t).abs()


def test_total_has_every_year_once(total):
    assert total["year"].tolist() == list(range(2016, 2027))
    assert total["year"].is_unique


def test_2026_is_labelled_year_to_date(total):
    assert total.loc[total.year == 2026, "period_label"].item() == "YTD Jan-Oct"
    assert (total.loc[total.year < 2026, "period_label"] == "full").all()


@pytest.mark.parametrize("name,key", [("by_hs", ["year", "hs4", "unit"]), ("by_partner", ["year", "partner"]),
                                      ("hs_partner", ["year", "hs4", "unit", "partner"])])
def test_unique_keys(request, name, key):
    df = request.getfixturevalue(name)
    assert not df.duplicated(key).any()


@pytest.mark.parametrize("name", ["by_hs", "hs_partner"])
def test_hs_codes_are_four_digit_strings(request, name):
    df = request.getfixturevalue(name)
    assert df["hs4"].map(type).eq(str).all()
    assert df["hs4"].str.fullmatch(r"\d{4}").all()
    assert (df["hs4"].str[0] == "0").any(), "leading zeros must survive (e.g. 0101)"


@pytest.mark.parametrize("name", ["total", "by_hs", "by_partner", "hs_partner"])
def test_no_negative_numbers(request, name):
    df = request.getfixturevalue(name)
    num = [c for c in df.columns if c.endswith("_kusd") or c.endswith("_qty")]
    assert (df[num] >= 0).all().all()


def test_every_row_has_a_unit_in_quantity_tables(by_hs, hs_partner):
    assert (by_hs["unit"] != "").all() and (hs_partner["unit"] != "").all()


def test_quantities_are_kept_per_unit(by_hs):
    """One HS code can legitimately appear in several units in a year (rule 4): the key is (year, hs4, unit)."""
    multi = by_hs.groupby(["year", "hs4"])["unit"].nunique()
    assert (multi > 1).any()


def test_same_unit_lines_were_added(by_hs):
    merged = by_hs[by_hs["n_lines"] > 1]
    assert set(merged["hs4"]) == {"2201", "2207", "3402"} and set(merged["unit"]) == {"л"} and len(merged) == 15


def test_9999_is_flagged_in_goods_table_and_absent_from_partner_tables(by_hs, hs_partner):
    assert by_hs.loc[by_hs["unclassified"], "hs4"].eq("9999").all()
    assert by_hs.loc[by_hs["hs4"] == "9999", "unclassified"].all()
    assert sorted(by_hs.loc[by_hs["unclassified"], "year"].unique()) == [2021, 2022, 2023, 2024, 2025, 2026]
    assert "9999" not in set(hs_partner["hs4"])


def test_goods_total_matches_01(by_hs, total):
    assert _rel_diff(by_hs, total).max().max() <= TOL


def test_goods_total_without_9999_matches_01_within_tolerance(by_hs, total):
    d = _rel_diff(by_hs[~by_hs["unclassified"]], total)
    assert d.max().max() <= TOL


def test_9999_explains_the_gap_in_goods_table(by_hs, total):
    """01 total = goods total without 9999 + the 9999 line, to rounding of thousand USD.

    The only other gap is the 8 blank-unit lines that were dropped on purpose (2016 and 2018):
    3.98 thousand USD of imports and 0.13 of exports in total.
    """
    no = by_hs[~by_hs["unclassified"]].groupby("year")[VALUE].sum()
    only = by_hs[by_hs["unclassified"]].groupby("year")[VALUE].sum().reindex(no.index).fillna(0)
    t = total.set_index("year")[VALUE]
    short = t - (no + only)                                    # positive = in 01 but not in our table
    assert (short.drop(index=[2016, 2018]).abs() <= 0.5).all().all()
    assert short["imp_value_kusd"].sum() == pytest.approx(3.98, abs=0.5)
    assert short["exp_value_kusd"].sum() == pytest.approx(0.13, abs=0.5)


def test_partner_total_matches_01(by_partner, total):
    assert _rel_diff(by_partner, total).max().max() <= TOL


def test_hs_partner_total_matches_01_without_9999(hs_partner, total):
    assert _rel_diff(hs_partner, total).max().max() <= TOL


def test_hs_partner_matches_goods_table_without_9999(hs_partner, by_hs):
    a = hs_partner.groupby("year")[VALUE].sum()
    b = by_hs[~by_hs["unclassified"]].groupby("year")[VALUE].sum()
    assert ((a - b).abs() / b).max().max() <= TOL


def test_partner_counts_and_continents(by_partner, hs_partner):
    assert by_partner["partner"].nunique() == 226 == hs_partner["partner"].nunique()
    blank = by_partner[by_partner["continent"] == ""]["partner"].unique().tolist()
    assert blank == ["Европын холбоо"]          # the EU appears once as a partner of its own, with no continent


def test_partner_names_agree_between_03_and_05(by_partner, hs_partner):
    assert set(by_partner["partner"]) == set(hs_partner["partner"])


def test_partner_dim_has_30_unique_partners():
    d = pd.read_csv(ROOT / "data" / "clean" / "partner_dim.csv", dtype=str, keep_default_na=False)
    assert len(d) == 30 and d["partner_mn"].is_unique and d["partner_en"].is_unique
    assert d["iso3"].map(lambda s: s == "" or len(s) == 3).all()
    assert d["rank"].astype(int).tolist() == list(range(1, 31))


def _source_cell(file, row):
    p = ROOT / "data" / "raw" / "gaali-extracts" / file
    return pd.read_excel(p, header=None, skiprows=row - 1, nrows=1, dtype=str, keep_default_na=False,
                         engine="openpyxl").iloc[0].tolist()


@pytest.mark.needs("raw")
def test_rows_trace_back_to_the_source_cell(hs_partner, by_partner, total):
    """Rule 7: spot-check rows against the raw workbook (year and value come from source_file / source_row)."""
    for _, r in hs_partner.sample(5, random_state=1).iterrows():
        cells = _source_cell(r["source_file"], int(r["source_row"]))
        pos = dict(gaali.layout("05", gaali.read_header(ROOT / "data" / "raw" / "gaali-extracts" / r["source_file"])))
        assert cells[pos["year"]] == str(r["year"]) and cells[pos["hs4"]] == r["hs4"]
    for _, r in by_partner.sample(5, random_state=1).iterrows():
        cells = _source_cell(r["source_file"], int(r["source_row"]))
        pos = dict(gaali.layout("03", gaali.read_header(ROOT / "data" / "raw" / "gaali-extracts" / r["source_file"])))
        assert cells[pos["year"]] == str(r["year"])
        assert float(cells[pos["exp_value_kusd"]].replace(",", "")) == pytest.approx(r["exp_value_kusd"])
    for _, r in total.iterrows():
        cells = _source_cell(r["source_file"], int(r["source_row"]))
        pos = dict(gaali.layout("01", gaali.read_header(ROOT / "data" / "raw" / "gaali-extracts" / r["source_file"])))
        assert float(cells[pos["exp_value_kusd"]].replace(",", "")) == pytest.approx(r["exp_value_kusd"])
        assert cells[pos["year"]] == str(r["year"])
