"""scripts/count_h1_h4_samples.py on SYNTHETIC inputs only. No test here reads data/clean."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from models import features as F
from models import validation as V

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("count_h1_h4", ROOT / "scripts" / "count_h1_h4_samples.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

PRICE = 7777777.25                                   # a marker: it must never be loaded or printed
H1, H2, H3, H4 = (g[2] for g in C.GOODS)


def months(first, last="2026-10"):
    return [str(m) for m in pd.period_range(first, last, freq="M")]


def panel(good, first="2010-12", drop=()):
    """22 units in every month, minus the (month, unit) pairs in `drop`."""
    rows = [(m, f"unit{u:02d}", good, PRICE) for m in months(first) for u in range(22) if (m, u) not in drop]
    return pd.DataFrame(rows, columns=["month", "aimag", "good", "price_mnt"])


def write(folder, prices):
    fx = pd.DataFrame({"month": months("2010-01", "2026-11")})
    fx["mnt_per_usd"] = 1000.0 + np.arange(len(fx))
    fao = pd.DataFrame({"month": months("1990-01", "2026-11")})
    for column in ("cereals", "sugar", "oils", "dairy", "meat"):
        fao[column] = 50.0 + np.arange(len(fao))
    vintage = {}
    for name, file, table in (("prices", "nso_prices_monthly.parquet", prices), ("fx", "fx_monthly.parquet", fx),
                              ("fao", "fao_ffpi_monthly.parquet", fao)):
        table.to_parquet(folder / file)
        vintage[name] = {"file": file, "sha256": hashlib.sha256((folder / file).read_bytes()).hexdigest()}
    summary = folder / "summary.json"
    summary.write_text(json.dumps({"data_vintage": vintage}), encoding="utf-8")
    return summary


def default_prices():
    return pd.concat([panel(C.MUTTON[0]), panel(H1), panel(H2, drop={("2015-06", 3)}),
                      panel(H3, drop={("2016-08", 0)}), panel(H4, drop={("2016-09", 0)})], ignore_index=True)


def counted(good, prices):
    fx_s = pd.Series(1.0, index=pd.period_range("2010-01", "2026-10", freq="M"))
    return C.count_good(prices[["month", "aimag", "good"]], good, fx_s, fx_s)


def test_full_panel_and_gaps():
    prices = default_prices()
    full = counted(H1, prices)
    assert (full["panel_months"], full["n_short"], full["first_row"], full["window_last"], full["n_test"]) == (
        191, 0, "2011-02", "2016-01", 129)
    gap = counted(H2, prices)
    assert gap["short"] == {"2015-06": 21} and gap["run_first"] == "2015-07"
    assert (gap["first_row"], gap["window_last"], gap["first_test"], gap["n_test"]) == (
        "2015-09", "2020-08", "2020-09", 74)


def test_sixty_test_months_is_the_boundary():
    prices = default_prices()
    at, below = counted(H3, prices), counted(H4, prices)
    assert at["n_test"] == 60 and at["testable"]
    assert below["n_test"] == 59 and not below["testable"]
    assert "not testable with this panel" in C.table_row("H4", below)


def test_a_missing_month_and_a_gap_at_the_origin():
    prices = panel(H1, drop={("2012-03", u) for u in range(22)})
    c = counted(H1, prices)
    assert c["panel_months"] == 190 and c["short"] == {"2012-03": 0} and c["run_first"] == "2012-04"
    c = counted(H1, panel(H1, drop={("2026-10", 0)}))
    assert c["run_months"] == 0 and c["n_test"] == 0 and not c["testable"]
    assert "the origin among them" in C.table_row("H1", c)


def test_rows_match_the_design_matrix_on_varying_series():
    """The dummy-series shortcut gives the same rows as real-looking series would."""
    rng = np.random.default_rng(1)
    index = [pd.period_range(a, "2026-10", freq="M") for a in ("2015-07", "2010-01", "1990-01")]
    series = [pd.Series(np.exp(rng.normal(0, 0.05, len(i)).cumsum()), index=i) for i in index]
    table = F.design_matrix(*series)
    c = counted(H2, default_prices())
    assert (c["n_rows"], c["first_row"], c["first_test"]) == (
        len(table), str(table.index[0]), str(table.index[V.INITIAL_WINDOW]))


def test_report_never_loads_or_prints_a_price(tmp_path, monkeypatch):
    summary = write(tmp_path, default_prices())
    asked, real_read = {}, pd.read_parquet

    def spy(path, *args, **kwargs):
        asked[Path(path).name] = kwargs.get("columns")
        return real_read(path, *args, **kwargs)

    monkeypatch.setattr(pd, "read_parquet", spy)
    text = C.report(tmp_path, summary)
    assert asked["nso_prices_monthly.parquet"] == ["month", "aimag", "good"]
    assert "7777777" not in text
    assert "| H1 | 191 (2010-12 to 2026-10) | yes | 2011-02 | 2011-02 to 2016-01 | 129 (2016-02 to 2026-10) |" in text


def test_refuses_other_data_and_a_failed_self_check(tmp_path):
    summary = write(tmp_path, default_prices())
    default_prices().iloc[:-1].to_parquet(tmp_path / "nso_prices_monthly.parquet")
    with pytest.raises(ValueError, match="not the file the H5 run used"):
        C.report(tmp_path, summary)
    short_mutton = pd.concat([panel(C.MUTTON[0], first="2011-06"), panel(H1)], ignore_index=True)
    summary = write(tmp_path, short_mutton)
    with pytest.raises(ValueError, match="self-check failed"):
        C.report(tmp_path, summary)
