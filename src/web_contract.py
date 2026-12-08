"""Check the website's JSON files against the contract in docs/json_contract.md.

`check_payload(payload)` (the forecast file), `check_events` and `check_map` return a list of problems; an empty
list means the file may be published. The contract started in docs/slice1_plan.md section 7 (part 4); the fields
the page needed on top of it are part of the contract since 2026-12-08.
"""
import math
import re

import numpy as np
import pandas as pd

SCHEMA_VERSION = "1"
N_UNITS = 22
BASELINES = ("seasonal_naive", "last_value", "ar1")
NEVER_PUBLISHED = ("m1",)       # Amendment 4, item 20
CHANGES_IN_QUALITY = 36
PCT_TOL = 0.005                 # percentage points

METADATA_KEYS = ("generated_at", "code_commit", "label", "good", "forecast_origin", "target_month",
                 "horizon_months", "data_vintage", "preregistration", "method", "is_fixture", "model_card",
                 "forecast_note", "forecast_source")
SOURCE_KEYS = ("file", "committed_in", "frozen_at", "scored", "h5_commit")
METHOD_INFO_KEYS = ("model_id", "model_label", "why_chosen", "interval_level", "interval_method")
SERIES_KEYS = ("id", "name_mn", "name_en", "level", "quality", "summary", "history", "forecast", "backtest")
SUMMARY_KEYS = ("n_months", "first_month", "last_month", "latest_price_mnt", "change_1m_pct",
                "forecast_change_pct", "forecast_change_range_pct", "change_rank")
VINTAGE_KEYS = ("table", "source_file", "source_updated", "used_through", "last_month", "sha256")
PREDICTION_KEYS = ("month", "price_mnt", "lo80", "hi80")
NOTE_PHRASES = ("pre-committed", "not a blind test", "anecdote")
FORECAST_ROW_KEYS = ("model_id", "model_label", "price_mnt", "lo80", "hi80", "point_dlog", "lo80_dlog", "hi80_dlog")
FORECAST_KEYS = FORECAST_ROW_KEYS + ("month", "origin_price_mnt", "baselines")
BACKTEST_KEYS = ("n_test_months", "coverage80", "mean_width_mnt", "mean_width_dlog", "skill_vs_last_value",
                 "predictions")
EVALUATION_KEYS = ("n_test_months", "best_baseline", "level", "coverage_floor", "methods", "hypotheses",
                   "not_published")
METHOD_KEYS = ("model_id", "model_label", "published", "mse", "mae", "skill_vs_best_baseline", "ci95", "coverage80")
HYPOTHESIS_KEYS = ("id", "good", "role", "status", "skill", "ci", "ci_level", "n_test_months", "reading",
                   "short_reading", "note")   # `ci` and `ci_level`: Amendment 5, item 33
# registered two-sided interval levels: 96.7% for H1-H3 (a Bonferroni split over three), 95% for the controls
REGISTERED_LEVEL = {"Confirmatory": 1 - 0.1 / 3, "Negative control": 0.95}
NOT_RUN = "not run"
CONFIRMATORY_STATUS = ("supported", "not detected by this design")      # Amendment 3, item 15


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
    """The backtest figures, from the predictions and the prices they were meant to match."""
    actual_price = prices[-len(predictions):]
    actual, predicted = log_changes(prices, predictions)
    held = [r["lo80"] <= a <= r["hi80"] for r, a in zip(predictions, actual_price)]
    return {"n_test_months": len(predictions),
            "coverage80": round(sum(held) / len(held), 3),
            "mean_width_mnt": round(sum(r["hi80"] - r["lo80"] for r in predictions) / len(predictions)),
            # in log change, the unit of the forecast: MNT widths of years with other price levels do not compare
            "mean_width_dlog": round(sum(math.log(r["hi80"] / r["lo80"]) for r in predictions) / len(predictions), 6),
            # skill = 1 - MSE of the method / MSE of "no change", on monthly log changes
            "skill_vs_last_value": round(1 - float(np.sum((actual - predicted) ** 2) / np.sum(actual ** 2)), 3)}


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
    problems += _missing(meta["method"], METHOD_INFO_KEYS, "metadata.method")
    problems += _missing(meta["forecast_source"], SOURCE_KEYS, "metadata.forecast_source")
    if meta["method"].get("interval_level") != 0.8:
        problems.append("metadata.method.interval_level must be 0.8")
    if meta["method"].get("model_id") in NEVER_PUBLISHED:
        problems.append("M1 is never the published model")
    if not isinstance(meta["is_fixture"], bool):
        problems.append("metadata.is_fixture must be true or false")
    if not meta["model_card"]:
        problems.append("metadata.model_card is empty")
    note = str(meta["forecast_note"])
    if not all(phrase in note for phrase in NOTE_PHRASES) or "prospective" in note.lower():
        problems.append(f"metadata.forecast_note must say {NOTE_PHRASES}, and must not say 'prospective'")
    if meta["method"].get("model_label") == meta["method"].get("model_id"):
        problems.append("metadata.method.model_label must be a label, not the id")
    for i, row in enumerate(meta["data_vintage"]):
        problems += _missing(row, VINTAGE_KEYS, f"metadata.data_vintage[{i}]")
        used = row.get("used_through")
        if used is not None and used > meta["forecast_origin"]:
            problems.append(f"metadata.data_vintage[{i}]: the forecast cannot use a month after its origin")
        if meta["is_fixture"] is False and not re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256"))):
            problems.append(f"metadata.data_vintage[{i}].sha256 must be a file hash")
    if not meta["data_vintage"]:
        problems.append("metadata.data_vintage is empty")
    return problems


