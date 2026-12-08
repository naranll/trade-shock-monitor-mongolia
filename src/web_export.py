"""Slice 1, part 4, step B: the website's forecast file, from real data.

It reads and copies; it fits nothing and chooses nothing. Inputs:
    data/clean/nso_prices_monthly.parquet          price history of the 22 units and their median
    models/out/forecasts/mutton_national_2026-11.json   the frozen forecast (read only, never remade)
    models/out/h5/summary.json, predictions.csv    H5, checks 2.1 and 2.2, and the backtest of M0
Two things come from elsewhere: the NSO update date (Metadata sheet of the source workbook, read only) and the
commits of the pre-registration and of the frozen file (Git).

`build_payload` refuses (raises Refused) if the inputs do not belong together. src/web_contract.py then checks the
result. The slice plan puts this step in models/export.py with output in models/out/web/; it lives here because the
owner asked on 2026-12-08 that models/ and models/out/ stay untouched.
"""
import hashlib
import io
import json
import math
import re
import subprocess

import numpy as np
import pandas as pd

from models import export as freeze
from models import features

from . import RAW, ROOT, web_data
from . import web_contract as contract

PRICES = ROOT / "data" / "clean" / "nso_prices_monthly.parquet"
FROZEN = ROOT / "models" / "out" / "forecasts" / "mutton_national_2026-11.json"
H5_SUMMARY = ROOT / "models" / "out" / "h5" / "summary.json"
H5_PREDICTIONS = ROOT / "models" / "out" / "h5" / "predictions.csv"
PREREGISTRATION = ROOT / "docs" / "preregistrations.md"
SOURCE_DIR = RAW / "statics-center"
UPDATED_FIELD = "Мэдээлэл шинэчилсэн хугацаа"                       # "date the data was updated"

MODELS = ("m0", "m1", "seasonal_naive", "last_value", "ar1")
# the page shows the label and never the id (owner's decision, 2026-12-08)
LABELS = {"m0": "M0", "m1": "M1", "seasonal_naive": "Seasonal naive", "last_value": "Last value", "ar1": "AR(1)"}
# id, good and role as registered (docs/preregistrations.md section 1)
HYPOTHESES = (("H1", "first-grade flour", "Confirmatory"), ("H2", "sugar (HS 1701)", "Confirmatory"),
              ("H3", "vegetable oil (HS 1512)", "Confirmatory"), ("H4", "loose milk", "Negative control"),
              ("H5", "mutton", "Negative control"))
# a control outcome (scripts/run_h5.py) in words
CONTROL_STATUS = {"includes_zero": "control passes", "below_zero": "control rule not met",
                  "above_zero": "control failed"}


class Refused(Exception):
    """The inputs do not belong together, so no file is written."""


def _require(ok, what):
    if not ok:
        raise Refused(what)


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


def require_committed(path, since=None):
    """A result file the page quotes must be tracked, clean and, with `since`, unchanged since that commit."""
    name = path.relative_to(ROOT).as_posix()
    _require(_git("ls-files", "--", name), f"{name} is not committed")
    _require(not _git("status", "--porcelain", "--", name), f"{name} has uncommitted changes")
    if since:
        _require(not _git("diff", "--name-only", since, "HEAD", "--", name),
                 f"{name} changed after the forecast was frozen")


def frozen_commit(path=FROZEN):
    """The commit that added the frozen file. Refuses if it was never committed or has changed since."""
    name = path.relative_to(ROOT).as_posix()
    # in a shallow clone the oldest commit seems to add every file, so the history proves nothing
    _require(_git("rev-parse", "--is-shallow-repository") != "true", "this is a shallow clone: fetch the full history")
    added = _git("log", "--diff-filter=A", "--format=%H", "--", name).split()
    _require(added, f"{name} is not committed: the page could not call it pre-committed")
    _require(not _git("status", "--porcelain", "--", name), f"{name} has uncommitted changes")
    _require(not _git("diff", "--name-only", added[-1], "HEAD", "--", name), f"{name} changed after it was committed")
    return added[-1]


def preregistration(as_of):
    """The pre-registration as in force at commit `as_of`: later amendments did not govern what was frozen there."""
    name = PREREGISTRATION.relative_to(ROOT).as_posix()
    text = _git("show", f"{as_of}:{name}")
    amendments = [int(n) for n in re.findall(r"^### \*{0,2}Amendment (\d+)", text, flags=re.M)]
    return {"version": 1, "amendments": amendments, "commit": _git("log", "-1", "--format=%H", as_of, "--", name)}


