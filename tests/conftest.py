"""pytest setup. Run from the repo root with:   py -I -m pytest tests -q -rs
-I (isolated mode) ignores the current folder, so the repo root is added here.
-rs prints why each test was skipped.

Data is not in Git. A test that needs data SKIPS when that whole data set is absent (a fresh clone), but
FAILS when the set is there and one file is missing, so a half-built pipeline cannot look green.
"""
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

# name -> (folder, file pattern that proves the set is there, how to get it)
DATA_SETS = {
    "raw": ("data/raw", "*", "the source files are not in Git; see README.md, 'How to reproduce'"),
    "clean": ("data/clean", "*.parquet", "run: py -I scripts/s3_build_clean.py"),
    "geo_copy": ("data/interim/geoboundaries", "*", "run: py -I scripts/s3_build_clean.py"),
    "session2_prices": ("data/interim/nso_prices", "*", "run: py -I scripts/s2_nso_price_panel.py"),
}


def is_present(name, root=ROOT):
    """True if the data set holds at least one file. An existing but empty folder counts as absent."""
    folder, pattern, _ = DATA_SETS[name]
    return any(p.is_file() for p in (root / folder).rglob(pattern))


def require(*names):
    """Skip the current test, with the reason, if any of the named data sets is absent."""
    for name in names:
        if not is_present(name):
            folder, _, how = DATA_SETS[name]
            pytest.skip(f"no '{name}' data in {folder}: {how}")


def pytest_configure(config):
    config.addinivalue_line("markers", "needs(*data_sets): skip when a data set is absent (see DATA_SETS)")


def pytest_runtest_setup(item):
    """Apply every @pytest.mark.needs(...) of a test (or of its module) before the test starts."""
    for mark in item.iter_markers("needs"):
        require(*mark.args)


def load_clean(name):
    """One clean table. Skips if nothing was built; raises if other tables exist but this one does not."""
    require("clean")
    return pd.read_parquet(CLEAN / f"{name}.parquet")


@pytest.fixture(scope="session")
def total():
    return load_clean("trade_total")


@pytest.fixture(scope="session")
def by_hs():
    return load_clean("trade_by_hs")


@pytest.fixture(scope="session")
def by_partner():
    return load_clean("trade_by_partner")


@pytest.fixture(scope="session")
def hs_partner():
    return load_clean("trade_hs_partner")


@pytest.fixture(scope="session")
def prices():
    return load_clean("nso_prices_monthly")


@pytest.fixture(scope="session")
def nso_trade():
    return load_clean("nso_trade_monthly")


@pytest.fixture(scope="session")
def fx():
    return load_clean("fx_monthly")


@pytest.fixture(scope="session")
def fao():
    return load_clean("fao_ffpi_monthly")