def _check_methods(evaluation, published):
    methods = evaluation["methods"]
    problems = [p for i, m in enumerate(methods) for p in _missing(m, METHOD_KEYS, f"evaluation.methods[{i}]")]
    if problems:
        return problems
    by_id = {m["model_id"]: m for m in methods}
    if not set(BASELINES) <= set(by_id):
        return [f"evaluation.methods must include the baselines {BASELINES}"]
    best = min(BASELINES, key=lambda name: by_id[name]["mse"])
    if evaluation["best_baseline"] != best:
        problems.append(f"evaluation.best_baseline must be '{best}', the baseline with the lowest MSE")
    for name, m in by_id.items():
        skill, ci = m["skill_vs_best_baseline"], m["ci95"]
        if m["model_label"] == name:
            problems.append(f"{name}: model_label must be a label, not the id")
        if (skill is None) != (ci is None):
            problems.append(f"{name}: a skill and its ci95 come together or not at all")
        elif skill is None:
            # a baseline may have none (H5 did not compute it); a model must be compared
            if name not in BASELINES:
                problems.append(f"{name}: skill and ci95 are required")
        elif name == best:
            problems.append(f"{name} is the best baseline: its skill against itself must be null")
        elif abs(skill - (1 - m["mse"] / by_id[best]["mse"])) > 0.001:
            problems.append(f"{name}: skill does not equal 1 - mse / mse of the best baseline")
        elif not ci[0] <= ci[1]:
            problems.append(f"{name}: ci95 is reversed")
    if [m["model_id"] for m in methods if m["published"]] != [published]:
        problems.append("exactly the published method must be marked published")
    # pre-registration check 2.2 and failure table: M0 is published only if it is useful
    ci = by_id.get("m0", {}).get("ci95")
    if published == "m0":
        if not ci or ci[0] <= 0:
            problems.append("M0 is published but its interval against the best baseline does not lie above zero")
    elif published != best:
        problems.append(f"published method is '{published}' but the best baseline is '{best}'")
    elif ci and ci[0] > 0:
        problems.append("M0 beat the best baseline, so M0 must be the published method")
    if published in by_id and by_id[published]["coverage80"] < evaluation["coverage_floor"]:
        problems.append("the published method is below the coverage floor of check 2.1")
    return problems


