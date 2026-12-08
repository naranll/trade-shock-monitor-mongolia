"""H5: mutton against the FAO meat index, the pre-registered negative control.

    py -I scripts/run_h5.py --dry-run             synthetic inputs, written to scratch/h5_dryrun/; needs no approval
    py -I scripts/run_h5.py --approve-real-run    THE REAL TEST. Needs the owner's approval and a clean Git tree.
                                                  Runs once: it refuses if models/out/h5/ already holds a result.

Implements docs/preregistrations.md sections 0, 1, 2.1 and 2.2 with Amendments 2 and 3. That file governs; where
this script disagrees with it, the script is wrong. M0 and M1 are scored by models/power.py:score_pair, the same
function whose error rates the power simulation measured. The baselines are models/regress/baselines.py.
Outputs: predictions.csv (every test month of every model), summary.json, report.md.
"""
import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from models import features as F  # noqa: E402
from models import power as P  # noqa: E402
from models import validation as V  # noqa: E402
from models.regress import baselines as B  # noqa: E402

# ---------------------------------------------------------------- what is registered

HYPOTHESIS = {"id": "H5", "good": "Хонины мах, ястай, кг", "fao_column": "meat",
              "fx_column": "mnt_per_usd", "role": "control"}                       # section 1, table row H5
REGISTERED_SAMPLE = {"first_row": "2011-02", "first_test": "2016-02", "last": "2026-10", "n_test": 129}  # Amendment 2
COVERAGE_FLOOR = 0.60          # check 2.1
USEFUL_LEVEL = 0.95            # check 2.2. NOT stated in section 2.2: 95% follows the plan's ci95 (slice1_plan.md
                               # section 7), and "excludes zero" is read as "lower bound above zero".
USEFUL_LEVEL_SOURCE = None     # the amendment that registers both choices, e.g. "Amendment 4". While this is None,
                               # or the text is not in docs/preregistrations.md, the real run refuses to start.
PREREGISTRATION = ROOT / "docs" / "preregistrations.md"
FAILURE_TABLE = {              # section 3 and Amendment 2, word for word
    "above_zero": ("H4 or H5 (control) shows a positive effect: Treat as evidence of shared trend or seasonality "
                   "leakage. Label all FAO results unreliable until diagnosed. Do not change thresholds."),
    "below_zero": ('H4 or H5 (control) interval lies wholly below zero: Report "control rule not met, M1 worse than '
                   'M0". Do not trigger the leakage rule. Do not change the lags, the interval level or the penalty '
                   "grid."),
    "not_useful": "Model not useful (2.2): Publish the best baseline as the forecast and present the model as exploratory.",
    "coverage": ("Interval coverage < 60%: Widen intervals by a factor fitted on training folds only. If coverage is "
                 "still < 60%, show direction only and no intervals."),
}

INPUT_FILES = {"prices": "nso_prices_monthly.parquet", "fx": "fx_monthly.parquet", "fao": "fao_ffpi_monthly.parquet"}
DATA_DIR = ROOT / "data" / "clean"
OUT = ROOT / "models" / "out" / "h5"
DRY_OUT = ROOT / "scratch" / "h5_dryrun"
MODELS_OUT = (ROOT / "models" / "out").resolve()
POWER_RATES = ROOT / "models" / "out" / "power" / "pass_rates.csv"
POWER_CONFIG = ROOT / "models" / "out" / "power" / "config.json"
MODELS = ("m0", "m1") + B.BASELINES
CODE_FILES = ("models/features.py", "models/validation.py", "models/power.py", "models/regress/baselines.py",
              "scripts/run_h5.py")
FROZEN = ("models/power.py", "models/validation.py", "models/features.py")
SYNTH_SEED = 271828            # dry run only; differs from the bootstrap seed and the power-simulation seed


# ---------------------------------------------------------------- inputs and the table (section 0)

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_inputs(data_dir):
    """The three clean tables, with the hash, row count and last month of each file (the data vintage)."""
    inputs, vintage = {}, {}
    for name, file in INPUT_FILES.items():
        path = Path(data_dir) / file
        inputs[name] = pd.read_parquet(path)
        vintage[name] = {"file": file, "sha256": sha256(path), "rows": len(inputs[name]),
                         "last_month": str(inputs[name]["month"].max())}
    return inputs, vintage


