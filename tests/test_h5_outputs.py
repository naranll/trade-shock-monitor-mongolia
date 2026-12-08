"""The H5 run (scripts/run_h5.py) on SYNTHETIC inputs only. No test here reads data/clean.

The real-data code path is exercised by pointing --data-dir at synthetic parquet files written to a temporary folder.
"""
import builtins
import hashlib
import importlib.util
import io
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from models import features as F
from models import power as P
from models import validation as V
from models.regress import baselines as B

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["m0", "m1", "seasonal_naive", "last_value", "ar1"]


def load_script():
    spec = importlib.util.spec_from_file_location("run_h5", ROOT / "scripts" / "run_h5.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


H = load_script()


@pytest.fixture(scope="module")
def dry(tmp_path_factory):
    """One synthetic dry run through main(): inputs, predictions, summary."""
    out = tmp_path_factory.mktemp("dry")
    H.main(["--dry-run", "--out", str(out)])
    return {"out": out, "summary": json.loads((out / "summary.json").read_text(encoding="utf-8")),
            "pred": pd.read_csv(out / "predictions.csv"),
            "inputs": {k: pd.read_parquet(out / "inputs" / f) for k, f in H.INPUT_FILES.items()}}


def errors_of(pred, model):
    rows = pred[pred["model"] == model].sort_values("target")
    return (rows["actual"] - rows["pred"]).to_numpy()


# ---------------------------------------------------------------- what is registered

def test_the_registered_settings():
    assert H.HYPOTHESIS == {"id": "H5", "good": "Хонины мах, ястай, кг", "fao_column": "meat",
                            "fx_column": "mnt_per_usd", "role": "control"}
    assert H.REGISTERED_SAMPLE == {"first_row": "2011-02", "first_test": "2016-02", "last": "2026-10", "n_test": 129}
    assert H.COVERAGE_FLOOR == 0.60 and H.USEFUL_LEVEL == 0.95
    assert H.INPUT_FILES == {"prices": "nso_prices_monthly.parquet", "fx": "fx_monthly.parquet",
                             "fao": "fao_ffpi_monthly.parquet"}
    assert H.DATA_DIR == ROOT / "data" / "clean" and H.OUT == ROOT / "models" / "out" / "h5"


# ---------------------------------------------------------------- the sample and the origin (section 0)

def test_the_dry_run_has_the_registered_sample(dry):
    s = dry["summary"]
    assert s["sample"] == {"first_row": "2011-02", "first_test": "2016-02", "last": "2026-10", "n_test": 129,
                           "origin": "2026-10"}
    for m in MODELS:
        months = dry["pred"].loc[dry["pred"]["model"] == m, "target"]
        assert (len(months), months.min(), months.max()) == (129, "2016-02", "2026-10")


def test_a_sample_other_than_the_registered_one_is_refused(dry):
    inputs = dry["inputs"]
    short = inputs["prices"][inputs["prices"]["month"] < "2026-10"]
    with pytest.raises(ValueError, match="registered sample"):
        H.build_table(short, inputs["fx"], inputs["fao"])


def test_the_target_is_the_median_of_all_22_units(dry):
    inputs = dry["inputs"]
    table, _ = H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])
    rows = inputs["prices"][inputs["prices"]["good"] == H.HYPOTHESIS["good"]]
    median = rows.groupby("month")["price_mnt"].median()
    assert inputs["prices"]["aimag"].nunique() == 22
    assert table.loc[pd.Period("2020-05", "M"), "y"] == pytest.approx(np.log(median["2020-05"] / median["2020-04"]))
    one_missing = inputs["prices"].drop(index=inputs["prices"].index[0])
    with pytest.raises(ValueError, match="22 units"):
        H.build_table(one_missing, inputs["fx"], inputs["fao"])


