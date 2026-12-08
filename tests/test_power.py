"""The power simulation (docs/notes/power_sim_spec.md). Synthetic series only: no test here reads data/clean."""
import builtins
import io
import inspect
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from models import features as F
from models import power as P
from models import validation as V

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "models" / "power.py", ROOT / "scripts" / "run_power_sim.py"]


def table_of(levels):
    return F.design_matrix(levels["price"], levels["fx"], levels["fao"])


# ---------------------------------------------------------------- the plan's numbers and the seeds

def test_effects_and_noise_cases_are_the_planned_ones():
    assert P.EFFECTS == (0.0, 0.01, 0.02, 0.05, 0.10)
    assert P.NOISE_CASES == ("normal", "zero_changes", "fat_tails_break")


def test_nominal_rates_follow_the_preregistration():
    nominal = P.nominal_rates()
    assert nominal["confirmatory_pass"] == pytest.approx(0.05 / 3)
    assert nominal["control_above"] == pytest.approx(0.025)
    assert nominal["control_includes"] == pytest.approx(0.95)
    assert nominal["control_below"] == pytest.approx(0.025)


def test_seeds_differ_from_the_bootstrap_seed_and_from_each_other():
    assert P.DATA_SEED != V.SEED
    states = {tuple(P.replication_seed(case, rep).generate_state(4))
              for case in P.NOISE_CASES for rep in range(50)}
    states |= {tuple(P.calibration_seed(case, k).generate_state(4)) for case in P.NOISE_CASES for k in range(4)}
    assert len(states) == 3 * 50 + 3 * 4


# ---------------------------------------------------------------- the simulated world

def test_the_simulated_sample_has_the_amendment_2_shape():
    levels = P.simulate_series("normal", 0.0, P.replication_seed("normal", 0))
    assert str(levels["fx"].index[0]) == str(levels["fao"].index[0]) == "2010-01"
    assert str(levels["price"].index[0]) == "2010-12"
    assert {str(s.index[-1]) for s in levels.values()} == {"2026-10"}
    table = table_of(levels)
    assert (len(table), str(table.index[0]), str(table.index[-1])) == (189, "2011-02", "2026-10")
    assert len(list(V.walk_forward_origins(len(table)))) == 129


@pytest.mark.parametrize("case", P.NOISE_CASES)
def test_effect_zero_has_no_fao_term(case):
    """At scale 0 the price cannot depend on the FAO shocks; at scale 1 it must."""
    assert P.fao_scale(case, 0.0) == 0.0
    rng = np.random.default_rng(0)
    months = P.replication_months()
    shocks = P.draw_shocks(case, len(months), np.random.default_rng(1))
    other = {**shocks, "xi": rng.standard_normal(len(months))}
    sigma = P.sigma_path(case, months)
    a, b = (P.generate_levels(case, 0.0, s, months, sigma)["price"] for s in (shocks, other))
    pd.testing.assert_series_equal(a, b)
    c, d = (P.generate_levels(case, 1.0, s, months, sigma)["price"] for s in (shocks, other))
    assert not np.allclose(c, d)


def test_every_effect_size_sees_the_same_shocks():
    seed = P.replication_seed("zero_changes", 3)
    low, high = P.simulate_series("zero_changes", 0.0, seed), P.simulate_series("zero_changes", 0.7, seed)
    pd.testing.assert_series_equal(low["fx"], high["fx"])
    pd.testing.assert_series_equal(low["fao"], high["fao"])
    unchanged_low = np.diff(np.log(low["price"].to_numpy())) == 0
    unchanged_high = np.diff(np.log(high["price"].to_numpy())) == 0
    assert (unchanged_low == unchanged_high).all()          # the same months are carried forward
    assert 0.4 < unchanged_low.mean() < 0.6                 # about half of them, as assumed


