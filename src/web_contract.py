"""Check a web forecast payload against the JSON contract of docs/slice1_plan.md section 7 (part 4).

`check_payload(payload)` returns a list of problems; an empty list means the file may be published.
It works on the sample fixture now and is meant to be reused by the real export later.

Fields that the contract does not have yet are marked PROPOSED (see docs/notes/web_architecture.md).
"""
import math
import re

import numpy as np
import pandas as pd

SCHEMA_VERSION = "1"
N_UNITS = 22
BASELINES = ("seasonal_naive", "last_value", "ar1")
CHANGES_IN_QUALITY = 36
PCT_TOL = 0.005                 # the summary percentages are stored with 2 decimals

METADATA_KEYS = ("generated_at", "code_commit", "label", "good", "forecast_origin", "target_month",
                 "horizon_months", "data_vintage", "preregistration", "method",
                 "is_fixture")                                                          # PROPOSED
SERIES_KEYS = ("id", "name_mn", "level", "quality", "history", "forecast", "backtest",
               "name_en", "summary")                                                    # PROPOSED
SUMMARY_KEYS = ("n_months", "first_month", "last_month", "latest_price_mnt", "change_1m_pct",
                "forecast_change_pct", "change_rank")
VINTAGE_KEYS = ("table", "source_file", "source_updated", "last_month", "sha256")
BACKTEST_KEYS = ("n_test_months", "coverage80", "mean_width_mnt", "skill_vs_last_value")
METHOD_KEYS = ("name", "mse", "mae", "skill_vs_best_baseline", "ci95")


def next_month(month):
    return str(pd.Period(month, freq="M") + 1)


def percent_change(new, old):
    return (new / old - 1.0) * 100.0


def zero_change_quality(prices, n_changes=CHANGES_IN_QUALITY):
    """Share of the last `n_changes` month-on-month changes where the price is exactly unchanged."""
    changes = [b == a for a, b in zip(prices[:-1], prices[1:])][-n_changes:]
    return {"zero_change_share_36m": round(sum(changes) / len(changes), 4), "n_changes": len(changes)}


def competition_ranks(values):
    """{id: rank}. 1 = largest value; equal values share the better rank (1, 1, 3)."""
    ordered = sorted(values.values(), reverse=True)
    return {key: ordered.index(value) + 1 for key, value in values.items()}


def log_changes(prices, predictions):
    """(actual, predicted) monthly log changes over the backtest months, which end where the history ends."""
    p = np.asarray(prices, dtype=float)
    n = len(predictions)
    previous = p[-n - 1:-1]
    return np.log(p[-n:] / previous), np.log(np.array([r["price_mnt"] for r in predictions], dtype=float) / previous)


def backtest_summary(prices, predictions):
    """The four backtest figures, from the predictions and the prices they were meant to match."""
    actual_price = prices[-len(predictions):]
    actual, predicted = log_changes(prices, predictions)
    held = [r["lo80"] <= a <= r["hi80"] for r, a in zip(predictions, actual_price)]
    return {"n_test_months": len(predictions),
            "coverage80": round(sum(held) / len(held), 3),
            "mean_width_mnt": round(sum(r["hi80"] - r["lo80"] for r in predictions) / len(predictions)),
            # skill = 1 - MSE of the method / MSE of "no change", on monthly log changes
            "skill_vs_last_value": round(1 - float(np.sum((actual - predicted) ** 2) / np.sum(actual ** 2)), 3)}


def _check_backtest(s, months, prices, where):
    """PROPOSED field: optional, but if it is there it must agree with the history and the summary figures."""
    predictions = s["backtest"].get("predictions")
    if predictions is None:
        return []
    n = len(predictions)
    if not 0 < n < len(months) or [r.get("month") for r in predictions] != months[-n:]:
        return [f"{where}: backtest predictions must cover the last months of the history, in order"]
    if any(not r["lo80"] <= r["price_mnt"] <= r["hi80"] for r in predictions):
        return [f"{where}: a backtest prediction needs lo80 <= price <= hi80"]
    expected = backtest_summary(prices, predictions)
    return [f"{where}: backtest.{key} does not match the predictions" for key, value in expected.items()
            if abs(s["backtest"][key] - value) > (1 if key == "mean_width_mnt" else 0.001)]


