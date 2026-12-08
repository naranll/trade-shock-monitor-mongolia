"""Power simulation for the pre-registered FAO tests. Specification: docs/notes/power_sim_spec.md.

Synthetic series only. Every value of the data-generating process below is ASSUMED (a round number chosen
by hand); none was estimated from, or compared with, a real price, exchange-rate or FAO series
(docs/preregistrations.md, Amendment 2, item 12).

This file generates data and counts results. The lags, ridge, penalty choice, walk-forward, bootstrap
and pass rules are all called from models/features.py and models/validation.py, never copied here.
"""
import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from models import features as F
from models import validation as V

# ---------------------------------------------------------------- what is simulated

EFFECTS = (0.0, 0.01, 0.02, 0.05, 0.10)            # population skill of M1 over M0 (spec section 2)
NOISE_CASES = ("normal", "zero_changes", "fat_tails_break")

DATA_SEED = 314159                                   # data generation; the bootstrap keeps V.SEED
ASSUMED = {
    "phi": 0.3,              # own lag of the latent price change
    "season_amp": 0.01,      # amplitude of the month-of-year sine
    "sigma": 0.02,           # noise standard deviation
    "fx_rho": 0.3, "fx_sd": 0.02, "fx_beta": 0.15,    # FX change: AR(1), and its weight at each lag
    "fao_rho": 0.3, "fao_sd": 0.03,                    # FAO change: AR(1); its weight c is calibrated
    "p_no_change": 0.5,      # zero_changes: chance that the price is carried forward
    "t_df": 3,               # fat_tails_break: Student t degrees of freedom
    "break_month": "2021-06",  # fat_tails_break: middle of the 129 test months
    "break_factor": 2.0,     # fat_tails_break: noise multiplier from the break on
}
FAO_LAGS = F.LAGS                                    # the effect sits at the lags M1 uses (the best case)

# calendar of Amendment 2: drivers from 2010-01, price from 2010-12, last month 2026-10
DRIVER_START, LAST_MONTH = pd.Period("2010-01", "M"), pd.Period("2026-10", "M")
PRICE_OFFSET = 11                                    # price starts 11 months after the drivers
BURN_IN = 36                                         # months generated before the drivers start, then dropped
N_LONG = 100_000                                     # price months in one long segment
N_SEGMENTS = 4                                       # independent long segments that define the effect size
LOW_BLOCK, HIGH_BLOCK = 64, 65                       # long series: test months before / from the break


# ---------------------------------------------------------------- seeds

def replication_seed(case, rep):
    """Replication `rep` of a noise case. The effect size is not part of it: every effect sees the same shocks."""
    return np.random.SeedSequence([DATA_SEED, 1, NOISE_CASES.index(case), rep])


def calibration_seed(case, segment):
    """Long segment `segment` of the series that fixes the FAO weight c of a noise case."""
    return np.random.SeedSequence([DATA_SEED, 2, NOISE_CASES.index(case), segment])


# ---------------------------------------------------------------- generating one world

def replication_months():
    """Every month generated for one replication, burn-in included."""
    return pd.period_range(DRIVER_START - BURN_IN, LAST_MONTH, freq="M")


def long_months(n_months=N_LONG):
    """The long calibration calendar: the same layout, with `n_months` price months."""
    start = pd.Period("1000-01", "M")
    return pd.period_range(start - BURN_IN, periods=BURN_IN + PRICE_OFFSET + n_months, freq="M")


def draw_shocks(case, n, rng):
    """Standardised random draws, always in the same order, so a seed means the same shocks for any c."""
    eta, xi = rng.standard_normal(n), rng.standard_normal(n)              # FX and FAO innovations
    if case == "fat_tails_break":
        df = ASSUMED["t_df"]
        e = rng.standard_t(df, n) / np.sqrt(df / (df - 2))                 # variance 1
    else:
        e = rng.standard_normal(n)
    return {"eta": eta, "xi": xi, "e": e, "u": rng.random(n)}             # u decides carried-forward months