def test_the_break_doubles_the_noise_from_the_middle_of_the_test_months():
    months = P.replication_months()
    sigma = pd.Series(P.sigma_path("fat_tails_break", months), index=months)
    assert (sigma[:"2021-05"] == 0.02).all() and (sigma["2021-06":] == 0.04).all()
    test_months = pd.period_range("2016-02", "2026-10", freq="M")
    assert ((test_months < pd.Period("2021-06", "M")).sum(), (test_months >= pd.Period("2021-06", "M")).sum()) == (64, 65)
    assert (P.sigma_path("normal", months) == 0.02).all()


def test_the_fao_effect_enters_at_the_m1_lags():
    """Least squares on the M1 columns of a long series recovers the coefficients put in."""
    levels = P.simulate_long("normal", 1.0, np.random.SeedSequence(7), n_months=20_000)
    table = table_of(levels)
    X, y = table[F.M1_COLUMNS].to_numpy(float), table["y"].to_numpy(float)
    model = V.ridge_fit(X, y, 0.0)
    coef = pd.Series(model["coef"][0] / model["std"], index=F.M1_COLUMNS)
    assert coef[["fao_lag2", "fao_lag3", "fao_lag6"]].to_numpy() == pytest.approx([1.0] * 3, abs=0.05)
    assert coef[["fx_lag2", "fx_lag3", "fx_lag6"]].to_numpy() == pytest.approx([0.15] * 3, abs=0.05)
    assert coef["price_lag1"] == pytest.approx(0.3, abs=0.03)


@pytest.mark.parametrize("case", P.NOISE_CASES)
@pytest.mark.parametrize("effect", [0.02, 0.10])
def test_a_large_sample_recovers_the_stated_effect_size(case, effect):
    """Calibrate on one long series, check on a fresh one with another seed."""
    scale = P.fao_scale(case, effect, n_months=40_000, n_segments=1)
    fresh = P.simulate_long(case, scale, np.random.SeedSequence([99, 3]), n_months=40_000)
    assert P.population_effect(fresh) == pytest.approx(effect, abs=0.2 * effect)


def test_effect_zero_explains_nothing_in_a_large_sample():
    fresh = P.simulate_long("normal", 0.0, np.random.SeedSequence([99, 4]), n_months=40_000)
    assert 0 <= P.population_effect(fresh) < 0.001


# ---------------------------------------------------------------- one replication

@pytest.fixture(scope="module")
def one_pair():
    table = table_of(P.simulate_series("normal", 0.0, P.replication_seed("normal", 0)))
    return table, P.score_pair(table, return_forecasts=True)


def test_score_pair_is_the_registered_test(one_pair):
    """Recompute with the harness and the registered numbers written out. Any other choice in power.py fails."""
    table, out = one_pair
    w0 = V.walk_forward(table, V.ridge_forecaster(F.M0_COLUMNS))
    w1 = V.walk_forward(table, V.ridge_forecaster(F.M1_COLUMNS))
    pd.testing.assert_frame_equal(out["forecasts"]["m0"], w0)
    pd.testing.assert_frame_equal(out["forecasts"]["m1"], w1)
    e0, e1 = (w0["actual"] - w0["pred"]).to_numpy(), (w1["actual"] - w1["pred"]).to_numpy()
    control = V.block_bootstrap_skill(e1, e0, 0.95, block=6, n_boot=5000, seed=20261208)
    confirm = V.block_bootstrap_skill(e1, e0, 1 - 2 * 0.05 / 3, block=6, n_boot=5000, seed=20261208)
    assert out["n_test"] == 129
    assert (out["skill"], out["lo95"], out["hi95"]) == (control["skill"], control["lo"], control["hi"])
    assert (out["lo967"], out["hi967"]) == (confirm["lo"], confirm["hi"])
    assert out["confirmatory_pass"] == (confirm["lo"] > 0)
    assert out["control_outcome"] == V.control_outcome(control["lo"], control["hi"])
    assert out["coverage80_m0"] == V.interval_coverage(w0["actual"], w0["lo80"], w0["hi80"])["coverage"]