def _missing(obj, keys, where):
    return [f"{where}: missing '{k}'" for k in keys if k not in obj]


def _non_finite(node, where="payload"):
    """Paths of every NaN or infinity (JSON has no such value, so a browser would reject the file)."""
    if isinstance(node, float) and not math.isfinite(node):
        return [f"{where}: not a finite number"]
    if isinstance(node, dict):
        return [p for k, v in node.items() for p in _non_finite(v, f"{where}.{k}")]
    if isinstance(node, list):
        return [p for i, v in enumerate(node) for p in _non_finite(v, f"{where}[{i}]")]
    return []


def _check_metadata(meta):
    problems = _missing(meta, METADATA_KEYS, "metadata")
    if problems:
        return problems
    if meta["label"] != "exploratory":
        problems.append("metadata.label must be 'exploratory'")
    problems += _missing(meta["good"], ("id", "name_mn", "name_en", "unit"), "metadata.good")
    if meta["good"].get("unit") != "MNT/kg":
        problems.append("metadata.good.unit must be 'MNT/kg'")
    if meta["horizon_months"] != 1 or meta["target_month"] != next_month(meta["forecast_origin"]):
        problems.append("target_month must be one month after forecast_origin")
    problems += _missing(meta["preregistration"], ("version", "amendments", "commit"), "metadata.preregistration")
    problems += _missing(meta["method"], ("name", "why_chosen", "interval_level", "interval_method"), "metadata.method")
    if meta["method"].get("interval_level") != 0.8:
        problems.append("metadata.method.interval_level must be 0.8")
    if not isinstance(meta["is_fixture"], bool):
        problems.append("metadata.is_fixture must be true or false")
    for i, row in enumerate(meta["data_vintage"]):
        problems += _missing(row, VINTAGE_KEYS, f"metadata.data_vintage[{i}]")
        # a sample file has no source file, so it has no hash; a real export must have one
        if meta["is_fixture"] is False and not re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256"))):
            problems.append(f"metadata.data_vintage[{i}].sha256 must be a file hash")
    if not meta["data_vintage"]:
        problems.append("metadata.data_vintage is empty")
    return problems


def _check_evaluation(evaluation, method_name):
    problems = _missing(evaluation, ("n_test_months", "methods"), "evaluation")
    if problems:
        return problems
    for i, m in enumerate(evaluation["methods"]):
        problems += _missing(m, METHOD_KEYS, f"evaluation.methods[{i}]")
    if problems:
        return problems
    hypotheses = evaluation.get("hypotheses")                                           # PROPOSED, optional
    if hypotheses is not None and [h.get("id") for h in hypotheses] != ["H1", "H2", "H3", "H4", "H5"]:
        problems.append("evaluation.hypotheses must list H1 to H5 in order")
    methods = {m["name"]: m for m in evaluation["methods"]}
    if not set(BASELINES) <= set(methods):
        return problems + [f"evaluation.methods must include the baselines {BASELINES}"]
    best = min(BASELINES, key=lambda name: methods[name]["mse"])
    for name, m in methods.items():
        skill, ci = m["skill_vs_best_baseline"], m["ci95"]
        if name == best:
            if skill is not None or ci is not None:
                problems.append(f"{name} is the best baseline: its skill against itself must be null")
            continue
        if skill is None or ci is None:
            problems.append(f"{name}: skill and ci95 are required")
        elif abs(skill - (1 - m["mse"] / methods[best]["mse"])) > 0.001:
            problems.append(f"{name}: skill does not equal 1 - mse / mse of the best baseline")
        elif not ci[0] <= ci[1]:
            problems.append(f"{name}: ci95 is reversed")
    # pre-registration check 2.2 and failure table: M0 is published only if it is useful
    if method_name == "M0":
        if "M0" not in methods or not methods["M0"]["ci95"] or methods["M0"]["ci95"][0] <= 0:
            problems.append("M0 is published but its interval against the best baseline does not lie above zero")
    elif method_name != best:
        problems.append(f"published method is '{method_name}' but the best baseline is '{best}'")
    return problems


