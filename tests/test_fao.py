"""FAO Food Price Index monthly table (CLAUDE.md rule 7)."""
import csv
import warnings

import openpyxl
import pandas as pd
import pytest

from conftest import ROOT
from src import fao as fm

SIX = fm.SERIES
SIX_REAL = [f"{s}_real" for s in SIX]


def test_443_continuous_months(fao):
    assert len(fao) == 443
    assert fao["month"].iloc[0] == "1990-01" and fao["month"].iloc[-1] == "2026-11"
    assert fao["month"].tolist() == pd.period_range("1990-01", "2026-11", freq="M").strftime("%Y-%m").tolist()


def test_values_positive_and_base_recorded(fao):
    assert (fao[SIX + SIX_REAL] > 0).all().all()
    assert fao["base_period"].unique().tolist() == ["2014-2016=100"]


def test_the_2014_2016_average_is_100(fao):
    """What 'base 2014-2016=100' means: the nominal index averages 100 over those 36 months."""
    base = fao[fao["date"].dt.year.between(2014, 2016)]
    assert len(base) == 36
    assert (base[SIX].mean() - 100).abs().max() < 0.05


@pytest.mark.needs("raw")
@pytest.mark.parametrize("sheet,expected", [
    ("Indices_Monthly", ["Date", "Food Price Index", "Meat", "Dairy", "Cereals", "Oils", "Sugar"]),
    ("Indices_Monthly_Real", ["Month", "Food Price Index", "Meat Price Index", "Dairy Price Index",
                              "Cereals Price Index", "Oils Price Index", "Sugar Price Index"]),
])
def test_the_six_header_names_are_in_the_source(sheet, expected):
    """Written out here on purpose, so a change to the names in src/fao.py cannot pass unnoticed."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(fm.WORKBOOK, data_only=True)[sheet]
    header = [str(c.value).strip() for c in ws[3] if c.value is not None]
    assert header == expected
    assert [fm.SHEETS[sheet][0]] + list(fm.SHEETS[sheet][1]) == expected


def test_columns_are_picked_by_name_not_position():
    """Reorder the columns and add a stray one: the same values must come back. A missing name must raise."""
    names = fm.SHORT_NAMES
    grid = pd.DataFrame([["stray", "Sugar", "Date"] + names[:5], [None, 6, "1990-01", 1, 2, 3, 4, 5]])
    out = fm.select_by_header(grid, "Date", names)
    assert out.iloc[0].tolist() == ["1990-01", 1, 2, 3, 4, 5, 6]
    with pytest.raises(ValueError):
        fm.select_by_header(grid.drop(columns=1), "Date", names)          # 'Sugar' removed


@pytest.mark.needs("raw")
def test_totals_equal_the_source_cells(fao):
    """Rule 7: the sum of each column equals the sum of the numbers under that header, read cell by cell."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(fm.WORKBOOK, data_only=True)
    for sheet, cols in (("Indices_Monthly", SIX), ("Indices_Monthly_Real", SIX_REAL)):
        ws = wb[sheet]
        header = {str(c.value).strip(): c.column for c in ws[3] if c.value is not None}
        for col, name in zip(cols, fm.SHEETS[sheet][1]):
            cells = [ws.cell(r, header[name]).value for r in range(4, ws.max_row + 1)]
            numbers = [v for v in cells if isinstance(v, (int, float))]
            assert len(numbers) == len(fao)
            assert fao[col].sum() == pytest.approx(sum(numbers), rel=1e-12)


@pytest.mark.needs("raw")
def test_csv_copy_agrees_within_005(fao):
    """The CSV is rounded, so differences up to 0.05 are expected. It holds the NOMINAL series only."""
    assert (fm.csv_differences(fao, fm.read_ffpi_csv()) <= 0.05).all()


@pytest.mark.needs("raw")
@pytest.mark.parametrize("real", [False, True])
def test_annual_sheet_equals_the_mean_of_the_months(fao, real):
    """Finding: the Annual sheets are plain means of the months, 2026 over its 11 months so far."""
    d = fm.annual_vs_monthly(fao, real=real)
    assert len(d) == 37 and d[SIX].abs().max().max() < 1e-9
    assert d.index[d["n_months"] < 12].tolist() == [2026] and d.loc[2026, "n_months"] == 11


@pytest.mark.parametrize("log", ["data/interim/raw_sha256_session3_before.csv", "data/interim/inventory.csv"])
def test_every_fao_file_is_logged(log):
    with open(ROOT / log, newline="", encoding="utf-8") as f:
        rows = {r["path"]: r for r in csv.DictReader(f)}
    for name in ("ffpi-data-2026-12.xlsx", "food_price_indices_data.csv", "food_price_index_nominal_real.xlsx"):
        assert len(rows[f"data/raw/fao/{name}"]["sha256"]) == 64