def check_registered_sample(table, origin):
    got = {"first_row": str(table.index[0]), "first_test": str(table.index[V.INITIAL_WINDOW]),
           "last": str(table.index[-1]), "n_test": len(table) - V.INITIAL_WINDOW}
    if got != REGISTERED_SAMPLE or str(origin) != REGISTERED_SAMPLE["last"]:
        raise ValueError(f"the table {got} (origin {origin}) is not the registered sample {REGISTERED_SAMPLE}; "
                         "a different sample needs an amendment")


def build_table(prices, fx, fao, spec=HYPOTHESIS):
    """Section 0: national median of all 22 units; FX and FAO cut at the origin (the last price month)."""
    price = F.national_median(prices, spec["good"])                 # raises if a month lacks one of the 22 units
    origin = price.index[-1]
    fx_s, fao_s = F.monthly_series(fx, spec["fx_column"]), F.monthly_series(fao, spec["fao_column"])
    fx_s, fao_s = fx_s[fx_s.index <= origin], fao_s[fao_s.index <= origin]   # months after the origin are not used
    table = F.design_matrix(price, fx_s, fao_s)
    check_registered_sample(table, origin)
    return table, origin


# ---------------------------------------------------------------- the five models on the same folds (sections 1, 2.2)

def evaluate(table):
    """Walk-forward forecasts of M0, M1 and the three baselines, one row per (model, test month)."""
    pair = P.score_pair(table, return_forecasts=True)              # M0 and M1: the exact test the simulation measured
    runs = {"m0": pair["forecasts"]["m0"], "m1": pair["forecasts"]["m1"]}
    for name in B.BASELINES:
        runs[name] = V.walk_forward(table, B.FORECASTERS[name])
    frames = []
    for name in MODELS:
        if not runs[name].index.equals(runs["m0"].index):
            raise ValueError(f"{name} was not scored on the same months as M0")
        frames.append(runs[name].reset_index().assign(model=name))
    pred = pd.concat(frames, ignore_index=True)
    pred["target"] = pred["target"].astype(str)
    return pred[["model", "target", "actual", "pred", "lo80", "hi80", "lam", "n_train"]], pair


def errors(pred, model):
    rows = pred[pred["model"] == model].sort_values("target")
    return (rows["actual"] - rows["pred"]).to_numpy(float)


# ---------------------------------------------------------------- registered wording (Amendment 3)

def power_ranges(path=POWER_RATES):
    """The two ranges Amendment 3, item 16 quotes, recomputed from the power-simulation results."""
    rates = pd.read_csv(path)
    below = rates.loc[rates["effect"] == 0, "control_below"]
    inc = rates.loc[np.isclose(rates["effect"], 0.10), "control_includes"]
    return {"below_zero_at_effect_0": f"{100 * below.min():.1f}% to {100 * below.max():.1f}%",
            "includes_zero_at_effect_10": f"{100 * inc.min():.0f}% to {100 * inc.max():.0f}%"}


def control_reading(outcome, ranges):
    """How the control outcome is reported (section 3, Amendment 2 item 9, Amendment 3 item 16)."""
    if outcome == "includes_zero":
        return ("Control rule passes: the 95% interval includes zero. A control interval that includes zero is weak "
                f"evidence: at a true 10% effect it still included zero in {ranges['includes_zero_at_effect_10']} of "
                "simulated runs, so it does not rule out an effect of that size (Amendment 3, item 16).")
    if outcome == "below_zero":
        return ("Status: not met. " + FAILURE_TABLE["below_zero"] + " This occurred in "
                f"{ranges['below_zero_at_effect_0']} of simulated runs with no effect and does not by itself "
                "indicate a problem (Amendment 3, item 16).")
    if outcome == "above_zero":
        return "Status: failed. " + FAILURE_TABLE["above_zero"]
    raise ValueError(outcome)


# ---------------------------------------------------------------- the summary: a function of the predictions only