def test_a_forecast_does_not_move_when_the_future_changes(one_pair):
    """Change prices from T on, and FX and FAO from T-1 on: no forecast up to T may change."""
    _, out = one_pair
    levels = P.simulate_series("normal", 0.0, P.replication_seed("normal", 0))
    T = pd.Period("2019-03", "M")
    changed = {name: s.copy() for name, s in levels.items()}
    changed["price"][changed["price"].index >= T] *= 2
    for name in ("fx", "fao"):
        changed[name][changed[name].index >= T - 1] *= 3
    after = P.score_pair(table_of(changed), return_forecasts=True)
    for m in ("m0", "m1"):
        before_T = out["forecasts"][m].loc[:T].drop(columns="actual")
        pd.testing.assert_frame_equal(before_T, after["forecasts"][m].loc[:T].drop(columns="actual"))
    assert out["forecasts"]["m0"].loc[T, "actual"] != after["forecasts"]["m0"].loc[T, "actual"]


def test_a_fixed_seed_reproduces_a_replication_and_another_rep_differs():
    a = P.run_one_replication("fat_tails_break", 0.0, 5, 0.0)
    assert a == P.run_one_replication("fat_tails_break", 0.0, 5, 0.0)
    assert a["skill"] != P.run_one_replication("fat_tails_break", 0.0, 6, 0.0)["skill"]
    assert (a["case"], a["effect"], a["rep"], a["scale"]) == ("fat_tails_break", 0.0, 5, 0.0)


# ---------------------------------------------------------------- no real data

def test_the_source_names_no_real_table():
    for path in SOURCES:
        text = path.read_text(encoding="utf-8").lower()
        for word in ("data/clean", "data\\clean", "load_clean", "read_parquet", "read_excel",
                     "nso_prices", "fx_monthly", "fao_ffpi", "national_median", "mutton", "хонины"):
            assert word not in text, f"{path.name} mentions {word!r}"


def test_nothing_under_data_is_opened_while_simulating(monkeypatch):
    real_open = builtins.open

    def guarded(file, *args, **kwargs):
        if "data" in Path(str(file)).resolve().parts:
            raise AssertionError(f"opened {file}")
        return real_open(file, *args, **kwargs)

    def refuse(*args, **kwargs):
        raise AssertionError("a pandas reader was called")

    monkeypatch.setattr(builtins, "open", guarded)
    monkeypatch.setattr(io, "open", guarded)                    # pathlib uses io.open, not builtins.open
    for reader in ("read_parquet", "read_csv", "read_excel"):
        monkeypatch.setattr(pd, reader, refuse)
    P.fao_scale("normal", 0.05, n_months=5_000, n_segments=2)
    P.run_one_replication("normal", 0.05, 0, 0.1)


# ---------------------------------------------------------------- counting, checkpoints

def test_pass_rates_by_hand():
    records = pd.DataFrame({"case": "normal", "effect": 0.0, "rep": range(4), "skill": [0.1, 0.0, -0.1, -0.2],
                            "confirmatory_pass": [True, False, False, False],
                            "control_outcome": ["above_zero", "includes_zero", "includes_zero", "below_zero"],
                            "coverage80_m0": 0.8, "coverage80_m1": 0.7})
    row = P.pass_rates(records).iloc[0]
    assert row["n"] == 4
    assert row["confirmatory_pass"] == 0.25 and row["confirmatory_pass_se"] == pytest.approx(np.sqrt(0.25 * 0.75 / 4))
    assert (row["control_above"], row["control_includes"], row["control_below"]) == (0.25, 0.5, 0.25)
    assert row["control_includes_se"] == pytest.approx(0.25)
    assert row["mean_skill"] == pytest.approx(-0.05) and row["rule_of_three"] == pytest.approx(0.75)


def test_pass_rates_refuses_a_repeated_replication():
    records = pd.DataFrame({"case": "normal", "effect": 0.0, "rep": [0, 0], "skill": 0.0,
                            "confirmatory_pass": False, "control_outcome": "includes_zero",
                            "coverage80_m0": 0.8, "coverage80_m1": 0.8})
    with pytest.raises(ValueError, match="repeated"):
        P.pass_rates(records)