def test_fx_and_fao_months_after_the_origin_are_not_used(dry):
    """The synthetic FX and FAO files run one month past the origin, like the real ones; changing it changes nothing."""
    inputs = dry["inputs"]
    assert inputs["fao"]["month"].max() == "2026-11" and inputs["fx"]["month"].max() == "2026-11"
    table, origin = H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])
    fx, fao = inputs["fx"].copy(), inputs["fao"].copy()
    fx.loc[fx["month"] > "2026-10", "mnt_per_usd"] *= 50
    fao.loc[fao["month"] > "2026-10", "meat"] *= 50
    pd.testing.assert_frame_equal(table, H.build_table(inputs["prices"], fx, fao)[0])
    assert str(origin) == "2026-10"


def test_no_fx_or_fao_value_later_than_two_months_before_the_target_is_used(dry):
    """Change prices from T on and FX, FAO from T-1 on: no forecast of any model up to T may move."""
    inputs = dry["inputs"]
    T = "2019-03"
    prices, fx, fao = (inputs[k].copy() for k in ("prices", "fx", "fao"))
    prices.loc[prices["month"] >= T, "price_mnt"] *= 2
    fx.loc[fx["month"] >= "2019-02", "mnt_per_usd"] *= 3
    fao.loc[fao["month"] >= "2019-02", "meat"] *= 4
    before = H.evaluate(H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])[0])[0]
    after = H.evaluate(H.build_table(prices, fx, fao)[0])[0]
    keep = before["target"] <= T
    cols = ["model", "target", "pred", "lo80", "hi80", "lam", "n_train"]
    pd.testing.assert_frame_equal(before.loc[keep, cols].reset_index(drop=True),
                                  after.loc[after["target"] <= T, cols].reset_index(drop=True))
    assert (before.loc[before["target"] == T, "actual"].to_numpy() != after.loc[after["target"] == T, "actual"].to_numpy()).all()


# ---------------------------------------------------------------- the saved summary equals a recomputation

def test_h5_skill_and_interval_recomputed_from_the_saved_predictions(dry):
    s, pred = dry["summary"], dry["pred"]
    e0, e1 = errors_of(pred, "m0"), errors_of(pred, "m1")
    ci = V.block_bootstrap_skill(e1, e0, 0.95, block=6, n_boot=5000, seed=20261208)
    h5 = s["h5"]
    assert h5["skill"] == pytest.approx(1 - np.mean(e1 ** 2) / np.mean(e0 ** 2), abs=1e-12)
    assert (h5["lo95"], h5["hi95"]) == pytest.approx((ci["lo"], ci["hi"]), abs=1e-12)
    assert h5["outcome"] == V.control_outcome(ci["lo"], ci["hi"]) and h5["n_test"] == 129
    assert h5["level"] == 0.95 and h5["bootstrap"] == {"block": 6, "n_boot": 5000, "seed": 20261208}


def test_m0_and_m1_are_exactly_the_forecasts_the_power_simulation_scored(dry):
    inputs = dry["inputs"]
    table, _ = H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])
    pair = P.score_pair(table, return_forecasts=True)
    for m in ("m0", "m1"):
        saved = dry["pred"][dry["pred"]["model"] == m].sort_values("target")
        assert np.allclose(saved["pred"], pair["forecasts"][m]["pred"], rtol=0, atol=1e-15)
    assert dry["summary"]["h5"]["skill"] == pytest.approx(pair["skill"], abs=1e-15)


def test_best_baseline_and_usefulness_recomputed_from_the_saved_predictions(dry):
    s, pred = dry["summary"], dry["pred"]
    mse = {b: float(np.mean(errors_of(pred, b) ** 2)) for b in ("seasonal_naive", "last_value", "ar1")}
    best = min(("seasonal_naive", "last_value", "ar1"), key=lambda b: mse[b])
    assert s["check_2_2"]["best_baseline"] == best
    for m in ("m0", "m1"):
        ci = V.block_bootstrap_skill(errors_of(pred, m), errors_of(pred, best), 0.95, block=6, n_boot=5000,
                                     seed=20261208)
        got = s["check_2_2"]["models"][m]
        assert (got["skill"], got["lo"], got["hi"]) == pytest.approx((ci["skill"], ci["lo"], ci["hi"]), abs=1e-12)
        assert got["useful"] == bool(ci["lo"] > 0)