def source_updated(file_name, folder=SOURCE_DIR):
    """'2026-11-09' from the Metadata sheet of the NSO workbook (named .csv, really .xlsx); None if not there."""
    path = folder / file_name
    if not path.is_file():
        return None
    table = pd.read_excel(io.BytesIO(path.read_bytes()), sheet_name="Metadata", engine="openpyxl")
    found = table.loc[table.iloc[:, 0] == UPDATED_FIELD]
    return None if found.empty else str(found.iloc[0, 1]).replace(".", "-")


def summary_hash(raw):
    """SHA-256 of the H5 summary with CRLF line ends: the frozen file hashed it on a machine that checks out CRLF."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()


def read_inputs():
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    summary = json.loads(H5_SUMMARY.read_text(encoding="utf-8"))
    return {"frozen": frozen, "summary": summary,
            "predictions": pd.read_csv(H5_PREDICTIONS),
            "prices": pd.read_parquet(PRICES),
            "prices_sha256": hashlib.sha256(PRICES.read_bytes()).hexdigest(),
            "summary_sha256": summary_hash(H5_SUMMARY.read_bytes())}


def check_inputs(frozen, summary, predictions, prices_sha256, summary_sha256, median):
    """Everything that must hold before the numbers may be shown together."""
    _require(frozen["preview"] is False and frozen["kind"] == "frozen one-month forecast", "not a frozen forecast")
    _require(summary["run"]["kind"] == "real", "the H5 summary is not from the real run")
    _require(frozen["h5_status"] == freeze.h5_status(summary, frozen["h5_status"]["summary_sha256"]),
             "the H5 summary no longer says what the frozen file copied from it")
    _require(summary_sha256 == frozen["h5_status"]["summary_sha256"],
             "summary.json is not the file the forecast was frozen with")
    _require(prices_sha256 == frozen["data_vintage"]["prices"]["sha256"] == summary["data_vintage"]["prices"]["sha256"],
             "the price table is not the one the forecast and H5 used (a newer NSO release needs a decision first)")
    _require(frozen["origin"] == summary["sample"]["origin"] == str(median.index[-1]), "origins differ")
    _require(math.isclose(frozen["origin_price_mnt"], median.iloc[-1], rel_tol=1e-12), "origin price differs")
    actual = np.log(median).diff()
    for model in MODELS:
        rows = predictions[predictions["model"] == model]
        months = pd.PeriodIndex(rows["target"], freq="M")
        _require(len(rows) == summary["h5"]["n_test"], f"{model}: wrong number of test months")
        _require(np.allclose(actual.loc[months], rows["actual"], rtol=0, atol=1e-10),
                 f"{model}: the saved actual changes are not those of the price table")
        error = rows["actual"] - rows["pred"]
        held = (rows["lo80"] <= rows["actual"]) & (rows["actual"] <= rows["hi80"])
        for what, value, saved in (
                ("MSE", np.mean(error ** 2), summary["models"][model]["mse"]),
                ("MAE", np.mean(np.abs(error)), summary["models"][model]["mae"]),
                ("coverage", np.mean(held), summary["check_2_1"][model]["coverage"]),
                ("mean width", np.mean(rows["hi80"] - rows["lo80"]), summary["check_2_1"][model]["mean_width"])):
            _require(math.isclose(float(value), saved, rel_tol=1e-9),
                     f"{model}: predictions.csv does not give the {what} of the summary")


# ---------------------------------------------------------------- national forecast and backtest

def _forecast_row(model, f, origin_price):
    """One model's forecast: the log changes as frozen, and MNT per kg computed from the origin price."""
    row = {"model_id": model, "model_label": LABELS[model]}
    for key, name in (("point", "price_mnt"), ("lo80", "lo80"), ("hi80", "hi80")):
        mnt = origin_price * math.exp(f[f"{key}_dlog"])
        _require(math.isclose(mnt, f[f"{key}_mnt"], rel_tol=1e-9), f"{model}: MNT {key} differs from the frozen file")
        row[f"{key}_dlog"] = f[f"{key}_dlog"]
        row[name] = mnt
    return row


def national_forecast(frozen):
    published = frozen["published_model"]["name"]
    price = frozen["origin_price_mnt"]
    return {"month": frozen["target_month"], "origin_price_mnt": price,
            **_forecast_row(published, frozen["forecasts"][published], price),
            "baselines": [_forecast_row(m, frozen["forecasts"][m], price) for m in contract.BASELINES if m != published]}


