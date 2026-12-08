"""The frozen national mutton forecast (models/export.py, scripts/freeze_forecast.py). SYNTHETIC inputs only.

The H5 summary these tests read is the one a synthetic dry run of scripts/run_h5.py writes, so the freeze is tested
end to end without touching data/clean or models/out.
"""
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from models import export as E
from models import features as F
from models import validation as V
from models.regress import baselines as B

ROOT = Path(__file__).resolve().parents[1]
ORIGIN, TARGET = pd.Period("2026-10", "M"), pd.Period("2026-11", "M")


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


H = load("run_h5")
Z = load("freeze_forecast")
CLEAN_GIT = {"commit": "0" * 40, "dirty_files": []}


@pytest.fixture(scope="module")
def dry(tmp_path_factory):
    """A synthetic H5 dry run: its inputs folder and its summary.json stand in for data/clean and models/out/h5."""
    out = tmp_path_factory.mktemp("h5")
    H.main(["--dry-run", "--out", str(out)])
    return {"h5_dir": out, "data_dir": out / "inputs",
            "summary": json.loads((out / "summary.json").read_text(encoding="utf-8")),
            "inputs": {k: pd.read_parquet(out / "inputs" / f) for k, f in H.INPUT_FILES.items()}}


def series(inputs):
    price = F.national_median(inputs["prices"], H.HYPOTHESIS["good"])
    return (price, F.monthly_series(inputs["fx"], "mnt_per_usd"), F.monthly_series(inputs["fao"], "meat"))


def forecasts_of(price, fx, fao, origin=ORIGIN):
    train, new = E.forecast_table(price, fx, fao, origin)
    return E.with_levels(E.forecast_models(train, new), price[pd.Period(origin, "M")])


