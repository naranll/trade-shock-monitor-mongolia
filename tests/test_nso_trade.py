"""NSO key goods trade, de-cumulated (rules 4 and 7)."""
import numpy as np
import pandas as pd
import pytest

from conftest import ROOT
from src import nso_trade as nt


def test_good_counts(nso_trade):
    assert nso_trade.groupby("flow")["good"].nunique().to_dict() == {"export": 33, "import": 48}


def test_months_are_continuous_for_every_series(nso_trade):
    expected = pd.period_range("2011-01", "2026-10", freq="M").strftime("%Y-%m").tolist()
    for _, g in nso_trade.groupby(["flow", "good", "indicator"]):
        assert g["month"].tolist() == expected


def test_months_sum_back_to_the_last_cumulative_figure(nso_trade):
    sb = nt.sum_back_check(nso_trade)
    assert len(sb) > 2000
    assert sb["abs_diff"].max() <= 1e-4


def test_december_figure_is_the_sum_of_the_twelve_months(nso_trade):
    g = nso_trade[(nso_trade["flow"] == "export") & (nso_trade["good"] == "Адууны мах") & (nso_trade["indicator"] == "qty")
                  & (nso_trade["year"] == 2023)]
    assert len(g) == 12
    assert g["monthly_value"].sum() == pytest.approx(g.loc[g.month_num == 12, "cum_value"].item(), abs=1e-4)


def test_negatives_are_only_where_flagged(nso_trade):
    neg = nso_trade["monthly_value"] < 0
    assert (nso_trade.loc[neg, "flag"] == "negative").all()
    assert not (nso_trade.loc[nso_trade["flag"] == "ok", "monthly_value"] < 0).any()


def test_missing_months_are_flagged_not_filled(nso_trade):
    miss = nso_trade["cum_value"].isna()
    assert (nso_trade.loc[miss, "flag"] == "cum_missing").all()
    assert nso_trade.loc[miss, "monthly_value"].isna().all()
    # the only series with no numbers at all: packaged medicine imports have no quantity
    assert nso_trade.loc[miss, "good"].unique().tolist() == ["Тунгаар савлагдсан эм"]


def test_meat_lines_come_first_in_exports(nso_trade):
    first = nso_trade[nso_trade["flow"] == "export"].drop_duplicates("good")["good"].tolist()[:4]
    assert set(first) == {"Үхрийн хөлдүү мах", "Адууны мах", "Малын дайвар бүтээгдэхүүн", "Богийн өлөн гэдэс"}


def test_units_come_from_the_label(nso_trade):
    q = nso_trade[(nso_trade["indicator"] == "qty") & (nso_trade["good"] == "Үхрийн хөлдүү мах")]
    assert q["unit_label"].unique().tolist() == ["тн"]
    v = nso_trade[nso_trade["indicator"] == "value_kusd"]
    assert v["unit_label"].nunique() > 1          # value rows still carry the good's quantity-unit label; value is kusd


def test_annual_beef_and_horse_meat_match_gaali_except_known_break(nso_trade):
    by_hs = pd.read_parquet(ROOT / "data" / "clean" / "trade_by_hs.parquet")
    r = nt.reconcile_with_gaali(nso_trade, by_hs)
    q = r[(r["indicator"] == "qty") & r["year"].between(2016, 2025)].copy()
    q["abs_diff_t"] = (q["nso"] - q["gaali"]).abs()
    bad = q[q["abs_diff_t"] > 0.05]
    assert list(zip(bad["good"], bad["year"])) == [("Адууны мах", 2025)]      # 34,653.54 vs 33,900.54 tonnes (+2.2%)

@pytest.mark.parametrize("year,nso_t,gaali_t", [(2025, 34653.54, 33900.54), (2026, 27039.82, 27019.82)])
def test_horse_meat_gap_quoted_in_the_data_dictionary(nso_trade, hs_partner, year, nso_t, gaali_t):
    """HS 0205 export tonnes: NSO key-goods table against gaali extract 05, added over partners (kg only)."""
    n = nso_trade[(nso_trade["flow"] == "export") & (nso_trade["good"] == "Адууны мах")
                  & (nso_trade["indicator"] == "qty") & (nso_trade["year"] == year)]
    g = hs_partner[(hs_partner["hs4"] == "0205") & (hs_partner["year"] == year)]
    assert g["unit"].unique().tolist() == ["кг"]
    assert n["monthly_value"].sum() == pytest.approx(nso_t, abs=0.01)
    assert g["exp_qty"].sum() / 1000 == pytest.approx(gaali_t, abs=0.01)
