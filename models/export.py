"""Slice 1, part 4. Step A: the frozen national mutton forecast for the month after the origin, and how it is scored.

Everything here reuses the frozen code (models/features.py, models/validation.py, models/regress/baselines.py); no
fitting rule is written again. docs/preregistrations.md governs:
    origin          the last month with an NSO price (section 0); nothing later reaches a feature
    M0              section 1; ridge penalty by the blocked cross-validation of Amendment 2, items 4-6
    80% interval    point + 10th and 90th percentiles of the 36 inner errors at the chosen penalty (Amendment 2, item 8)
    baselines       Amendment 2, items 1-3; AR(1) inner errors as in Amendment 4, item 21
    published       M0 if check 2.2 found it useful, else the best baseline (Amendment 4, item 20). M1 never.
Step B (the web JSON) will be added to this file later.
"""
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from models import features as F
from models import validation as V
from models.regress import baselines as B

PUBLISHABLE = ("m0",) + B.BASELINES           # M1 is reported in H5 only; it is never forecast here
FORECASTERS = {"m0": V.ridge_forecaster(F.M0_COLUMNS), **B.FORECASTERS}
INTERVAL_METHOD = ("point forecast plus the 10th and 90th percentiles of the 36 inner validation errors "
                   "(actual minus forecast) of the last three 12-month blocks of the training window: for M0 at "
                   "the chosen penalty, for each baseline its own errors on the same 36 months "
                   "(docs/preregistrations.md, Amendment 2, item 8; AR(1) refitted per block: Amendment 4, item 21)")
CODE_USED = ("models/features.py", "models/validation.py", "models/regress/baselines.py")


class Refused(Exception):
    """The freeze would not be what it claims to be (wrong data, wrong code, or a file already frozen)."""


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- the forecast

def forecast_table(price, fx, fao, origin):
    """Training rows (every row up to the origin) and the one target row (origin + 1, y empty).

    price, fx, fao: monthly LEVELS. All three are cut at the origin first, so a month after it cannot reach any
    column, whatever the files hold. The training rows are the H5 table itself (tested equal).
    """
    origin = pd.Period(origin, "M")
    price, fx, fao = (s[s.index <= origin] for s in (price, fx, fao))
    if len(price) == 0 or price.index[-1] != origin:
        raise ValueError(f"the origin {origin} must be the last month with a price (section 0)")
    table = F.design_matrix(price, fx, fao, next_month=True)
    train, new = table.iloc[:-1], table.iloc[[-1]]
    if train.index[-1] != origin or new.index[0] != origin + 1 or not new["y"].isna().all():
        raise ValueError("the table does not end at the origin with one empty target row")
    return train, new


def forecast_models(train, new):
    """One-month forecasts of M0 and the three baselines, each with its 80% interval, in delta-log and in MNT.

    The table holds changes only, so prices in MNT are added by `with_levels`. Every forecast goes through
    validation.forecast_one, the same call the H5 walk-forward made for each test month.
    """
    out = {}
    for name in PUBLISHABLE:
        r = V.forecast_one(train, new, FORECASTERS[name])
        lam = None if r["lam"] is None or np.isnan(r["lam"]) else float(r["lam"])
        out[name] = {"point_dlog": r["pred"], "lo80_dlog": r["lo80"], "hi80_dlog": r["hi80"], "lam": lam,
                     "n_train": len(train)}
    return out


def with_levels(forecasts, origin_price):
    """Add MNT/kg: origin price times exp(change). exp of the point is a median-type forecast, not a mean."""
    return {name: {**f, **{f"{k}_mnt": float(origin_price * math.exp(f[f"{k}_dlog"]))
                           for k in ("point", "lo80", "hi80")}}
            for name, f in forecasts.items()}


# ---------------------------------------------------------------- the H5 result, read from models/out/h5/summary.json