def _check_series(s, meta):
    where = f"series[{s.get('id')}]"
    problems = _missing(s, SERIES_KEYS, where)
    if problems:
        return problems
    problems += _missing(s["summary"], SUMMARY_KEYS, where + ".summary")
    problems += _missing(s["backtest"], BACKTEST_KEYS, where + ".backtest")
    problems += _missing(s["forecast"], ("month", "price_mnt", "lo80", "hi80"), where + ".forecast")
    if problems:
        return problems
    months = [h["month"] for h in s["history"]]
    prices = [h["price_mnt"] for h in s["history"]]
    if len(months) < CHANGES_IN_QUALITY + 1:
        return [f"{where}: history is too short"]
    expected = pd.period_range(months[0], months[-1], freq="M").strftime("%Y-%m").tolist()
    if months != expected or months[-1] != meta["forecast_origin"]:
        problems.append(f"{where}: history must have every month, ending at the forecast origin")
    if any(p is None or not p > 0 for p in prices):
        return problems + [f"{where}: a price is empty or not positive"]
    f = s["forecast"]
    if f["month"] != meta["target_month"]:
        problems.append(f"{where}: forecast month is not the target month")
    if not f["lo80"] <= f["price_mnt"] <= f["hi80"]:
        problems.append(f"{where}: needs lo80 <= price <= hi80")
    quality = zero_change_quality(prices)
    if (abs(s["quality"].get("zero_change_share_36m", -1) - quality["zero_change_share_36m"]) > 1e-4
            or s["quality"].get("n_changes") != quality["n_changes"]):
        problems.append(f"{where}: quality does not match the history")
    problems += _check_backtest(s, months, prices, where)
    summary = s["summary"]
    if summary.get("latest_price_mnt") != prices[-1]:
        problems.append(f"{where}: summary.latest_price_mnt is not the last price of the history")
    if (summary["n_months"], summary["first_month"], summary["last_month"]) != (len(months), months[0], months[-1]):
        problems.append(f"{where}: summary months do not match the history")
    if abs(summary["change_1m_pct"] - percent_change(prices[-1], prices[-2])) > PCT_TOL:
        problems.append(f"{where}: summary.change_1m_pct does not match the history")
    if abs(summary["forecast_change_pct"] - percent_change(f["price_mnt"], prices[-1])) > PCT_TOL:
        problems.append(f"{where}: summary.forecast_change_pct does not match the forecast")
    return problems


def check_payload(payload):
    """All problems found in a payload (empty list = clean)."""
    problems = _missing(payload, ("schema_version", "metadata", "evaluation", "series"), "payload")
    if problems:
        return problems
    problems += _non_finite(payload)
    if payload["schema_version"] != SCHEMA_VERSION:
        problems.append(f"schema_version must be '{SCHEMA_VERSION}'")
    meta = payload["metadata"]
    meta_problems = _check_metadata(meta)
    if meta_problems:
        return problems + meta_problems
    problems += _check_evaluation(payload["evaluation"], meta["method"]["name"])

    series = payload["series"]
    ids = [s.get("id") for s in series]
    units = [s for s in series if s.get("id") != "national"]
    if len(set(ids)) != len(ids) or len(units) != N_UNITS or "national" not in ids:
        return problems + [f"series must hold {N_UNITS} different units and 'national'"]
    series_problems = [p for s in series for p in _check_series(s, meta)]
    if series_problems:
        return problems + series_problems

    national = next(s for s in series if s["id"] == "national")
    table = pd.DataFrame({s["id"]: {h["month"]: h["price_mnt"] for h in s["history"]} for s in units})
    median = table.median(axis=1).to_dict()
    if table.isna().any().any() or any(abs(h["price_mnt"] - median.get(h["month"], -1)) > 0.5
                                       for h in national["history"]):
        problems.append("national history is not the median of the 22 units")
    ranks = competition_ranks({s["id"]: s["summary"]["change_1m_pct"] for s in units})
    problems += [f"series[{s['id']}]: wrong change_rank" for s in units if s["summary"]["change_rank"] != ranks[s["id"]]]
    if national["summary"]["change_rank"] is not None:
        problems.append("national must have no change_rank")
    return problems