def summarize(pred, ranges):
    e = {m: errors(pred, m) for m in MODELS}
    h5 = V.block_bootstrap_skill(e["m1"], e["m0"], V.CONTROL_LEVEL)
    outcome = V.control_outcome(h5["lo"], h5["hi"])
    best, baseline_mse = B.best_baseline({b: e[b] for b in B.BASELINES})
    useful = {}
    for m in ("m0", "m1"):
        ci = V.block_bootstrap_skill(e[m], e[best], USEFUL_LEVEL)
        useful[m] = {"skill": ci["skill"], "lo": ci["lo"], "hi": ci["hi"], "useful": bool(ci["lo"] > 0)}
    coverage = {}
    for m in MODELS:
        rows = pred[pred["model"] == m]
        c = V.interval_coverage(rows["actual"], rows["lo80"], rows["hi80"])
        coverage[m] = {**c, "passes": bool(c["coverage"] >= COVERAGE_FLOOR)}
    actions = []
    if outcome != "includes_zero":
        actions.append(FAILURE_TABLE[outcome])
    if not useful["m0"]["useful"]:
        actions.append(FAILURE_TABLE["not_useful"] + f" (M0 not useful; best baseline: {best})")
    for m in MODELS:
        if not coverage[m]["passes"]:
            actions.append(FAILURE_TABLE["coverage"] + f" (model {m})")
    return {
        "h5": {"hypothesis": HYPOTHESIS["id"], "role": HYPOTHESIS["role"], "fao_column": HYPOTHESIS["fao_column"],
               "skill": h5["skill"], "lo95": h5["lo"], "hi95": h5["hi"], "level": V.CONTROL_LEVEL,
               "n_test": h5["n_months"], "outcome": outcome, "reading": control_reading(outcome, ranges),
               "bootstrap": {"block": V.BOOT_BLOCK, "n_boot": V.BOOT_N, "seed": V.SEED}},
        "check_2_2": {"best_baseline": best, "baseline_mse": baseline_mse, "level": USEFUL_LEVEL,
                      "level_source": USEFUL_LEVEL_SOURCE,
                      "level_note": ("useful = lower bound above zero; level and reading registered in "
                                     f"{USEFUL_LEVEL_SOURCE}" if USEFUL_LEVEL_SOURCE else
                                     "NOT REGISTERED: 95% and 'lower bound above zero' follow slice1_plan.md (ci95)"),
                      "models": useful},
        "check_2_1": {**coverage, "floor": COVERAGE_FLOOR, "interval": "80%"},
        "models": {m: {"mse": float(np.mean(e[m] ** 2)), "mae": float(np.mean(np.abs(e[m])))} for m in MODELS},
        "actions": actions,
        "power_ranges": ranges,
    }


# ---------------------------------------------------------------- provenance (Amendment 2 item 13, Amendment 3 item 18)