def freeze_into(dry, out_dir, summary=None, **kw):
    h5_dir = dry["h5_dir"]
    if summary is not None:                       # a changed summary, in its own folder
        h5_dir = out_dir.parent / f"h5_{out_dir.name}"
        h5_dir.mkdir()
        (h5_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return Z.freeze(dry["data_dir"], h5_dir, out_dir, CLEAN_GIT, "test", require_real=False, **kw)


# ---------------------------------------------------------------- the table: same rows as H5, one row after the origin

def test_training_rows_are_exactly_the_h5_table(dry):
    price, fx, fao = series(dry["inputs"])
    train, new = E.forecast_table(price, fx, fao, ORIGIN)
    h5_table, origin = H.build_table(dry["inputs"]["prices"], dry["inputs"]["fx"], dry["inputs"]["fao"])
    pd.testing.assert_frame_equal(train, h5_table)
    assert origin == ORIGIN and len(train) == 60 + 129
    assert list(new.index) == [TARGET] and new["y"].isna().all()


def test_the_target_row_uses_only_months_up_to_the_origin(dry):
    price, fx, fao = series(dry["inputs"])
    _, new = E.forecast_table(price, fx, fao, ORIGIN)
    d_price, d_fx = F.dlog(price), F.dlog(fx[fx.index <= ORIGIN])
    row = new.iloc[0]
    assert row["price_lag1"] == pytest.approx(d_price[ORIGIN])            # last month's change, known at the origin
    for k in F.LAGS:
        assert row[f"fx_lag{k}"] == pytest.approx(d_fx[TARGET - k])        # 2026-09, 2026-08, 2026-05
    assert row["month_11"] == 1.0 and row[F.MONTH_COLUMNS].sum() == 1.0


# ---------------------------------------------------------------- nothing after the origin reaches a forecast

def test_values_after_the_origin_change_nothing(dry):
    price, fx, fao = series(dry["inputs"])
    before = forecasts_of(price, fx, fao)
    late = TARGET
    price2 = pd.concat([price, pd.Series([price.iloc[-1] * 5.0], index=[late])])       # a November price appears
    fx2, fao2 = fx.copy(), fao.copy()
    fx2[fx2.index > ORIGIN] *= 3.0
    fao2[fao2.index > ORIGIN] *= 0.2
    fx2 = pd.concat([fx2, pd.Series([1e6], index=[late + 1])])
    after = forecasts_of(price2, fx2, fao2)
    assert after == before


def test_fx_of_the_origin_month_changes_nothing_but_fx_two_months_back_does(dry):
    """FX enters at lags 2, 3 and 6 only: the October rate is not used for November; September is (a sensitive test)."""
    price, fx, fao = series(dry["inputs"])
    before = forecasts_of(price, fx, fao)["m0"]
    fx_oct = fx.copy()
    fx_oct[ORIGIN] *= 1.5
    assert forecasts_of(price, fx_oct, fao)["m0"] == before
    fx_sep = fx.copy()
    fx_sep[ORIGIN - 1] *= 1.5
    assert forecasts_of(price, fx_sep, fao)["m0"]["point_dlog"] != pytest.approx(before["point_dlog"], abs=1e-12)


def test_fao_values_do_not_move_the_published_forecast(dry):
    """M0 has no FAO column. FAO only decides which rows exist, as in H5."""
    price, fx, fao = series(dry["inputs"])
    before = forecasts_of(price, fx, fao)
    noisy = fao * np.exp(np.random.default_rng(0).normal(0, 0.2, len(fao)))
    assert forecasts_of(price, fx, noisy) == before


def test_an_origin_other_than_the_last_price_month_is_refused(dry):
    price, fx, fao = series(dry["inputs"])
    with pytest.raises(ValueError, match="origin"):
        E.forecast_table(price, fx, fao, ORIGIN + 1)


# ---------------------------------------------------------------- M0: Amendment 2, items 4-6 and 8, recomputed by hand

def test_m0_point_and_interval_are_amendment_2_item_8(dry):
    price, fx, fao = series(dry["inputs"])
    train, new = E.forecast_table(price, fx, fao, ORIGIN)
    out = E.forecast_models(train, new)["m0"]
    X, y = train[F.M0_COLUMNS].to_numpy(float), train["y"].to_numpy(float)
    # inner cross-validation written out: the last three 12-month blocks, each fitted on the rows before it
    n = len(y)
    blocks = [(np.arange(s), np.arange(s, s + 12)) for s in (n - 36, n - 24, n - 12)]
    cv = np.vstack([y[v, None] - V.ridge_predict(V.ridge_fit(X[f], y[f], V.RIDGE_GRID), X[v]) for f, v in blocks])
    mse = (cv ** 2).mean(axis=0)
    best = np.flatnonzero(mse <= mse.min() * (1 + 1e-12))[-1]                 # a tie goes to the larger penalty
    lam, errors = V.RIDGE_GRID[best], cv[:, best]
    point = V.ridge_predict(V.ridge_fit(X, y, lam), new[F.M0_COLUMNS].to_numpy(float))[0, 0]
    assert out["lam"] == lam and out["n_train"] == n == 189
    assert out["point_dlog"] == pytest.approx(point, abs=1e-12)
    assert out["lo80_dlog"] == pytest.approx(point + np.quantile(errors, 0.10), abs=1e-12)
    assert out["hi80_dlog"] == pytest.approx(point + np.quantile(errors, 0.90), abs=1e-12)


def test_m0_is_fitted_on_every_row_up_to_the_origin(dry):
    """Dropping the oldest or the newest (origin) training row must change the forecast."""
    price, fx, fao = series(dry["inputs"])
    train, new = E.forecast_table(price, fx, fao, ORIGIN)
    assert (train.index[0], train.index[-1]) == (pd.Period("2011-02", "M"), ORIGIN)
    full = E.forecast_models(train, new)["m0"]["point_dlog"]
    for short_train in (train.iloc[1:], train.iloc[:-1]):
        short = V.forecast_one(short_train, new, V.ridge_forecaster(F.M0_COLUMNS))["pred"]
        assert full != pytest.approx(short, abs=1e-12)


# ---------------------------------------------------------------- the baselines: Amendment 2, items 1-3, by hand

def test_baselines_match_their_registered_definitions(dry):
    price, fx, fao = series(dry["inputs"])
    train, new = E.forecast_table(price, fx, fao, ORIGIN)
    out = E.forecast_models(train, new)
    y = train["y"]
    inner = y.iloc[-36:].to_numpy()

    lv = out["last_value"]                                                    # item 1: no change
    assert lv["point_dlog"] == 0.0
    assert (lv["lo80_dlog"], lv["hi80_dlog"]) == pytest.approx(tuple(np.quantile(inner, [0.1, 0.9])))

    sn = out["seasonal_naive"]                                                # item 2: 2025-11's change
    assert sn["point_dlog"] == y[TARGET - 12]
    sn_err = inner - y.iloc[-36 - 12:-12].to_numpy()
    assert (sn["lo80_dlog"] - sn["point_dlog"], sn["hi80_dlog"] - sn["point_dlog"]) == \
        pytest.approx(tuple(np.quantile(sn_err, [0.1, 0.9])))

    ar = out["ar1"]                                                           # item 3: OLS with intercept, all rows
    slope, intercept = np.polyfit(train["price_lag1"], y, 1)
    assert ar["point_dlog"] == pytest.approx(intercept + slope * y[ORIGIN], abs=1e-12)
    x = train["price_lag1"].to_numpy()
    n = len(y)
    ar_err = []
    for s in (n - 36, n - 24, n - 12):                                        # Amendment 4, item 21
        b, a = np.polyfit(x[:s], y.to_numpy()[:s], 1)
        ar_err.append(y.to_numpy()[s:s + 12] - (a + b * x[s:s + 12]))
    q = np.quantile(np.concatenate(ar_err), [0.1, 0.9])
    assert (ar["lo80_dlog"], ar["hi80_dlog"]) == pytest.approx(tuple(ar["point_dlog"] + q), abs=1e-10)


def test_levels_are_the_origin_price_times_exp_of_the_change(dry):
    price, fx, fao = series(dry["inputs"])
    for name, f in forecasts_of(price, fx, fao).items():
        for k in ("point", "lo80", "hi80"):
            assert f[f"{k}_mnt"] == pytest.approx(price[ORIGIN] * math.exp(f[f"{k}_dlog"]), rel=1e-12), (name, k)


def test_m1_is_never_forecast_or_published(dry):
    price, fx, fao = series(dry["inputs"])
    assert set(forecasts_of(price, fx, fao)) == {"m0", *B.BASELINES}
    assert "m1" not in E.PUBLISHABLE


# ---------------------------------------------------------------- the H5 status is read, not written in

def test_status_and_published_model_come_from_the_h5_summary(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["h5"]["outcome"], s["h5"]["skill"] = "below_zero", -0.123
    s["check_2_2"]["models"]["m0"]["useful"] = False
    s["check_2_2"]["best_baseline"] = "ar1"
    frozen = freeze_into(dry, tmp_path / "a", summary=s)
    assert frozen["h5_status"]["outcome"] == "below_zero" and frozen["h5_status"]["skill"] == -0.123
    assert frozen["published_model"]["name"] == "ar1"
    assert frozen["h5_status"]["summary_sha256"] == E.sha256_text(json.dumps(s))


def test_with_m0_useful_the_published_model_is_m0(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["check_2_2"]["models"]["m0"]["useful"] = True
    frozen = freeze_into(dry, tmp_path / "a", summary=s)
    assert frozen["published_model"]["name"] == "m0"
    assert frozen["h5_status"]["outcome"] == dry["summary"]["h5"]["outcome"]
    assert frozen["h5_status"]["check_2_2"]["m0"]["useful"] is True


def test_the_unchanged_synthetic_summary_gives_its_own_answer(dry, tmp_path):
    """Whatever the synthetic run found is what the frozen file says, in both directions."""
    u = dry["summary"]["check_2_2"]
    frozen = freeze_into(dry, tmp_path / "a")
    expected = "m0" if u["models"]["m0"]["useful"] else u["best_baseline"]
    assert frozen["published_model"]["name"] == expected


def test_a_coverage_failure_of_the_published_model_is_refused(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["check_2_2"]["models"]["m0"]["useful"] = True
    s["check_2_1"]["m0"]["passes"] = False
    with pytest.raises(E.Refused, match="coverage"):
        freeze_into(dry, tmp_path / "a", summary=s)


def test_m1_named_as_best_baseline_is_refused(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["check_2_2"]["models"]["m0"]["useful"] = False
    s["check_2_2"]["best_baseline"] = "m1"
    with pytest.raises(E.Refused, match="m1"):
        freeze_into(dry, tmp_path / "a", summary=s)


def test_a_published_baseline_that_failed_coverage_is_refused(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["check_2_2"]["models"]["m0"]["useful"] = False
    s["check_2_2"]["best_baseline"] = "seasonal_naive"
    s["check_2_1"]["seasonal_naive"]["passes"] = False
    with pytest.raises(E.Refused, match="coverage"):
        freeze_into(dry, tmp_path / "a", summary=s)


def test_a_summary_from_a_dry_run_is_refused_for_the_real_freeze(dry, tmp_path):
    with pytest.raises(E.Refused, match="real"):
        Z.freeze(dry["data_dir"], dry["h5_dir"], tmp_path / "a", CLEAN_GIT, "test", require_real=True)


# ---------------------------------------------------------------- data and code are the ones H5 evaluated

def test_data_other_than_the_h5_vintage_is_refused(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["data_vintage"]["fx"]["sha256"] = "f" * 64
    with pytest.raises(E.Refused, match="vintage"):
        freeze_into(dry, tmp_path / "a", summary=s)


def test_code_other_than_the_h5_code_is_refused(dry, tmp_path):
    s = json.loads(json.dumps(dry["summary"]))
    s["code_sha256"]["models/validation.py"] = "e" * 64
    with pytest.raises(E.Refused, match="code"):
        freeze_into(dry, tmp_path / "a", summary=s)


def test_a_prices_file_that_already_holds_the_target_month_is_refused(dry, tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    for name, file in H.INPUT_FILES.items():
        dry["inputs"][name].to_parquet(data / file, index=False)
    p = dry["inputs"]["prices"]
    late = p[p["month"] == str(ORIGIN)].assign(month=str(TARGET))
    pd.concat([p, late]).to_parquet(data / H.INPUT_FILES["prices"], index=False)
    with pytest.raises(E.Refused, match="target month"):
        Z.freeze(data, dry["h5_dir"], tmp_path / "a", CLEAN_GIT, "test", require_real=False)


# ---------------------------------------------------------------- a frozen file is never overwritten

def test_a_second_freeze_refuses_and_leaves_the_file_unchanged(dry, tmp_path):
    out = tmp_path / "forecasts"
    freeze_into(dry, out)
    path = out / "mutton_national_2026-11.json"
    first = path.read_bytes()
    with pytest.raises(E.Refused, match="already exists"):
        freeze_into(dry, out)
    assert path.read_bytes() == first


def test_the_write_itself_cannot_overwrite(tmp_path):
    """Even if the early check were skipped, the write opens the file in exclusive mode."""
    path = tmp_path / "f.json"
    path.write_text("frozen", encoding="utf-8")
    with pytest.raises(E.Refused, match="already exists"):
        E.write_frozen(path, {"a": 1})
    assert path.read_text(encoding="utf-8") == "frozen"


def test_a_successful_write_leaves_only_the_frozen_file(tmp_path):
    E.write_frozen(tmp_path / "f.json", {"a": 1})
    assert [p.name for p in tmp_path.iterdir()] == ["f.json"]
    assert json.loads((tmp_path / "f.json").read_text(encoding="utf-8")) == {"a": 1}


def test_main_refuses_a_target_file_already_in_git_history(dry, tmp_path, monkeypatch):
    """Deleting a frozen file and running again must not make a new freeze."""
    monkeypatch.setattr(Z.H, "git_state", lambda: CLEAN_GIT)
    monkeypatch.setattr(Z, "OUT_DIR", tmp_path / "forecasts")
    monkeypatch.setattr(Z, "in_git_history", lambda path: True)
    with pytest.raises(SystemExit, match="Git history"):
        Z.main([])
    assert not (tmp_path / "forecasts").exists()


def test_in_git_history_sees_a_tracked_file_and_not_a_new_one():
    assert Z.in_git_history(ROOT / "docs" / "preregistrations.md") is True
    assert Z.in_git_history(ROOT / "models" / "out" / "forecasts" / "never_frozen_1999-01.json") is False


def test_main_refuses_a_dirty_tree_before_writing(dry, tmp_path, monkeypatch):
    monkeypatch.setattr(Z.H, "git_state", lambda: {"commit": "0" * 40, "dirty_files": [" M models/export.py"]})
    monkeypatch.setattr(Z, "OUT_DIR", tmp_path / "forecasts")
    with pytest.raises(SystemExit, match="not clean"):
        Z.main([])
    assert not (tmp_path / "forecasts").exists()


def test_preview_writes_nothing(dry, tmp_path):
    out = tmp_path / "forecasts"
    frozen = freeze_into(dry, out, preview=True)
    assert not out.exists() and frozen["preview"] is True


# ---------------------------------------------------------------- the frozen file

def test_the_frozen_file_has_every_field_and_no_nan(dry, tmp_path):
    out = tmp_path / "forecasts"
    freeze_into(dry, out)
    f = json.loads((out / "mutton_national_2026-11.json").read_text(encoding="utf-8"))
    for key in ("origin", "target_month", "data_through", "latest_month_used", "origin_price_mnt", "forecasts",
                "published_model", "h5_status", "run", "data_vintage", "code_sha256", "preview"):
        assert key in f, key
    assert (f["origin"], f["target_month"], f["data_through"]) == ("2026-10", "2026-11", "2026-10")
    assert f["latest_month_used"] == {"price": "2026-10", "fx": "2026-09", "fao": None}
    assert set(f["forecasts"]) == {"m0", *B.BASELINES} and f["preview"] is False
    assert f["run"]["commit"] == CLEAN_GIT["commit"] and f["run"]["generated_at"]
    json.dumps(f, allow_nan=False)                                            # raises on NaN or infinity


# ---------------------------------------------------------------- scoring against an actual (not run on real data)

def frozen_toy():
    return {"target_month": "2026-11", "origin_price_mnt": 10000.0,
            "forecasts": {"m0": {"point_dlog": 0.01, "lo80_dlog": -0.02, "hi80_dlog": 0.03,
                                 "point_mnt": 10000.0 * math.exp(0.01)},
                          "last_value": {"point_dlog": 0.0, "lo80_dlog": 0.05, "hi80_dlog": 0.08,
                                         "point_mnt": 10000.0}}}


def test_score_gives_absolute_errors_and_hits_by_hand():
    actual = 10000.0 * math.exp(0.025)
    s = E.score_frozen(frozen_toy(), actual, "2026-11")
    assert s["actual_dlog"] == pytest.approx(0.025)
    assert s["models"]["m0"]["abs_error_dlog"] == pytest.approx(0.015)
    assert s["models"]["m0"]["abs_error_mnt"] == pytest.approx(actual - 10000.0 * math.exp(0.01))
    assert s["models"]["m0"]["hit80"] is True
    assert s["models"]["last_value"]["hit80"] is False                       # 0.025 is below 0.05
    assert s["models"]["last_value"]["abs_error_mnt"] == pytest.approx(actual - 10000.0)


def test_score_boundary_counts_as_a_hit_like_check_2_1():
    s = E.score_frozen(frozen_toy(), 10000.0 * math.exp(0.05), "2026-11")
    assert s["models"]["last_value"]["hit80"] is True


def test_score_refuses_the_wrong_month_or_a_bad_price():
    with pytest.raises(ValueError, match="month"):
        E.score_frozen(frozen_toy(), 10100.0, "2026-12")
    for bad in (0.0, -5.0, float("nan")):
        with pytest.raises(ValueError, match="price"):
            E.score_frozen(frozen_toy(), bad, "2026-11")
