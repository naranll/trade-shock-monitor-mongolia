"""pytest setup. Run from the repo root with:   py -I -m pytest tests -q
-I (isolated mode) ignores the current folder, so the repo root is added here."""
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", message="Workbook contains no default style")
CLEAN = ROOT / "data" / "clean"
TOL = 0.005          # 0.5 %, the reconciliation tolerance of the brief


@pytest.fixture(scope="session")
def total():
    return pd.read_parquet(CLEAN / "trade_total.parquet")


@pytest.fixture(scope="session")
def by_hs():
    return pd.read_parquet(CLEAN / "trade_by_hs.parquet")


@pytest.fixture(scope="session")
def by_partner():
    return pd.read_parquet(CLEAN / "trade_by_partner.parquet")


@pytest.fixture(scope="session")
def hs_partner():
    return pd.read_parquet(CLEAN / "trade_hs_partner.parquet")


@pytest.fixture(scope="session")
def prices():
    return pd.read_parquet(CLEAN / "nso_prices_monthly.parquet")


@pytest.fixture(scope="session")
def nso_trade():
    return pd.read_parquet(CLEAN / "nso_trade_monthly.parquet")


@pytest.fixture(scope="session")
def fx():
    return pd.read_parquet(CLEAN / "fx_monthly.parquet")