def git_state():
    """Commit and uncommitted files. Raises if git fails, so a broken repository never looks clean."""
    def run(*cmd):
        r = subprocess.run(["git", *cmd], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"git {' '.join(cmd)} failed ({r.returncode}): {r.stderr.strip()}")
        return r.stdout.strip()
    commit = run("rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise RuntimeError(f"git rev-parse HEAD gave {commit!r}, not a commit hash")
    return {"commit": commit, "dirty_files": run("status", "--porcelain").splitlines()}


def code_hashes():
    return {name: sha256(ROOT / name) for name in CODE_FILES}


def compare_hash(path, recorded):
    """'equal', 'equal after line-ending conversion' (Amendment 3, item 18) or 'different'."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() == recorded:
        return "equal"
    lf = raw.replace(b"\r\n", b"\n")
    if recorded in (hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()):
        return "equal after line-ending conversion"
    return "different"


def frozen_check():
    recorded = json.loads(POWER_CONFIG.read_text(encoding="utf-8"))["settings"]["code_sha256"]
    return {name: compare_hash(ROOT / name, recorded[name]) for name in FROZEN}


# ---------------------------------------------------------------- synthetic inputs for the dry run

def synthetic_inputs(seed=SYNTH_SEED):
    """Made-up tables in the shape of the three clean files. No real value is read or copied.

    22 units around one synthetic national price (power.simulate_series, effect 0); FX and FAO run one month
    past the price, as the real files do, so the cut at the origin is exercised.
    """
    levels = P.simulate_series("normal", 0.0, np.random.SeedSequence([seed]))
    rng = np.random.default_rng(seed)
    months = levels["price"].index
    offsets, noise = rng.normal(0, 0.05, 22), rng.normal(0, 0.01, (len(months), 22))
    units = [f"synthetic unit {k:02d}" for k in range(1, 23)]
    rows = []
    for good, scale in ((HYPOTHESIS["good"], 80.0), ("synthetic other good", 30.0)):
        unit_prices = scale * levels["price"].to_numpy()[:, None] * np.exp(offsets + noise)
        for i, month in enumerate(months):
            rows += [{"aimag": u, "good": good, "month": str(month), "price_mnt": float(unit_prices[i, k])}
                     for k, u in enumerate(units)]

    def driver(series, column, scale):
        extended = pd.concat([series, pd.Series([series.iloc[-1] * 1.01], index=[series.index[-1] + 1])])
        return pd.DataFrame({"month": extended.index.astype(str), column: scale * extended.to_numpy()})

    return {"prices": pd.DataFrame(rows), "fx": driver(levels["fx"], "mnt_per_usd", 25.0),
            "fao": driver(levels["fao"], "meat", 1.0)}


def write_inputs(inputs, data_dir):
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    for name, file in INPUT_FILES.items():
        inputs[name].to_parquet(Path(data_dir) / file, index=False)


# ---------------------------------------------------------------- report

def report(summary):
    s, h5, u, cov = summary, summary["h5"], summary["check_2_2"], summary["check_2_1"]
    synthetic = s["run"]["kind"] != "real"
    lines = [f"# H5: mutton against FAO meat ({'SYNTHETIC DRY RUN, not a result' if synthetic else 'REAL RUN'})", "",
             f"Commit {s['run']['git']['commit']}, generated {s['run']['generated_at']}. "
             f"Sample: {s['sample']['first_test']} to {s['sample']['last']}, {h5['n_test']} test months, "
             f"origin {s['sample']['origin']}.", "",
             "## H5 (negative control): M1 against M0", "",
             f"Skill = 1 - MSE(M1)/MSE(M0) = {h5['skill']:+.4f}, {h5['level']:.0%} block-bootstrap interval "
             f"[{h5['lo95']:+.4f}, {h5['hi95']:+.4f}] (block {h5['bootstrap']['block']}, "
             f"{h5['bootstrap']['n_boot']} resamples, seed {h5['bootstrap']['seed']}). "
             f"Outcome: **{h5['outcome']}**.", "", h5["reading"], "",
             "## Check 2.2: against the best baseline", "",
             f"Best baseline (lowest test MSE, chosen once): **{u['best_baseline']}**. "
             f"Interval level {u['level']:.0%} ({u['level_note']}).", "",
             "| model | MSE | MAE | skill vs best baseline | interval | useful |", "|---|---|---|---|---|---|"]
    for m in MODELS:
        mse, mae = s["models"][m]["mse"], s["models"][m]["mae"]
        if m in u["models"]:
            x = u["models"][m]
            lines.append(f"| {m} | {mse:.6f} | {mae:.5f} | {x['skill']:+.4f} | [{x['lo']:+.4f}, {x['hi']:+.4f}] | "
                         f"{'yes' if x['useful'] else 'no'} |")
        else:
            lines.append(f"| {m} | {mse:.6f} | {mae:.5f} | | | |")
    beat = [m.upper() for m in ("m0", "m1") if u["models"][m]["useful"]]
    lines += ["", ("Beat the best baseline with an interval above zero: " + ", ".join(beat)) if beat
              else "Neither M0 nor M1 beat the best baseline with an interval above zero.", "",
              "## Check 2.1: 80% interval coverage (floor 60%)", "",
              "| model | coverage | mean width | passes |", "|---|---|---|---|"]
    lines += [f"| {m} | {cov[m]['coverage']:.3f} | {cov[m]['mean_width']:.5f} | {'yes' if cov[m]['passes'] else 'no'} |"
              for m in MODELS]
    lines += ["", "## Failure-table actions triggered", ""] + ([f"- {a}" for a in s["actions"]] or ["- none"])
    lines += ["", "## Leakage checklist", "",
              "- Random shuffling nowhere: walk-forward splits; the bootstrap resamples blocks of test-month errors only.",
              "- Scalers and penalties fitted inside each training window (validation.py).",
              "- Features lagged from the target month: FX and FAO at least 2 months (tested). FX and FAO are also cut at "
              "the origin; that cut is defensive, since the table already stops at the last price month.",
              f"- The same {h5['n_test']} test months for all five models (checked in the run).",
              "- No test month used to choose a penalty (inner folds lie inside the training window).", "",
              f"Code hashes against the power simulation: {s['frozen_code_vs_power_simulation']}."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main

def parse(argv):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--approve-real-run", action="store_true", help="the owner approves the one real H5 run")
    a.add_argument("--dry-run", action="store_true", help="synthetic inputs; no approval needed")
    a.add_argument("--out", type=Path, default=None, help="dry run only (default scratch/h5_dryrun)")
    return a.parse_args(argv)


def gate():
    """Every check of the real run, before any data is read. Exits with the reason if one fails."""
    if USEFUL_LEVEL_SOURCE is None or USEFUL_LEVEL_SOURCE not in PREREGISTRATION.read_text(encoding="utf-8"):
        sys.exit("refusing: the interval level and reading of check 2.2 are not registered; commit the amendment, "
                 "then set USEFUL_LEVEL_SOURCE to its name")
    try:
        git = git_state()
    except RuntimeError as err:
        sys.exit(f"refusing: cannot read the Git state, so the result could not name its code: {err}")
    if git["dirty_files"]:
        sys.exit("refusing: the Git tree is not clean; commit first so the result names its code\n"
                 + "\n".join(git["dirty_files"]))
    frozen = frozen_check()
    if "different" in frozen.values():
        sys.exit(f"refusing: the frozen code differs from what the power simulation ran (Amendment 3, item 18): {frozen}")
    if OUT.exists():
        sys.exit(f"refusing: {OUT} already exists; H5 runs once")
    if staging(OUT).exists():
        sys.exit(f"refusing: {staging(OUT)} exists, so a real run did not finish; inspect it before anything else")
    return git


def staging(out):
    """Outputs are written here first and renamed to `out` only when every file is complete."""
    return out.parent / (out.name + ".partial")


def main(argv=None):
    args = parse(argv)
    if args.dry_run:
        out = (args.out or DRY_OUT).resolve()
        if out == MODELS_OUT or MODELS_OUT in out.parents:
            sys.exit(f"refusing: a dry run never writes under models/out ({out})")
        kind, git = "synthetic dry run", git_state()
        stage = staging(out)
        if stage.exists():
            shutil.rmtree(stage)
        data_dir = stage / "inputs"
        write_inputs(synthetic_inputs(), data_dir)
    else:
        if not args.approve_real_run:
            sys.exit("refusing: the real H5 runs only with --approve-real-run (the owner's approval)")
        if args.out is not None:
            sys.exit("refusing: the real run always writes to models/out/h5 (--out is for dry runs)")
        kind, git, out, data_dir = "real", gate(), OUT, DATA_DIR
        stage = staging(out)

    inputs, vintage = load_inputs(data_dir)
    table, origin = build_table(inputs["prices"], inputs["fx"], inputs["fao"])
    pred, pair = evaluate(table)
    summary = summarize(pred, power_ranges())
    same = (summary["h5"]["skill"], summary["h5"]["lo95"], summary["h5"]["hi95"]) == (pair["skill"], pair["lo95"], pair["hi95"])
    if not same or summary["h5"]["outcome"] != pair["control_outcome"]:
        raise RuntimeError("the summary disagrees with power.score_pair on the same forecasts")
    summary["run"] = {"kind": kind, "git": git, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "command": "scripts/run_h5.py " + " ".join(argv if argv is not None else sys.argv[1:]),
                      "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}
    summary["sample"] = {**REGISTERED_SAMPLE, "origin": str(origin)}
    summary["data_vintage"] = vintage
    summary["run"]["data_dir"] = str(DATA_DIR if kind == "real" else out / "inputs")
    summary["code_sha256"] = code_hashes()
    summary["frozen_code_vs_power_simulation"] = frozen_check()

    stage.mkdir(parents=True, exist_ok=True)
    pred.to_csv(stage / "predictions.csv", index=False, float_format="%.17g")
    (stage / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    (stage / "report.md").write_text(report(summary), encoding="utf-8")
    if args.dry_run and out.exists():
        shutil.rmtree(out)                                         # an earlier dry run, never under models/out
    stage.rename(out)
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass
    print(report(summary))
    print(f"written to {out}")


if __name__ == "__main__":
    main()
