"""Part 1 of slice 1: the power simulation.   py -I scripts/run_power_sim.py [--time 10]

Synthetic data only (docs/notes/power_sim_spec.md). Reads nothing under data/.
    --time N   time N replications on one core (and a short parallel batch), print the extrapolation, save nothing
    (default)  calibrate the FAO weight of every cell, run every cell, save each finished cell to
               --checkpoint-dir (ignored by Git), then write the combined results to --out.
A finished cell is never recomputed: rerunning after a crash continues where it stopped.
"""
import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")       # small matrices: one thread per process, many processes

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from functools import partial  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from models import power as P  # noqa: E402
from models import validation as V  # noqa: E402

DEFAULT_CHECKPOINTS = ROOT / "scratch" / "power_sim"
DEFAULT_OUT = ROOT / "models" / "out" / "power"


def parse(argv):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--time", type=int, default=0, help="time this many replications and stop")
    a.add_argument("--reps", type=int, default=300, help="replications per cell with effect > 0 (spec section 7)")
    a.add_argument("--reps-null", type=int, default=1000, help="replications per effect-0 cell (at least 1000)")
    a.add_argument("--allow-small-null", action="store_true", help="allow fewer than 1000 (smoke tests only)")
    a.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    a.add_argument("--cases", nargs="+", default=list(P.NOISE_CASES), choices=P.NOISE_CASES)
    a.add_argument("--effects", nargs="+", type=float, default=list(P.EFFECTS))
    a.add_argument("--n-long", type=int, default=P.N_LONG, help="months per calibration segment")
    a.add_argument("--n-segments", type=int, default=P.N_SEGMENTS, help="calibration segments")
    a.add_argument("--checkpoint-dir", type=Path, default=DEFAULT_CHECKPOINTS)
    a.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return a.parse_args(argv)


def git_state():
    def run(*cmd):
        return subprocess.run(["git", *cmd], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty_files": run("status", "--porcelain").splitlines()}


def time_it(n, workers):
    """n replications on one core, then 4 x workers in parallel. Prints and returns seconds per replication."""
    t0 = time.perf_counter()
    for rep in range(n):
        P.run_one_replication("normal", 0.0, rep, 0.0)
    serial = (time.perf_counter() - t0) / n
    print(f"{n} replications on one core: {serial * n:.1f} s, {serial:.2f} s each")
    batch = 4 * workers
    t0 = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool:
        list(pool.map(partial(P.run_one_replication, "normal", 0.0, scale=0.0), range(n, n + batch)))
    parallel = (time.perf_counter() - t0) / batch
    print(f"{batch} replications on {workers} processes: {parallel * batch:.1f} s, {parallel:.3f} s each")
    t0 = time.perf_counter()
    P.fao_scale("normal", 0.05)
    print(f"calibrating one cell: {time.perf_counter() - t0:.1f} s")
    return serial, parallel


def calibrate(cases, effects, n_long, n_segments, cache_file):
    """FAO weight c of every (case, effect), cached on disk under a key that includes every setting it depends on."""
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    world = hashlib.sha256(json.dumps(P.settings(), sort_keys=True).encode()).hexdigest()[:16]
    scales = {}
    for case in cases:
        for effect in effects:
            key = f"{case}|{effect!r}|{n_long}|{n_segments}|{world}"
            if key not in cache:
                t0 = time.perf_counter()
                cache[key] = P.fao_scale(case, effect, n_months=n_long, n_segments=n_segments)
                print(f"  c({case}, {effect:.2f}) = {cache[key]:.5f}  ({time.perf_counter() - t0:.1f} s)", flush=True)
                cache_file.write_text(json.dumps(cache, indent=1))
            scales[(case, effect)] = cache[key]
    return scales


def main(argv=None):
    args = parse(argv)
    if args.time:
        time_it(args.time, args.workers)
        return
    if 0.0 in args.effects and args.reps_null < 1000 and not args.allow_small_null:
        sys.exit(f"--reps-null {args.reps_null}: the plan asks for at least 1000 in each effect-0 cell")
    started = time.perf_counter()
    ckpt = args.checkpoint_dir
    ckpt.mkdir(parents=True, exist_ok=True)
    print("calibrating the FAO weight c ...", flush=True)
    scales = calibrate(args.cases, args.effects, args.n_long, args.n_segments, ckpt / "calibration.json")

    cells = []
    for effect in sorted(args.effects):            # effect 0 first: the false-positive rate comes first
        for case in args.cases:
            n = args.reps_null if effect == 0 else args.reps
            t0 = time.perf_counter()
            cells.append(P.run_cell(case, effect, scales[(case, effect)], n, ckpt, workers=args.workers))
            print(f"  {case:16s} effect {effect:.2f}: {n} replications, {time.perf_counter() - t0:.0f} s", flush=True)

    records = pd.concat(cells, ignore_index=True)
    rates = P.pass_rates(records)
    args.out.mkdir(parents=True, exist_ok=True)
    records.to_csv(args.out / "replications.csv", index=False)
    rates.to_csv(args.out / "pass_rates.csv", index=False)
    config = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "command": "py -I scripts/run_power_sim.py " + " ".join(argv if argv is not None else sys.argv[1:]),
              "git": git_state(), "runtime_seconds": round(time.perf_counter() - started, 1),
              "workers": args.workers, "reps": args.reps, "reps_null": args.reps_null,
              "cases": args.cases, "effects": args.effects,
              "data_seed": P.DATA_SEED,
              "replication_seed": "SeedSequence([data_seed, 1, case_index, rep])",
              "calibration_seed": "SeedSequence([data_seed, 2, case_index, segment])",
              "calibration": {"n_long": args.n_long, "n_segments": args.n_segments,
                              "scales": {f"{c}|{e:.2f}": s for (c, e), s in scales.items()}},
              "registered": {"initial_window": V.INITIAL_WINDOW, "boot_block": V.BOOT_BLOCK, "boot_n": V.BOOT_N,
                             "bootstrap_seed": V.SEED, "control_level": V.CONTROL_LEVEL,
                             "confirmatory_level": V.CONFIRMATORY_LEVEL, "ridge_grid": V.RIDGE_GRID.tolist()},
              # every cell was loaded or computed under exactly these settings: run_cell refuses any other
              "settings": P.settings(),
              "nominal_rates_effect0": P.nominal_rates(), "assumed": P.ASSUMED,
              "checkpoint_dir": str(ckpt)}
    (args.out / "config.json").write_text(json.dumps(config, indent=1))
    print(f"done in {config['runtime_seconds']:.0f} s; results in {args.out}")


if __name__ == "__main__":
    main()
