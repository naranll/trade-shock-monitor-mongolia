"""NSO monthly price panel (rules 1, 4, 7)."""
import pandas as pd
import pytest

from conftest import ROOT

SWEET_PEPPER = "Амтат чинжүү, кг, импортын"


def test_21_aimags_plus_ulaanbaatar(prices):
    assert prices.loc[prices.level == "aimag", "aimag"].nunique() == 21
    assert prices.loc[prices.level == "capital", "aimag"].unique().tolist() == ["Улаанбаатар"]
    assert "Завхан" in set(prices["aimag"])            # the aimag without leading spaces must not be lost


def test_43_goods_and_one_unit_each(prices):
    assert prices["good"].nunique() == 43
    assert (prices.groupby("good")["unit"].nunique() == 1).all()


def test_unique_key(prices):
    assert not prices.duplicated(["aimag", "good", "month"]).any()


def test_month_index_is_continuous(prices):
    expected = pd.period_range("2010-12", "2026-10", freq="M").strftime("%Y-%m").tolist()
    assert sorted(prices["month"].unique()) == expected


def test_no_interior_gaps_in_any_series(prices):
    """A series may start late (sweet pepper) but must have no hole inside (missing values are not filled)."""
    for _, g in prices.groupby(["aimag", "good"]):
        p = pd.PeriodIndex(g["month"], freq="M")
        assert len(p) == (p.max() - p.min()).n + 1


def test_missing_values_are_not_filled(prices):
    sp = prices[(prices["good"] == SWEET_PEPPER) & (prices["level"] == "aimag")]
    assert sp["month"].min() == "2016-01"            # Ulaanbaatar has sweet pepper from 2010-12; the 21 aimags only from 2016-01
    assert prices.groupby("good").size().min() < prices.groupby("good").size().max()


def test_prices_positive_and_finite(prices):
    assert (prices["price_mnt"] > 0).all() and prices["price_mnt"].notna().all()


def test_all_43_goods_have_a_proposed_group(prices):
    assert prices["good_group_proposed"].notna().all()
    assert set(prices["good_group_proposed"]) == {"meat", "dairy", "flour_cereal", "produce", "fuel", "other"}


@pytest.mark.needs("raw")
def test_cleaned_total_equals_source_total(prices):
    """Rule 7: the sum of prices in the clean table equals the sum of every numeric 'Утга' cell in the raw workbook."""
    from src import nso_prices
    raw = pd.read_excel(nso_prices.find_panel(), dtype=str, keep_default_na=False, engine="openpyxl")
    src_total = pd.to_numeric(raw["Утга"].replace("", None)).sum()
    assert prices["price_mnt"].sum() == pytest.approx(src_total, rel=1e-12)
    assert len(prices) == pd.to_numeric(raw["Утга"].replace("", None)).notna().sum()


def test_2024_to_2026_is_complete(prices):
    a = prices[(prices.level == "aimag") & (prices.date >= "2024-01-01")]
    assert len(a) == 21 * 43 * 34


@pytest.mark.needs("session2_prices")
def test_matches_session2_interim_table(prices):
    old = pd.read_csv(ROOT / "data" / "interim" / "nso_prices" / "nso_prices_long.csv")
    assert len(old) == len(prices)
    assert old["price"].sum() == pytest.approx(prices["price_mnt"].sum(), rel=1e-12)