def test_coverage_and_width_recomputed_from_the_saved_predictions(dry):
    s, pred = dry["summary"], dry["pred"]
    for m in MODELS:
        rows = pred[pred["model"] == m]
        inside = ((rows["actual"] >= rows["lo80"]) & (rows["actual"] <= rows["hi80"])).mean()
        got = s["check_2_1"][m]
        assert got["coverage"] == pytest.approx(inside, abs=1e-12)
        assert got["mean_width"] == pytest.approx((rows["hi80"] - rows["lo80"]).mean(), abs=1e-12)
        assert got["passes"] == bool(inside >= 0.60) and got["n_months"] == 129


def test_coverage_of_exactly_60_percent_passes():
    """Check 2.1 with Amendment 4, item 22: pooled coverage >= 0.60 passes, so exactly 0.60 passes."""
    months = [str(m) for m in pd.period_range("2016-02", periods=10, freq="M")]
    actual = np.linspace(-0.05, 0.05, 10)
    rows = []
    for k, m in enumerate(MODELS):
        inside = 6 if m != "ar1" else 5                                 # 6 of 10 = 0.60 exactly; ar1 gets 5 of 10
        half = np.where(np.arange(10) < inside, 1.0, -1.0)             # +1: interval holds the outcome; -1: it misses
        pred = actual + 0.001 * (k + 1)
        rows.append(pd.DataFrame({"model": m, "target": months, "actual": actual, "pred": pred,
                                  "lo80": np.where(half > 0, actual - 0.01, actual + 0.01),
                                  "hi80": np.where(half > 0, actual + 0.01, actual + 0.02),
                                  "lam": np.nan, "n_train": 60}))
    summary = H.summarize(pd.concat(rows, ignore_index=True), H.power_ranges())
    cov = summary["check_2_1"]
    assert cov["m0"]["coverage"] == 0.6 and cov["m0"]["passes"] is True
    assert all(cov[m]["passes"] for m in MODELS if m != "ar1")
    assert cov["ar1"]["coverage"] == 0.5 and cov["ar1"]["passes"] is False
    coverage_actions = [a for a in summary["actions"] if a.startswith("Interval coverage")]
    assert coverage_actions == [H.FAILURE_TABLE["coverage"] + " (model ar1)"]


def test_every_model_has_mse_and_mae_from_the_same_months(dry):
    s, pred = dry["summary"], dry["pred"]
    for m in MODELS:
        e = errors_of(pred, m)
        assert s["models"][m]["mse"] == pytest.approx(np.mean(e ** 2), abs=1e-15)
        assert s["models"][m]["mae"] == pytest.approx(np.mean(np.abs(e)), abs=1e-15)
    targets = {m: tuple(pred.loc[pred["model"] == m, "target"]) for m in MODELS}
    assert len(set(targets.values())) == 1


# ---------------------------------------------------------------- the registered wording (Amendments 2 and 3)

def test_amendment_3_ranges_come_from_the_power_results():
    r = H.power_ranges(ROOT / "models" / "out" / "power" / "pass_rates.csv")
    assert r == {"below_zero_at_effect_0": "3.7% to 12.6%", "includes_zero_at_effect_10": "46% to 68%"}


@pytest.mark.parametrize("outcome, phrase", [
    ("includes_zero", "does not rule out an effect of that size"),
    ("below_zero", "control rule not met, M1 worse than M0"),
    ("above_zero", "shared trend or seasonality leakage")])
def test_each_control_outcome_gets_its_registered_reading(outcome, phrase):
    text = H.control_reading(outcome, H.power_ranges(ROOT / "models" / "out" / "power" / "pass_rates.csv"))
    assert phrase in text
    if outcome == "below_zero":
        assert "3.7% to 12.6%" in text and "Do not trigger the leakage rule" in text


# ---------------------------------------------------------------- the gate: approval flag, clean tree, run once