def fake_replication(case, effect, rep, scale):
    return {"case": case, "effect": effect, "rep": rep, "scale": scale, "skill": rep / 10,
            "confirmatory_pass": rep == 0, "control_outcome": "includes_zero",
            "coverage80_m0": 0.8, "coverage80_m1": 0.8}


def test_run_cell_writes_each_rep_once_and_resumes_from_disk(tmp_path):
    first = P.run_cell("normal", 0.0, 0.0, 7, tmp_path, replicate=fake_replication)
    assert sorted(first["rep"]) == list(range(7))
    saved = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert saved["n_reps"] == 7
    assert saved["settings"]["data_seed"] == P.DATA_SEED and saved["settings"]["bootstrap_seed"] == V.SEED

    def must_not_run(*args):
        raise AssertionError("a finished cell was recomputed")

    again = P.run_cell("normal", 0.0, 0.0, 7, tmp_path, replicate=must_not_run)
    pd.testing.assert_frame_equal(first, again)
    with pytest.raises(ValueError, match="config"):
        P.run_cell("normal", 0.0, 0.5, 7, tmp_path, replicate=fake_replication)      # another FAO weight
    with pytest.raises(ValueError, match="fewer"):
        P.run_cell("normal", 0.0, 0.0, 5, tmp_path, replicate=fake_replication)


def test_a_cell_can_be_extended_without_redoing_or_changing_earlier_reps(tmp_path):
    """Adding replications runs only the new numbers, and gives what one longer run would have given."""
    P.run_cell("zero_changes", 0.05, 0.2, 4, tmp_path / "a", replicate=fake_replication)
    called = []

    def spy(case, effect, rep, scale):
        called.append(rep)
        return fake_replication(case, effect, rep, scale)

    extended = P.run_cell("zero_changes", 0.05, 0.2, 7, tmp_path / "a", replicate=spy)
    assert called == [4, 5, 6]
    pd.testing.assert_frame_equal(extended, P.run_cell("zero_changes", 0.05, 0.2, 7, tmp_path / "b",
                                                       replicate=fake_replication))
    assert json.loads((tmp_path / "a" / "zero_changes__effect0.05.json").read_text())["n_reps"] == 7


def test_a_half_written_extension_is_not_counted_twice(tmp_path):
    """If a crash leaves more rows on disk than the config records, the extra rows are ignored and redone."""
    P.run_cell("normal", 0.0, 0.0, 3, tmp_path, replicate=fake_replication)
    csv = tmp_path / "normal__effect0.00.csv"
    rows = pd.read_csv(csv)
    pd.concat([rows, rows.assign(rep=rows["rep"] + 3)]).to_csv(csv, index=False)   # rows 3-5, config still says 3
    out = P.run_cell("normal", 0.0, 0.0, 6, tmp_path, replicate=fake_replication)
    assert out["rep"].tolist() == list(range(6))


def test_no_rule_is_copied_into_power_py():
    """The rules live in validation.py; power.py may only call them."""
    text = inspect.getsource(P)
    for literal in ("20261208", "5000", "0.95", "0.967", "0.05 / 3", "0.05/3", "np.quantile", "np.percentile",
                    "linalg.svd", "shift("):
        assert literal not in text, f"power.py contains {literal!r}"