def sigma_path(case, months, alternate=False):
    """Noise standard deviation of each month.

    fat_tails_break: doubled from the break month on; with alternate=True (the long series) the two levels
    alternate in blocks of 64 and 65 price months, the mix of the 129 test months.
    """
    sigma = np.full(len(months), ASSUMED["sigma"])
    if case != "fat_tails_break":
        return sigma
    if alternate:
        pos = np.arange(len(months)) - (BURN_IN + PRICE_OFFSET)
        high = (pos >= 0) & (pos % (LOW_BLOCK + HIGH_BLOCK) >= LOW_BLOCK)
    else:
        high = np.asarray(months >= pd.Period(ASSUMED["break_month"], "M"))
    return np.where(high, sigma * ASSUMED["break_factor"], sigma)


def _ar1(innovations, rho):
    out = np.empty_like(innovations)
    prev = 0.0
    for t, value in enumerate(innovations):
        prev = rho * prev + value
        out[t] = prev
    return out


def _lag_sum(x, lags):
    """x_{t-k} summed over k; months before the start count as 0 (they lie in the burn-in)."""
    total = np.zeros_like(x)
    for k in lags:
        total[k:] += x[:-k]
    return total


def generate_levels(case, scale, shocks, months, sigma):
    """Monthly LEVELS of price, FX and FAO (spec section 2). `scale` is the FAO weight c."""
    a = ASSUMED
    fx = _ar1(a["fx_sd"] * shocks["eta"], a["fx_rho"])
    fao = _ar1(a["fao_sd"] * shocks["xi"], a["fao_rho"])
    season = a["season_amp"] * np.sin(2 * np.pi * np.asarray(months.month) / 12)
    drive = (season + a["fx_beta"] * _lag_sum(fx, FAO_LAGS) + scale * _lag_sum(fao, FAO_LAGS)
             + sigma * shocks["e"])
    latent = np.cumsum(_ar1(drive, a["phi"]))                             # latent log price

    first = BURN_IN + PRICE_OFFSET
    if case == "zero_changes":
        jumps = shocks["u"] >= a["p_no_change"]
        jumps[first] = True                                               # the first price is observed
        idx = np.where(jumps, np.arange(len(months)), 0)
        latent = latent[np.maximum.accumulate(idx)]                       # carry the last jump forward
    price = 100 * np.exp(latent[first:] - latent[first])

    def level(x, start):
        return pd.Series(100 * np.exp(np.cumsum(x[start:])), index=months[start:])

    return {"price": pd.Series(price, index=months[first:]),
            "fx": level(fx, BURN_IN), "fao": level(fao, BURN_IN)}


def simulate_series(case, scale, seed):
    """One synthetic world on the Amendment 2 calendar."""
    months = replication_months()
    shocks = draw_shocks(case, len(months), np.random.default_rng(seed))
    return generate_levels(case, scale, shocks, months, sigma_path(case, months))


def simulate_long(case, scale, seed, n_months=N_LONG):
    """A long world, used only to define and check the effect size."""
    months = long_months(n_months)
    shocks = draw_shocks(case, len(months), np.random.default_rng(seed))
    return generate_levels(case, scale, shocks, months, sigma_path(case, months, alternate=True))


# ---------------------------------------------------------------- effect size

def population_effect(levels):
    """1 - SSE(M1) / SSE(M0), least squares (ridge at penalty 0): the skill with known coefficients.

    `levels` is one simulated world or a list of them; a list is stacked and fitted as one sample.
    """
    worlds = levels if isinstance(levels, list) else [levels]
    table = pd.concat([F.design_matrix(w["price"], w["fx"], w["fao"]) for w in worlds])
    y = table["y"].to_numpy(float)
    sse = {}
    for name, columns in (("m0", F.M0_COLUMNS), ("m1", F.M1_COLUMNS)):
        X = table[columns].to_numpy(float)
        residual = y - V.ridge_predict(V.ridge_fit(X, y, 0.0), X)[:, 0]
        sse[name] = float(residual @ residual)
    return 1 - sse["m1"] / sse["m0"]