def h5_status(summary, summary_sha256):
    """What H5 and checks 2.1 and 2.2 found, copied from the summary (never typed in)."""
    h5, u = summary["h5"], summary["check_2_2"]
    return {"source": "models/out/h5/summary.json", "summary_sha256": summary_sha256,
            "h5_commit": summary["run"]["git"]["commit"], "h5_run_kind": summary["run"]["kind"],
            "hypothesis": h5["hypothesis"], "role": h5["role"], "outcome": h5["outcome"],
            "skill": h5["skill"], "lo95": h5["lo95"], "hi95": h5["hi95"], "n_test": h5["n_test"],
            "reading": h5["reading"],
            "check_2_2": {"best_baseline": u["best_baseline"], "level": u["level"],
                          "m0": u["models"]["m0"]},
            "check_2_1": {m: summary["check_2_1"][m] for m in PUBLISHABLE},
            "actions": summary["actions"]}


def published_model(summary):
    """Amendment 4, item 20: M0 if check 2.2 found it useful, otherwise the best baseline.

    Refuses if the published model failed check 2.1: the failure table then asks for widened intervals, which
    are not implemented (that would need its own amendment first).
    """
    u = summary["check_2_2"]
    if u["models"]["m0"]["useful"]:
        name, why = "m0", (f"M0 beat the best baseline ({u['best_baseline']}) in check 2.2 with a "
                           f"{u['level']:.0%} interval above zero (Amendment 4, items 19-20)")
    else:
        name, why = u["best_baseline"], ("M0 was not useful in check 2.2, so the best baseline is published "
                                         "(section 3 failure table; Amendment 4, item 20)")
    if name not in PUBLISHABLE:
        raise Refused(f"{name!r} cannot be published")
    if not summary["check_2_1"][name]["passes"]:
        raise Refused(f"the published model {name} failed the 60% coverage check 2.1; the failure table asks for "
                      "widened intervals, which need an amendment before a forecast is frozen")
    return {"name": name, "why": why}


# ---------------------------------------------------------------- writing: a frozen file is never overwritten

def write_frozen(path, payload):
    """Write once, whole or not at all.

    The text goes to a temporary file first (flushed to disk), which is then hard-linked to the final name.
    os.link fails if that name exists, so an existing frozen file is never touched, and a write that breaks
    part-way leaves no half-written file under the final name.
    """
    path = Path(path)
    text = json.dumps(payload, indent=1, ensure_ascii=False, allow_nan=False) + "\n"
    tmp =path.with_name(f"{path.name}.tmp{os.getpid()}")
    try:
        with open(tmp, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
    except FileExistsError:
        raise Refused(f"{path} already exists; a frozen forecast is never overwritten") from None
    finally:
        tmp.unlink(missing_ok=True)
    return text


# ---------------------------------------------------------------- scoring, once the target month is published

def score_frozen(frozen, actual_price_mnt, actual_month):
    """Absolute error and 80% interval hit of each frozen forecast against the actual.

    actual_price_mnt must be built the same way as the target: the national median of all 22 units
    (features.national_median) for the target month. The change is measured from the origin price stored in the
    frozen file, so a later revision of the origin month does not move the score. One month is one draw: a hit
    or a miss says nothing about calibration on its own.
    """
    if str(actual_month) != frozen["target_month"]:
        raise ValueError(f"the actual is for month {actual_month}, the forecast is for {frozen['target_month']}")
    actual = float(actual_price_mnt)
    if not (math.isfinite(actual) and actual > 0):
        raise ValueError(f"the actual price must be a positive number, got {actual_price_mnt!r}")
    actual_dlog = math.log(actual / frozen["origin_price_mnt"])
    models = {}
    for name, f in frozen["forecasts"].items():
        hit = V.interval_coverage([actual_dlog], [f["lo80_dlog"]], [f["hi80_dlog"]])["coverage"] == 1.0
        models[name] = {"abs_error_dlog": abs(actual_dlog - f["point_dlog"]),
                        "abs_error_mnt": abs(actual - f["point_mnt"]), "hit80": bool(hit)}
    return {"target_month": frozen["target_month"], "actual_price_mnt": actual, "actual_dlog": actual_dlog,
            "models": models, "note": "one month: a hit or miss does not test calibration"}