def national_backtest(model, summary, predictions, median):
    """The published model's walk-forward months, turned into MNT with the price of the month before each."""
    rows = predictions[predictions["model"] == model]
    previous = median.shift(1).loc[pd.PeriodIndex(rows["target"], freq="M")].to_numpy()
    out = [{"month": month, "price_mnt": float(p * math.exp(point)), "lo80": float(p * math.exp(lo)),
            "hi80": float(p * math.exp(hi))}
           for month, p, point, lo, hi in zip(rows["target"], previous, rows["pred"], rows["lo80"], rows["hi80"])]
    figures = contract.backtest_summary(median.tolist(), out)
    figures["coverage80"] = summary["check_2_1"][model]["coverage"]
    figures["mean_width_dlog"] = summary["check_2_1"][model]["mean_width"]
    figures["skill_vs_last_value"] = None       # H5 computed no interval for it, and a skill needs one
    return {**figures, "predictions": out}


# ---------------------------------------------------------------- evaluation

def evaluation(frozen, summary):
    check, published = summary["check_2_2"], frozen["published_model"]["name"]
    methods = []
    for model in MODELS:
        scored = check["models"].get(model)            # H5 gives a skill and interval for M0 and M1 only
        methods.append({
            "model_id": model, "model_label": LABELS[model], "published": model == published,
            "mse": summary["models"][model]["mse"], "mae": summary["models"][model]["mae"],
            "skill_vs_best_baseline": scored["skill"] if scored else None,
            "ci95": [scored["lo"], scored["hi"]] if scored else None,
            "coverage80": summary["check_2_1"][model]["coverage"],
        })

    h5 = summary["h5"]
    hypotheses = []
    for ident, good, role in HYPOTHESES:
        row = {"id": ident, "good": good, "role": role, "status": "not run", "skill": None, "ci": None,
               "ci_level": None, "n_test_months": None, "reading": None, "short_reading": None, "note": None}
        if ident == h5["hypothesis"]:
            row.update(status=CONTROL_STATUS[h5["outcome"]], skill=h5["skill"], ci=[h5["lo95"], h5["hi95"]],
                       ci_level=h5["level"], n_test_months=h5["n_test"], reading=h5["reading"])
            # "narrowly" is a judgement about these numbers; tests/test_web_export.py holds it to them
            if h5["outcome"] == "includes_zero":
                row["note"] = f"Narrowly: the upper end of the interval is {h5['hi95']:+.4f}."
                # for the small panel; the full wording is `reading`
                row["short_reading"] = "No gain detected (weak evidence). Not used in the forecast."
            else:
                row["short_reading"] = h5["reading"]
        hypotheses.append(row)

    return {"n_test_months": h5["n_test"], "best_baseline": check["best_baseline"], "level": check["level"],
            "coverage_floor": summary["check_2_1"]["floor"], "methods": methods, "hypotheses": hypotheses,
            "not_published": {"model_id": "m1", "model_label": LABELS["m1"], "why": frozen["not_published"]["m1"]}}


# ---------------------------------------------------------------- series

def _series(ident, name_mn, name_en, level, months, prices, forecast=None, backtest=None):
    change = contract.percent_change(prices[-1], prices[-2])
    return {
        "id": ident, "name_mn": name_mn, "name_en": name_en, "level": level,
        "quality": contract.zero_change_quality(prices),
        "summary": {"n_months": len(months), "first_month": months[0], "last_month": months[-1],
                    "latest_price_mnt": prices[-1], "change_1m_pct": round(change, 4),
                    "forecast_change_pct": None if forecast is None else
                    round(contract.percent_change(forecast["price_mnt"], prices[-1]), 4),
                    "forecast_change_range_pct": None if forecast is None else
                    [round(contract.percent_change(forecast[k], prices[-1]), 4) for k in ("lo80", "hi80")],
                    "change_rank": None},
        "history": [{"month": m, "price_mnt": p} for m, p in zip(months, prices)],
        "forecast": forecast,
        "backtest": backtest,
    }


def unit_series(prices, good, units, months):
    """History of each unit, as stored in the clean table. No forecast: the aimag forecast (part 3) is not built."""
    rows = prices[prices["good"] == good]
    out = []
    for unit in units:
        own = rows[rows["aimag"] == unit["name_mn"]].sort_values("month")
        _require(own["month"].tolist() == months, f"{unit['name_en']}: months differ from the national series")
        _require(set(own["geo_code"].astype(str)) == {unit["id"]}, f"{unit['name_en']}: geo_code differs")
        out.append(_series(unit["id"], unit["name_mn"], unit["name_en"], unit["level"], months,
                           [float(v) for v in own["price_mnt"]]))
    ranks = contract.competition_ranks({s["id"]: s["summary"]["change_1m_pct"] for s in out})
    for s in out:
        s["summary"]["change_rank"] = ranks[s["id"]]
    return out