def guard_data(monkeypatch):
    real_open = builtins.open

    def guarded(file, *args, **kwargs):
        if "clean" in Path(str(file)).parts:
            raise AssertionError(f"opened {file}")
        return real_open(file, *args, **kwargs)

    def refuse(*args, **kwargs):
        raise AssertionError("a pandas reader was called")

    monkeypatch.setattr(builtins, "open", guarded)
    monkeypatch.setattr(io, "open", guarded)
    monkeypatch.setattr(pd, "read_parquet", refuse)


@pytest.fixture
def real_paths(monkeypatch, tmp_path):
    """Point the real run's fixed paths at a temporary folder, with the gate's checks set to pass."""
    monkeypatch.setattr(H, "OUT", tmp_path / "out")
    monkeypatch.setattr(H, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(H, "git_state", lambda: {"commit": "f" * 40, "dirty_files": []})
    monkeypatch.setattr(H, "USEFUL_LEVEL_SOURCE", "Amendment 3")      # any text present in preregistrations.md
    return tmp_path


def test_the_real_run_refuses_without_the_approval_flag_and_reads_nothing(monkeypatch, real_paths):
    guard_data(monkeypatch)
    with pytest.raises(SystemExit, match="approve"):
        H.main([])


def test_the_real_run_refuses_until_the_check_2_2_level_is_registered(monkeypatch, real_paths):
    guard_data(monkeypatch)
    for source in (None, "Amendment 99 (not in the file)"):
        monkeypatch.setattr(H, "USEFUL_LEVEL_SOURCE", source)
        with pytest.raises(SystemExit, match="2.2"):
            H.main(["--approve-real-run"])


def test_the_real_run_refuses_on_a_dirty_tree_and_reads_nothing(monkeypatch, real_paths):
    guard_data(monkeypatch)
    monkeypatch.setattr(H, "git_state", lambda: {"commit": "a" * 40, "dirty_files": [" M models/power.py"]})
    with pytest.raises(SystemExit, match="clean"):
        H.main(["--approve-real-run"])


def test_the_real_run_refuses_when_git_cannot_be_read(monkeypatch, real_paths):
    guard_data(monkeypatch)

    def broken():
        raise RuntimeError("git rev-parse HEAD failed")

    monkeypatch.setattr(H, "git_state", broken)
    with pytest.raises(SystemExit, match="Git"):
        H.main(["--approve-real-run"])


def test_git_state_fails_closed_outside_a_repository(monkeypatch, tmp_path):
    monkeypatch.setattr(H, "ROOT", tmp_path)                           # not a Git repository
    with pytest.raises(RuntimeError, match="git"):
        H.git_state()


def test_the_real_run_refuses_if_the_frozen_code_changed(monkeypatch, real_paths):
    guard_data(monkeypatch)
    config = json.loads(H.POWER_CONFIG.read_text(encoding="utf-8"))
    config["settings"]["code_sha256"]["models/validation.py"] = "0" * 64
    fake = real_paths / "power_config.json"
    fake.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setattr(H, "POWER_CONFIG", fake)
    assert H.frozen_check()["models/validation.py"] == "different"
    with pytest.raises(SystemExit, match="frozen"):
        H.main(["--approve-real-run"])


def test_the_real_run_runs_once(monkeypatch, real_paths):
    guard_data(monkeypatch)
    H.OUT.mkdir()                                                      # any folder there, even an empty one
    with pytest.raises(SystemExit, match="already"):
        H.main(["--approve-real-run"])
    H.OUT.rmdir()
    (H.OUT.parent / (H.OUT.name + ".partial")).mkdir()                 # a real run that crashed half way
    with pytest.raises(SystemExit, match="did not finish"):
        H.main(["--approve-real-run"])


def test_the_real_run_takes_no_other_paths(monkeypatch, real_paths):
    guard_data(monkeypatch)
    with pytest.raises(SystemExit):
        H.main(["--approve-real-run", "--out", str(real_paths / "elsewhere")])
    with pytest.raises(SystemExit):
        H.main(["--approve-real-run", "--data-dir", str(real_paths)])


def test_a_dry_run_cannot_write_into_models_out():
    target = ROOT / "models" / "out" / "_dry_run_guard_test"            # never models/out/h5, even if the guard broke
    try:
        with pytest.raises(SystemExit, match="models/out"):
            H.main(["--dry-run", "--out", str(target)])
    finally:
        for p in (target, target.parent / (target.name + ".partial")):
            if p.exists():
                import shutil
                shutil.rmtree(p)
    assert not target.exists()


def test_the_real_path_on_synthetic_files_records_commit_code_and_data(real_paths):
    """Same code path as the real run, with its fixed paths pointed at synthetic parquet files."""
    H.write_inputs(H.synthetic_inputs(), H.DATA_DIR)
    H.main(["--approve-real-run"])
    s = json.loads((H.OUT / "summary.json").read_text(encoding="utf-8"))
    assert s["run"]["kind"] == "real" and s["run"]["git"]["commit"] == "f" * 40
    assert not (H.OUT.parent / (H.OUT.name + ".partial")).exists()
    for name, f in H.INPUT_FILES.items():
        assert s["data_vintage"][name]["sha256"] == hashlib.sha256((H.DATA_DIR / f).read_bytes()).hexdigest()
    for name, h in s["code_sha256"].items():
        assert h == hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    assert {"models/regress/baselines.py", "scripts/run_h5.py", "models/power.py"} <= set(s["code_sha256"])
    assert s["check_2_2"]["level_source"] == "Amendment 3"


def test_the_dry_run_records_the_real_commit_and_is_labelled_synthetic(dry):
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    run = dry["summary"]["run"]
    assert run["kind"] == "synthetic dry run" and run["git"]["commit"] == head
    assert "SYNTHETIC" in (dry["out"] / "report.md").read_text(encoding="utf-8")


def test_the_dry_run_reads_nothing_under_data_clean(monkeypatch, tmp_path):
    real_open = builtins.open

    def guarded(file, *args, **kwargs):
        if "clean" in Path(str(file)).resolve().parts:
            raise AssertionError(f"opened {file}")
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded)
    monkeypatch.setattr(io, "open", guarded)
    H.main(["--dry-run", "--out", str(tmp_path)])