def test_the_script_runs_end_to_end_and_records_its_settings(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_power_sim", ROOT / "scripts" / "run_power_sim.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    out = tmp_path / "out"
    args = ["--reps", "2", "--reps-null", "2", "--workers", "1", "--cases", "normal", "--effects", "0", "0.05",
            "--n-long", "3000", "--n-segments", "1", "--allow-small-null", "--checkpoint-dir", str(tmp_path / "ckpt"), "--out", str(out)]
    script.main(args)
    rates = pd.read_csv(out / "pass_rates.csv")
    assert rates[["case", "effect", "n"]].values.tolist() == [["normal", 0.0, 2], ["normal", 0.05, 2]]
    config = json.loads((out / "config.json").read_text())
    assert config["data_seed"] == P.DATA_SEED and config["registered"]["bootstrap_seed"] == V.SEED
    assert config["calibration"]["scales"]["normal|0.00"] == 0.0
    assert len(list((tmp_path / "ckpt").glob("*.json"))) == 3          # two cells and the calibration cache
    script.main(args)                                                  # a rerun loads, it does not recompute
    pd.testing.assert_frame_equal(pd.read_csv(out / "replications.csv"),
                                  pd.read_csv(tmp_path / "ckpt" / "normal__effect0.00.csv").pipe(
                                      lambda a: pd.concat([a, pd.read_csv(tmp_path / "ckpt" / "normal__effect0.05.csv")],
                                                          ignore_index=True)))


# ---------------------------------------------------------------- audit round 1 (stale results, parallel path)

def test_a_cell_saved_under_other_code_or_rules_is_not_reused(tmp_path, monkeypatch):
    """The cell config records the registered settings and a hash of the code; a change makes reuse refuse."""
    P.run_cell("normal", 0.0, 0.0, 2, tmp_path, replicate=fake_replication)
    config = P.cell_config("normal", 0.0, 0.0, 2)
    for key in ("ridge_grid", "control_level", "confirmatory_level", "cv_blocks", "cv_block_len",
                "interval_quantiles", "lags", "m1_columns", "burn_in", "calendar", "code_sha256"):
        assert key in config["settings"], key
    assert set(config["settings"]["code_sha256"]) == {"models/power.py", "models/validation.py", "models/features.py"}
    monkeypatch.setitem(P.ASSUMED, "phi", 0.31)
    with pytest.raises(ValueError, match="config"):
        P.run_cell("normal", 0.0, 0.0, 2, tmp_path, replicate=fake_replication)
    monkeypatch.undo()
    monkeypatch.setattr(P, "code_hashes", lambda: {"models/power.py": "changed"})
    with pytest.raises(ValueError, match="config"):
        P.run_cell("normal", 0.0, 0.0, 2, tmp_path, replicate=fake_replication)


def test_a_config_file_without_its_table_is_a_clear_error(tmp_path):
    P.run_cell("normal", 0.0, 0.0, 2, tmp_path, replicate=fake_replication)
    (tmp_path / "normal__effect0.00.csv").unlink()
    with pytest.raises(ValueError, match="missing"):
        P.run_cell("normal", 0.0, 0.0, 2, tmp_path, replicate=fake_replication)


def test_the_parallel_path_gives_the_same_rows_as_one_process(tmp_path):
    one = P.run_cell("normal", 0.05, 0.1, 2, tmp_path / "a", workers=1)
    two = P.run_cell("normal", 0.05, 0.1, 2, tmp_path / "b", workers=2)
    pd.testing.assert_frame_equal(one, two)


def test_the_script_refuses_fewer_than_1000_null_replications_without_override(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_power_sim", ROOT / "scripts" / "run_power_sim.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    assert script.parse([]).reps == 300 and script.parse([]).reps_null == 1000      # spec section 7
    with pytest.raises(SystemExit):
        script.main(["--reps-null", "10", "--effects", "0", "--checkpoint-dir", str(tmp_path), "--out", str(tmp_path)])


def test_the_calibration_cache_is_keyed_on_the_settings(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_power_sim", ROOT / "scripts" / "run_power_sim.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    cache = tmp_path / "calibration.json"
    first = script.calibrate(["normal"], [0.05], 3000, 1, cache)
    monkeypatch.setitem(P.ASSUMED, "phi", 0.5)                      # another world needs another c
    second = script.calibrate(["normal"], [0.05], 3000, 1, cache)
    assert first[("normal", 0.05)] != second[("normal", 0.05)]