def fao_scale(case, effect, n_months=N_LONG, n_segments=N_SEGMENTS, tol=1e-5, max_steps=50):
    """The FAO weight c at which the long segments have population effect `effect`. Effect 0 gives exactly 0.

    f / (1 - f) grows roughly with c squared, so each step rescales c by the square root of the gap.
    """
    if effect == 0:
        return 0.0
    months = long_months(n_months)
    sigma = sigma_path(case, months, alternate=True)
    shocks = [draw_shocks(case, len(months), np.random.default_rng(calibration_seed(case, k)))
              for k in range(n_segments)]
    target = effect / (1 - effect)
    c = 0.1
    for _ in range(max_steps):
        f = population_effect([generate_levels(case, c, s, months, sigma) for s in shocks])
        if abs(f - effect) < tol:
            return float(c)
        c *= np.sqrt(target / (f / (1 - f)))
    raise RuntimeError(f"no FAO weight found for {case}, effect {effect}")


# ---------------------------------------------------------------- one replication

def score_pair(table, return_forecasts=False):
    """M1 against M0 on one table, exactly as the real test: walk-forward, bootstrap, both pass rules."""
    w0 = V.walk_forward(table, V.ridge_forecaster(F.M0_COLUMNS))
    w1 = V.walk_forward(table, V.ridge_forecaster(F.M1_COLUMNS))
    if not w0.index.equals(w1.index):
        raise ValueError("M0 and M1 were not scored on the same months")
    e0, e1 = ((w["actual"] - w["pred"]).to_numpy() for w in (w0, w1))
    control = V.block_bootstrap_skill(e1, e0, V.CONTROL_LEVEL)
    confirm = V.block_bootstrap_skill(e1, e0, V.CONFIRMATORY_LEVEL)
    out = {"n_test": len(e0), "skill": control["skill"],
           "lo95": control["lo"], "hi95": control["hi"], "lo967": confirm["lo"], "hi967": confirm["hi"],
           "confirmatory_pass": bool(V.confirmatory_pass(confirm["lo"])),
           "control_outcome": V.control_outcome(control["lo"], control["hi"])}
    for name, w in (("m0", w0), ("m1", w1)):
        cov = V.interval_coverage(w["actual"], w["lo80"], w["hi80"])
        out[f"coverage80_{name}"], out[f"width80_{name}"] = cov["coverage"], cov["mean_width"]
        out[f"lam_{name}_median"] = float(w["lam"].median())
    if return_forecasts:
        out["forecasts"] = {"m0": w0, "m1": w1}
    return out


def run_one_replication(case, effect, rep, scale):
    """Simulate world `rep` of `case` with FAO weight `scale`, build the table, score M1 against M0."""
    levels = simulate_series(case, scale, replication_seed(case, rep))
    table = F.design_matrix(levels["price"], levels["fx"], levels["fao"])
    return {"case": case, "effect": effect, "rep": rep, "scale": scale, **score_pair(table)}


# ---------------------------------------------------------------- a cell, saved to disk

def code_hashes():
    """sha256 of the three files a result depends on. Any edit, even a comment, makes saved results stale."""
    root = Path(__file__).resolve().parents[1]
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ("models/power.py", "models/validation.py", "models/features.py")}


def settings():
    """The registered rules, the simulated world and the code that a saved result was computed under."""
    s = {"data_seed": DATA_SEED, "assumed": ASSUMED, "burn_in": BURN_IN,
         "calendar": [str(DRIVER_START), PRICE_OFFSET, str(LAST_MONTH)],
         "long_blocks": [LOW_BLOCK, HIGH_BLOCK], "lags": list(F.LAGS), "m1_columns": F.M1_COLUMNS,
         "initial_window": V.INITIAL_WINDOW, "cv_blocks": V.CV_BLOCKS, "cv_block_len": V.CV_BLOCK_LEN,
         "ridge_grid": V.RIDGE_GRID.tolist(), "interval_quantiles": list(V.INTERVAL_QUANTILES),
         "bootstrap_seed": V.SEED, "boot_block": V.BOOT_BLOCK, "boot_n": V.BOOT_N,
         "control_level": V.CONTROL_LEVEL, "confirmatory_level": V.CONFIRMATORY_LEVEL,
         "code_sha256": code_hashes()}
    return json.loads(json.dumps(s))


def cell_config(case, effect, scale, n_reps):
    """Everything a finished cell depends on. A saved cell is reused or extended only if this matches."""
    config = {"case": case, "case_index": NOISE_CASES.index(case), "effect": effect, "scale": scale,
              "n_reps": n_reps,
              "replication_seed": "SeedSequence([data_seed, 1, case_index, rep]), rep = 0 .. n_reps - 1",
              "settings": settings()}
    return json.loads(json.dumps(config))