# ---------------------------------------------------------------- the file

def forecast_note(target_month, frozen_at):
    """What may and may not be claimed for the frozen month (docs/notes/forecast_freeze.md, disclosure).

    A forecast committed after its month has ended says so: a reader would assume the opposite.
    """
    target = pd.Period(target_month, "M")
    month, day = target.strftime("%B"), frozen_at[:10]
    when = f"on {day}, "
    if pd.Timestamp(day) > target.end_time:
        when += f"after {month} had ended but "
    return (f"The {month} forecast is a one-month pre-committed forecast: it was committed {when}before the official "
            f"monthly {month} figure was known to the project. It is not a blind test, because weekly {month} "
            "prices were available at freeze time. One month is an anecdote.")


def _with_labels(text):
    """Model ids inside a sentence from a result file, replaced by their labels."""
    for model, label in LABELS.items():
        text = re.sub(rf"\b{model}\b", label, text)
    return text


def metadata(frozen, generated_at, price_source):
    published = frozen["published_model"]["name"]
    origin = frozen["origin"]
    used = frozen["latest_month_used"]        # what the forecast read, which can be older than what the file holds
    vintage = [{"table": "nso_prices_monthly", "source_file": price_source,
                "source_updated": source_updated(price_source), "used_through": used["price"],
                "last_month": frozen["data_vintage"]["prices"]["last_month"],
                "sha256": frozen["data_vintage"]["prices"]["sha256"]}]
    for key, table in (("fx", "fx_monthly"), ("fao", "fao_ffpi_monthly")):
        v = frozen["data_vintage"][key]
        vintage.append({"table": table, "source_file": v["file"], "source_updated": None, "used_through": used[key],
                        "last_month": v["last_month"], "sha256": v["sha256"]})
    return {
        "is_fixture": False,
        "model_card": web_data.FORECAST_CARD_PUBLIC,
        "generated_at": generated_at,
        "code_commit": frozen["run"]["commit"],             # the code that made the forecast, not this export
        "label": "exploratory",
        "good": web_data.GOOD,
        "forecast_origin": origin,
        "target_month": frozen["target_month"],
        "horizon_months": frozen["horizon_months"],
        "data_vintage": vintage,
        "preregistration": preregistration(frozen_commit()),
        "method": {"model_id": published, "model_label": LABELS[published],
                   "why_chosen": _with_labels(frozen["published_model"]["why"]),
                   "interval_level": frozen["interval"]["level"],
                   "interval_method": frozen["interval"]["method"]},
        "forecast_note": forecast_note(frozen["target_month"], frozen["run"]["generated_at"]),
        "forecast_source": {"file": FROZEN.relative_to(ROOT).as_posix(), "committed_in": frozen_commit(),
                            "frozen_at": frozen["run"]["generated_at"], "scored": False,
                            "h5_commit": frozen["h5_status"]["h5_commit"]},
    }


def build_payload(generated_at):
    """The whole forecast file. Same inputs and same `generated_at`, same file."""
    frozen_in = frozen_commit()
    for path in (H5_SUMMARY, H5_PREDICTIONS):
        require_committed(path, since=frozen_in)
    inputs = read_inputs()
    frozen, summary, prices = inputs["frozen"], inputs["summary"], inputs["prices"]
    good = frozen["good"]["name_mn"]
    _require(good == web_data.GOOD["name_mn"], "the frozen forecast is for another good")
    median = features.national_median(prices, good)
    check_inputs(frozen, summary, inputs["predictions"], inputs["prices_sha256"], inputs["summary_sha256"], median)

    months = median.index.strftime("%Y-%m").tolist()
    units = web_data.read_units()
    national = _series("national", "Улсын медиан", "National median", "national", months,
                       [float(v) for v in median], forecast=national_forecast(frozen),
                       backtest=national_backtest(frozen["published_model"]["name"], summary, inputs["predictions"],
                                                  median))
    source_files = prices.loc[prices["good"] == good, "source_file"].unique()
    _require(len(source_files) == 1, "the mutton rows come from more than one source file")
    return {
        "schema_version": contract.SCHEMA_VERSION,
        "metadata": metadata(frozen, generated_at, str(source_files[0])),
        "evaluation": evaluation(frozen, summary),
        "series": [national] + unit_series(prices, good, units, months),
    }