# ---------------------------------------------------------------- Amendment 3, item 18: hashes and line endings

def test_hash_comparison_ignores_only_line_endings_in_both_directions(tmp_path):
    crlf_bytes, lf_bytes = b"x = 1\r\ny = 2\r\n", b"x = 1\ny = 2\n"
    crlf, lf = hashlib.sha256(crlf_bytes).hexdigest(), hashlib.sha256(lf_bytes).hexdigest()
    f = tmp_path / "a.py"
    f.write_bytes(crlf_bytes)
    assert H.compare_hash(f, crlf) == "equal"
    assert H.compare_hash(f, lf) == "equal after line-ending conversion"         # recorded LF, file now CRLF
    f.write_bytes(lf_bytes)
    assert H.compare_hash(f, crlf) == "equal after line-ending conversion"       # recorded CRLF, file now LF
    assert H.compare_hash(f, hashlib.sha256(b"x = 2\n").hexdigest()) == "different"


def test_the_summary_compares_the_frozen_files_with_the_power_simulation(dry):
    checks = dry["summary"]["frozen_code_vs_power_simulation"]
    assert set(checks) == {"models/power.py", "models/validation.py", "models/features.py"}
    assert all(v in ("equal", "equal after line-ending conversion") for v in checks.values())


def test_each_baseline_in_the_run_is_the_registered_function(dry):
    """Recompute every baseline's forecasts with the named function; a swapped mapping would fail here."""
    inputs = dry["inputs"]
    table, _ = H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])
    for name, fn in (("seasonal_naive", B.seasonal_naive), ("last_value", B.last_value), ("ar1", B.ar1)):
        saved = dry["pred"][dry["pred"]["model"] == name].sort_values("target")
        again = V.walk_forward(table, fn)
        assert np.allclose(saved["pred"], again["pred"], rtol=0, atol=1e-15), name
        assert np.allclose(saved["lo80"], again["lo80"], rtol=0, atol=1e-15), name