def run_cell(case, effect, scale, n_reps, out_dir, workers=1, replicate=run_one_replication):
    """Run replications 0 .. n_reps-1 of one cell, loading whatever is already on disk.

    The table is written first and the config last; the config's n_reps says how many rows are complete.
    A saved cell with fewer replications and otherwise the same config is EXTENDED: only the new
    replication numbers run. Seeds depend on the replication number alone, so the old rows do not change.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{case}__effect{effect:.2f}"                  # not Path.with_suffix: it would treat ".05" as a suffix
    csv, meta, tmp = (out_dir / f"{stem}{ext}" for ext in (".csv", ".json", ".csv.tmp"))
    config = cell_config(case, effect, scale, n_reps)
    done = pd.DataFrame()
    if meta.exists():
        saved = json.loads(meta.read_text())
        if {**saved, "n_reps": n_reps} != config:
            raise ValueError(f"{meta} holds a different config; move it away to rerun")
        if saved["n_reps"] > n_reps:
            raise ValueError(f"{meta} has {saved['n_reps']} replications; asking for fewer is not allowed")
        if not csv.exists():
            raise ValueError(f"{csv} is missing although {meta} exists; move {meta} away to rerun")
        done = pd.read_csv(csv)
        done = done[done["rep"] < saved["n_reps"]]      # rows past the recorded count come from a crash
        if done["rep"].tolist() != list(range(saved["n_reps"])):
            raise ValueError(f"{csv} does not hold replications 0 .. {saved['n_reps'] - 1}")
        if saved["n_reps"] == n_reps:
            return done.reset_index(drop=True)

    one = partial(replicate, case, effect, scale=scale)
    todo = range(len(done), n_reps)
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            rows = list(pool.map(one, todo, chunksize=max(1, len(todo) // (8 * workers))))
    else:
        rows = [one(rep) for rep in todo]
    new = pd.DataFrame(rows)
    records = pd.concat([done, new], ignore_index=True) if len(done) else new
    records = records.sort_values("rep").reset_index(drop=True)
    records.to_csv(tmp, index=False)
    os.replace(tmp, csv)
    meta.with_suffix(".json.tmp").write_text(json.dumps(config, indent=1))
    os.replace(meta.with_suffix(".json.tmp"), meta)
    return pd.read_csv(csv)               # the same types whether computed now or loaded later


# ---------------------------------------------------------------- counting

def mc_se(p, n):
    """Monte Carlo standard error of a rate p from n independent replications."""
    return np.sqrt(p * (1 - p) / n)


def nominal_rates():
    """The rates at effect 0 if the intervals were exact and centred on a true skill of 0 (spec section 4)."""
    tail = (1 - V.CONTROL_LEVEL) / 2
    return {"confirmatory_pass": (1 - V.CONFIRMATORY_LEVEL) / 2,
            "control_above": tail, "control_includes": V.CONTROL_LEVEL, "control_below": tail}


def pass_rates(records):
    """One row per (case, effect): how often each rule fired, with its Monte Carlo standard error."""
    if records.duplicated(["case", "effect", "rep"]).any():
        raise ValueError("a replication is repeated inside a cell")
    rows = []
    for (case, effect), g in records.groupby(["case", "effect"], sort=False):
        n = len(g)
        rates = {"confirmatory_pass": g["confirmatory_pass"].astype(bool).mean(),
                 "control_above": (g["control_outcome"] == "above_zero").mean(),
                 "control_includes": (g["control_outcome"] == "includes_zero").mean(),
                 "control_below": (g["control_outcome"] == "below_zero").mean()}
        row = {"case": case, "effect": effect, "n": n}
        for name, p in rates.items():
            row[name], row[f"{name}_se"] = float(p), float(mc_se(p, n))
        row.update({"rule_of_three": 3 / n, "mean_skill": float(g["skill"].mean()),
                    "sd_skill": float(g["skill"].std()), "coverage80_m0": float(g["coverage80_m0"].mean()),
                    "coverage80_m1": float(g["coverage80_m1"].mean())})
        rows.append(row)
    return pd.DataFrame(rows)