def _check_evaluation(evaluation, published):
    problems = _missing(evaluation, EVALUATION_KEYS, "evaluation")
    if problems:
        return problems
    problems += _check_methods(evaluation, published)
    hypotheses = evaluation["hypotheses"]
    if [h.get("id") for h in hypotheses] != ["H1", "H2", "H3", "H4", "H5"]:
        return problems + ["evaluation.hypotheses must list H1 to H5 in order"]
    for h in hypotheses:
        where = f"evaluation.hypotheses[{h['id']}]"
        missing = _missing(h, HYPOTHESIS_KEYS, where)
        if missing:
            problems += missing
        elif h["status"] == NOT_RUN:
            if any(h[k] is not None for k in HYPOTHESIS_KEYS[4:]):
                problems.append(f"{where}: a test that was not run has no result")
        elif not h["status"] or None in (h["skill"], h["ci"], h["ci_level"], h["n_test_months"], h["reading"],
                                         h["short_reading"]):
            problems.append(f"{where}: a run test needs a status, skill, ci, ci_level, n_test_months and readings")
        elif abs(h["ci_level"] - REGISTERED_LEVEL.get(h["role"], -1)) > 0.001:
            problems.append(f"{where}: not the registered interval level of a {h['role']} test")
        elif h["role"] == "Negative control":
            lo, hi = h["ci"]
            expected = "control rule not met" if hi < 0 else "control failed" if lo > 0 else "control passes"
            if h["status"] != expected:
                problems.append(f"{where}: status must be '{expected}' for this interval")
        elif h["status"] not in CONFIRMATORY_STATUS:
            problems.append(f"{where}: status must be one of {CONFIRMATORY_STATUS}")

    # H5 is M1 against M0 on the same months, so it must agree with the method scores
    mse = {m.get("model_id"): m.get("mse") for m in evaluation["methods"]}
    h5 = hypotheses[4]
    if h5.get("skill") is not None and mse.get("m0") and mse.get("m1") is not None:
        if abs(h5["skill"] - (1 - mse["m1"] / mse["m0"])) > 0.001:
            problems.append("evaluation: the H5 skill is not 1 - mse of M1 / mse of M0")
        if h5.get("n_test_months") != evaluation["n_test_months"]:
            problems.append("evaluation: H5 rests on another number of test months")

    unpublished = evaluation["not_published"]
    missing = _missing(unpublished, ("model_id", "model_label", "why"), "evaluation.not_published")
    problems += missing
    if not missing and unpublished["model_label"] == unpublished["model_id"]:
        problems.append("evaluation.not_published.model_label must be a label, not the id")
    return problems


def _check_forecast(s, meta, prices, where):
    f = s["forecast"]
    problems = _missing(f, FORECAST_KEYS, where + ".forecast")
    if problems:
        return problems
    if f["month"] != meta["target_month"]:
        problems.append(f"{where}: forecast month is not the target month")
    if f["origin_price_mnt"] != prices[-1]:
        problems.append(f"{where}: forecast.origin_price_mnt is not the last price of the history")
    if f["model_id"] != meta["method"]["model_id"]:
        problems.append(f"{where}: the forecast is not from the published method")
    if sorted(b.get("model_id") for b in f["baselines"]) != sorted(m for m in BASELINES if m != f["model_id"]):
        return problems + [f"{where}: forecast.baselines must hold the other baselines"]
    for row in [f] + f["baselines"]:
        name = row.get("model_id")
        missing = _missing(row, FORECAST_ROW_KEYS, f"{where}.forecast[{name}]")
        if missing:
            problems += missing
            continue
        if row["model_label"] == name:
            problems.append(f"{where}: {name} model_label must be a label, not the id")
        if not row["lo80"] <= row["price_mnt"] <= row["hi80"]:
            problems.append(f"{where}: {name} needs lo80 <= price <= hi80")
        for dlog, mnt in (("point_dlog", "price_mnt"), ("lo80_dlog", "lo80"), ("hi80_dlog", "hi80")):
            if abs(f["origin_price_mnt"] * math.exp(row[dlog]) - row[mnt]) > 0.5:
                problems.append(f"{where}: {name} {mnt} is not the origin price times exp({dlog})")
    return problems


def _check_backtest(s, months, prices, where):
    """The predictions must cover the last months of the history and agree with the summary figures."""
    problems = _missing(s["backtest"], BACKTEST_KEYS, where + ".backtest")
    if problems:
        return problems
    predictions = s["backtest"]["predictions"]
    broken = [p for i, r in enumerate(predictions) for p in _missing(r, PREDICTION_KEYS, f"{where}.predictions[{i}]")]
    if broken:
        return broken
    n = len(predictions)
    if not 0 < n < len(months) or [r.get("month") for r in predictions] != months[-n:]:
        return [f"{where}: backtest predictions must cover the last months of the history, in order"]
    if any(not r["lo80"] <= r["price_mnt"] <= r["hi80"] for r in predictions):
        return [f"{where}: a backtest prediction needs lo80 <= price <= hi80"]
    expected = backtest_summary(prices, predictions)
    # skill against last value may be left empty: it has no interval
    return [f"{where}: backtest.{key} does not match the predictions" for key, value in expected.items()
            if not (key == "skill_vs_last_value" and s["backtest"][key] is None)
            and abs(s["backtest"][key] - value) > (1 if key == "mean_width_mnt" else 0.001)]


