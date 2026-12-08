"""Freeze the national mutton forecast for the month after the origin, before NSO publishes that month.

    py -I scripts/freeze_forecast.py             THE FREEZE. Needs a clean Git tree. Writes
                                                 models/out/forecasts/mutton_national_<target>.json once; refuses
                                                 if that file exists (a frozen forecast is never overwritten).
    py -I scripts/freeze_forecast.py --preview   the same computation, printed only. Writes nothing; allowed on a
                                                 dirty tree, so new code can be checked before it is committed.

What is frozen: M0 (the published model, Amendment 4, item 20) and the three registered baselines, each with the
80% interval of Amendment 2, item 8, fitted on every row up to the origin. M1 is not forecast. The H5 status is
copied from models/out/h5/summary.json. The freeze refuses unless the data files and the model code are byte for
byte the ones the H5 run evaluated, and the training rows equal the H5 table.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from models import export as E  # noqa: E402
from models import features as F  # noqa: E402


def _load_run_h5():
    """scripts/ is not a package; load the H5 script by path, as tests/test_h5_outputs.py does."""
    spec = importlib.util.spec_from_file_location("run_h5_for_freeze", ROOT / "scripts" / "run_h5.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


H = _load_run_h5()
OUT_DIR = ROOT / "models" / "out" / "forecasts"
H5_DIR = H.OUT
GOOD = {"name_mn": H.HYPOTHESIS["good"], "name_en": "mutton, bone-in", "unit": "MNT/kg",
        "geography": "national median of all 22 units (21 aimags and Ulaanbaatar)"}
OWN_CODE = ("models/export.py", "scripts/freeze_forecast.py")
CHECKED_CODE = E.CODE_USED + ("scripts/run_h5.py",)     # the freeze also runs build_table and load_inputs from it


def target_path(out_dir, target):
    return Path(out_dir) / f"mutton_national_{target}.json"


def in_git_history(path):
    """True if any commit on any branch ever touched `path`. A deleted-then-rerun freeze is refused by this."""
    rel = Path(path).resolve().relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "log", "--all", "--format=%H", "--", rel], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git log failed ({r.returncode}): {r.stderr.strip()}")
    return bool(r.stdout.strip())


def target_of(h5_dir):
    origin = json.loads((Path(h5_dir) / "summary.json").read_text(encoding="utf-8"))["sample"]["origin"]
    return pd.Period(origin, "M") + 1


def freeze(data_dir, h5_dir, out_dir, git, command, require_real=True, preview=False):
    """Every check, then the forecast. Returns the payload; writes it unless preview. Raises E.Refused."""
    raw = (Path(h5_dir) / "summary.json").read_bytes()
    summary = json.loads(raw.decode("utf-8"))
    if require_real and summary["run"]["kind"] != "real":
        raise E.Refused(f"the H5 summary is from a {summary['run']['kind']!r}, not the real run")
    status = E.h5_status(summary, hashlib.sha256(raw).hexdigest())
    published = E.published_model(summary)
    origin = pd.Period(summary["sample"]["origin"], "M")
    target = origin + 1
    path = target_path(out_dir, target)
    if not preview and path.exists():                                     # before any data is read
        raise E.Refused(f"{path} already exists; a frozen forecast is never overwritten")

    inputs, vintage = H.load_inputs(data_dir)
    if (pd.PeriodIndex(inputs["prices"]["month"], freq="M") > origin).any():
        raise E.Refused(f"the prices file already holds the target month {target} (or later): a forecast made "
                        "after the actual is published is not a freeze")
    for name, v in vintage.items():
        if v["sha256"] != summary["data_vintage"][name]["sha256"]:
            raise E.Refused(f"data vintage: {v['file']} is not the file the H5 run evaluated")
    code_vs_h5 = {name: H.compare_hash(ROOT / name, summary["code_sha256"][name]) for name in CHECKED_CODE}
    if "different" in code_vs_h5.values():
        raise E.Refused(f"code: the model code differs from what the H5 run used: {code_vs_h5}")

    h5_table, h5_origin = H.build_table(inputs["prices"], inputs["fx"], inputs["fao"])   # the registered sample
    if h5_origin != origin:
        raise E.Refused(f"the data origin {h5_origin} is not the H5 origin {origin}")
    price = F.national_median(inputs["prices"], H.HYPOTHESIS["good"])
    fx = F.monthly_series(inputs["fx"], H.HYPOTHESIS["fx_column"])
    fao = F.monthly_series(inputs["fao"], H.HYPOTHESIS["fao_column"])
    train, new = E.forecast_table(price, fx, fao, origin)
    if not train.equals(h5_table):
        raise E.Refused("the training rows are not the H5 table")
    forecasts = E.with_levels(E.forecast_models(train, new), float(price[origin]))

    payload = {
        "kind": "frozen one-month forecast",
        "preview": bool(preview),
        "good": GOOD,
        "origin": str(origin), "target_month": str(target), "horizon_months": 1,
        "data_through": str(origin),
        "latest_month_used": {"price": str(origin), "fx": str(target - min(F.LAGS)), "fao": None},
        "latest_month_note": ("price: last month's change (price_lag1). FX: changes at lags 2, 3 and 6 only. FAO is "
                              "in no published model; it only decides which rows exist, as in H5. Every input is "
                              "cut at the origin before the table is built."),
        "origin_price_mnt": float(price[origin]),
        "target_month_in_prices_file": False,
        "target_month_note": ("checked: the local NSO prices file (sha256 in data_vintage) holds no month after the "
                              "origin. Whether NSO had published the target month elsewhere at freeze time is not "
                              "checked by code; the commit time of this file is the evidence of when it was frozen."),
        "published_model": published,
        "not_published": {"m1": "H5 is a negative control; FAO terms stay out of the published forecast "
                                "(Amendment 4, item 20)"},
        "interval": {"level": 0.8, "method": E.INTERVAL_METHOD},
        "forecasts": forecasts,
        "h5_status": status,
        "run": {"commit": git["commit"], "dirty_files": git["dirty_files"],
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "command": command,
                "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
        "data_vintage": vintage,
        "code_sha256": {name: H.sha256(ROOT / name) for name in E.CODE_USED + OWN_CODE},
        "code_vs_h5": code_vs_h5,
        "scoring": ("not scored yet: once NSO publishes the target month, score with models.export.score_frozen "
                    "against the national median of all 22 units"),
    }
    if not preview:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        E.write_frozen(path, payload)
    return payload


def describe(p):
    lines = [f"{'PREVIEW, nothing written' if p['preview'] else 'FROZEN'}: national mutton, origin {p['origin']}, "
             f"target {p['target_month']}, origin price {p['origin_price_mnt']:.0f} MNT/kg",
             f"published: {p['published_model']['name']} ({p['published_model']['why']})",
             f"H5 status (read from {p['h5_status']['source']}): {p['h5_status']['outcome']}, "
             f"skill {p['h5_status']['skill']:+.4f} [{p['h5_status']['lo95']:+.4f}, {p['h5_status']['hi95']:+.4f}]",
             "", f"{'model':<15}{'change':>9}{'lo80':>9}{'hi80':>9}{'MNT/kg':>9}{'lo80':>9}{'hi80':>9}  penalty"]
    for name, f in p["forecasts"].items():
        lam = "" if f["lam"] is None else f"{f['lam']:g}"
        lines.append(f"{name:<15}{f['point_dlog']:+9.4f}{f['lo80_dlog']:+9.4f}{f['hi80_dlog']:+9.4f}"
                     f"{f['point_mnt']:9.0f}{f['lo80_mnt']:9.0f}{f['hi80_mnt']:9.0f}  {lam}")
    return "\n".join(lines)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--preview", action="store_true", help="compute and print only; write nothing")
    args = a.parse_args(argv)
    try:
        git = H.git_state()
    except RuntimeError as err:
        sys.exit(f"refusing: cannot read the Git state, so the forecast could not name its code: {err}")
    if not args.preview and git["dirty_files"]:
        sys.exit("refusing: the Git tree is not clean; commit first so the frozen forecast names its code\n"
                 + "\n".join(git["dirty_files"]))
    command = "scripts/freeze_forecast.py " + " ".join(argv if argv is not None else sys.argv[1:])
    if not args.preview:
        path = target_path(OUT_DIR, target_of(H5_DIR))
        try:
            seen = in_git_history(path)
        except (RuntimeError, ValueError) as err:
            sys.exit(f"refusing: cannot check the Git history of {path}: {err}")
        if seen:
            sys.exit(f"refusing: {path} is in the Git history; a forecast frozen once is never made again")
    try:
        payload = freeze(H.DATA_DIR, H5_DIR, OUT_DIR, git, command.strip(), require_real=True, preview=args.preview)
    except E.Refused as err:
        sys.exit(f"refusing: {err}")
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass
    print(describe(payload))
    if not args.preview:
        print(f"\nwritten to {target_path(OUT_DIR, payload['target_month'])}\n"
              "Commit this file now: until it is committed, nothing records the freeze.")


if __name__ == "__main__":
    main()