def _check_series(s, meta):
    where = f"series[{s.get('id')}]"
    problems = _missing(s, SERIES_KEYS, where)
    if problems:
        return problems
    problems += _missing(s["summary"], SUMMARY_KEYS, where + ".summary")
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
    quality = zero_change_quality(prices)
    if (abs(s["quality"].get("zero_change_share_36m", -1) - quality["zero_change_share_36m"]) > 1e-4
            or s["quality"].get("n_changes") != quality["n_changes"]):
        problems.append(f"{where}: quality does not match the history")

    summary = s["summary"]
    if summary["latest_price_mnt"] != prices[-1]:
        problems.append(f"{where}: summary.latest_price_mnt is not the last price of the history")
    if (summary["n_months"], summary["first_month"], summary["last_month"]) != (len(months), months[0], months[-1]):
        problems.append(f"{where}: summary months do not match the history")
    # the page calls a change of exactly 0 "unchanged", so a small real change must not be stored as 0
    if (abs(summary["change_1m_pct"] - percent_change(prices[-1], prices[-2])) > PCT_TOL
            or (summary["change_1m_pct"] == 0) != (prices[-1] == prices[-2])):
        problems.append(f"{where}: summary.change_1m_pct does not match the history")

    national = s["id"] == "national"
    if (s["level"] == "national") != national:
        return problems + [f"{where}: only the series 'national' has the level 'national'"]
    if national:
        if s["forecast"] is None or s["backtest"] is None:
            return problems + [f"{where}: the national series needs its forecast and backtest"]
        problems += _check_forecast(s, meta, prices, where) + _check_backtest(s, months, prices, where)
        if problems:
            return problems
        given = [summary["forecast_change_pct"]] + list(summary["forecast_change_range_pct"] or [None, None])
        wanted = [percent_change(s["forecast"][k], prices[-1]) for k in ("price_mnt", "lo80", "hi80")]
        if None in given or any(abs(a - b) > PCT_TOL for a, b in zip(given, wanted)):
            problems.append(f"{where}: summary forecast change or its range does not match the forecast")
    elif any(v is not None for v in (s["forecast"], s["backtest"], summary["forecast_change_pct"],
                                     summary["forecast_change_range_pct"])):
        # the aimag forecast (slice 1 part 3) is not built, so nothing may be published as one
        problems.append(f"{where}: a unit must have no forecast, backtest or forecast change")
    return problems


def check_payload(payload):
    """All problems found in a forecast file (empty list = clean)."""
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
    problems += _check_evaluation(payload["evaluation"], meta["method"]["model_id"])

    series = payload["series"]
    ids = [s.get("id") for s in series]
    units = [s for s in series if s.get("id") != "national"]
    if len(set(ids)) != len(ids) or len(units) != N_UNITS or "national" not in ids:
        return problems + [f"series must hold {N_UNITS} different units and 'national'"]
    series_problems = [p for s in series for p in _check_series(s, meta)]
    if series_problems:
        return problems + series_problems

    national = next(s for s in series if s["id"] == "national")
    evaluation = payload["evaluation"]
    published = next(m for m in evaluation["methods"] if m["published"]) if any(
        m["published"] for m in evaluation["methods"]) else None
    if evaluation["n_test_months"] != national["backtest"]["n_test_months"]:
        problems.append("evaluation.n_test_months is not that of the backtest")
    if published and abs(published["coverage80"] - national["backtest"]["coverage80"]) > 0.001:
        problems.append("the published method's coverage is not that of the backtest")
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


def check_events(payload):
    problems = _missing(payload, ("schema_version", "source_file", "text_status", "card", "events"), "events")
    if not problems and payload["text_status"] not in ("proposed", "approved"):
        problems.append("events.text_status must be 'proposed' or 'approved'")
    return problems


def check_map(payload):
    problems = _missing(payload, ("type", "card", "attribution", "features"), "map")
    if not problems and len(payload["features"]) != N_UNITS:
        problems.append(f"map must have {N_UNITS} features")
    return problems
