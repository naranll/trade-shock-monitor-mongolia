"""The forecast file of the website: it follows the contract and every number in it traces to its source."""
import copy
import hashlib
import importlib.util
import json
import math

import numpy as np
import pandas as pd
import pytest

from conftest import ROOT, load_clean
from src import web_contract, web_data, web_export

PUBLIC = ROOT / "web" / "public" / "data" / "mutton_forecast.v1.json"
MUTTON = web_data.GOOD["name_mn"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def payload():
    return read(PUBLIC)


@pytest.fixture(scope="module")
def frozen():
    return read(web_export.FROZEN)


@pytest.fixture(scope="module")
def summary():
    return read(web_export.H5_SUMMARY)


@pytest.fixture(scope="module")
def mutton():
    prices = load_clean("nso_prices_monthly")
    return prices[prices["good"] == MUTTON]


def national(payload):
    return next(s for s in payload["series"] if s["id"] == "national")


def units(payload):
    return [s for s in payload["series"] if s["id"] != "national"]


def test_the_published_file_follows_the_contract_and_is_not_a_sample(payload):
    assert web_contract.check_payload(payload) == []
    assert payload["metadata"]["is_fixture"] is False


@pytest.mark.needs("clean", "raw")
def test_the_published_file_is_what_the_builder_makes(payload):
    """Guards against hand edits of the JSON. Only the time of the build is taken from the file."""
    built = web_export.build_payload(generated_at=payload["metadata"]["generated_at"])
    assert payload == json.loads(web_data.to_json(built))


# ---------------------------------------------------------------- history against the clean table

def test_histories_equal_the_clean_table(payload, mutton):
    wide = mutton.pivot(index="month", columns="aimag", values="price_mnt").sort_index()
    assert len(units(payload)) == 22
    for s in units(payload):
        assert [h["month"] for h in s["history"]] == wide.index.tolist()
        assert [h["price_mnt"] for h in s["history"]] == wide[s["name_mn"]].tolist()
    assert [h["price_mnt"] for h in national(payload)["history"]] == wide.median(axis=1).tolist()


def test_latest_change_and_zero_change_share_equal_a_recomputation(payload, mutton):
    wide = mutton.pivot(index="month", columns="aimag", values="price_mnt").sort_index()
    change = (wide.iloc[-1] / wide.iloc[-2] - 1) * 100
    share = (wide.diff().iloc[-36:] == 0).mean()
    for s in units(payload):
        assert s["summary"]["change_1m_pct"] == pytest.approx(change[s["name_mn"]], abs=0.0001)
        assert (s["summary"]["change_1m_pct"] == 0) == (change[s["name_mn"]] == 0)
        assert s["quality"]["zero_change_share_36m"] == pytest.approx(share[s["name_mn"]], abs=0.0001)
        assert s["quality"]["n_changes"] == 36


def test_no_aimag_has_a_forecast(payload):
    for s in units(payload):
        assert (s["forecast"], s["backtest"], s["summary"]["forecast_change_pct"]) == (None, None, None)


# ---------------------------------------------------------------- forecast against the frozen file

def test_national_forecast_is_the_frozen_one(payload, frozen):
    f, meta = national(payload)["forecast"], payload["metadata"]
    assert (meta["forecast_origin"], meta["target_month"]) == (frozen["origin"], frozen["target_month"])
    assert f["origin_price_mnt"] == frozen["origin_price_mnt"]
    assert f["model_id"] == frozen["published_model"]["name"] == "m0" and f["model_label"] == "M0"
    rows = {r["model_id"]: r for r in [f] + f["baselines"]}
    assert set(rows) == {"m0", "seasonal_naive", "last_value", "ar1"}             # M1 is not forecast
    for model, row in rows.items():
        source = frozen["forecasts"][model]
        for key, name in (("point", "price_mnt"), ("lo80", "lo80"), ("hi80", "hi80")):
            assert row[f"{key}_dlog"] == source[f"{key}_dlog"]
            assert row[name] == pytest.approx(frozen["origin_price_mnt"] * math.exp(source[f"{key}_dlog"]), rel=1e-12)


def test_the_frozen_file_is_named_with_its_commit(payload):
    source = payload["metadata"]["forecast_source"]
    assert source["file"] == "models/out/forecasts/mutton_national_2026-11.json"
    assert source["committed_in"] == web_export.frozen_commit()
    assert source["scored"] is False


# ---------------------------------------------------------------- evaluation against the H5 outputs

def test_method_scores_are_those_of_the_summary(payload, summary):
    methods = {m["model_id"]: m for m in payload["evaluation"]["methods"]}
    assert set(methods) == set(summary["models"])
    for model, m in methods.items():
        assert (m["mse"], m["mae"]) == (summary["models"][model]["mse"], summary["models"][model]["mae"])
        assert m["coverage80"] == summary["check_2_1"][model]["coverage"]
        scored = summary["check_2_2"]["models"].get(model)
        assert m["skill_vs_best_baseline"] == (scored["skill"] if scored else None)
        assert m["ci95"] == ([scored["lo"], scored["hi"]] if scored else None)
    assert [m["model_id"] for m in methods.values() if m["published"]] == ["m0"]
    assert payload["evaluation"]["best_baseline"] == summary["check_2_2"]["best_baseline"]


def test_h5_is_the_run_result_in_its_own_words_and_h1_to_h4_are_not_run(payload, summary):
    rows = {h["id"]: h for h in payload["evaluation"]["hypotheses"]}
    for ident in ("H1", "H2", "H3", "H4"):
        assert rows[ident]["status"] == "not run" and rows[ident]["skill"] is None
    h5, source = rows["H5"], summary["h5"]
    assert (h5["status"], h5["skill"], h5["ci"]) == ("control passes", source["skill"],
                                                       [source["lo95"], source["hi95"]])
    assert h5["reading"] == source["reading"] and h5["n_test_months"] == source["n_test"]
    # the short line of the small panel must stay within what the full reading says
    assert h5["short_reading"].startswith("No gain detected (weak evidence)")
    assert "weak evidence" in source["reading"] and source["lo95"] <= 0
    assert h5["ci_level"] == source["level"] and all(rows[i]["ci_level"] is None for i in ("H1", "H2", "H3", "H4"))
    # the page says "narrowly": that wording is only right while the interval clears zero by a hair
    assert source["lo95"] < 0 < source["hi95"] < 0.001
    assert h5["note"] == "Narrowly: the upper end of the interval is +0.0007."


def test_hypotheses_are_named_as_registered(payload):
    registered = (ROOT / "docs" / "preregistrations.md").read_text(encoding="utf-8")
    rows = {}
    for cells in ([c.strip() for c in line.split("|")] for line in registered.splitlines()):
        if len(cells) > 5 and cells[1] in {"H1", "H2", "H3", "H4", "H5"}:
            rows.setdefault(cells[1], cells)       # the first table is section 1; amendments add their own later
    for h in payload["evaluation"]["hypotheses"]:
        assert h["good"] == rows[h["id"]][3] and h["role"] == rows[h["id"]][-2], h["id"]
    assert payload["metadata"]["preregistration"]["amendments"] == [1, 2, 3, 4]


def test_backtest_is_the_published_models_saved_predictions(payload, mutton):
    saved = pd.read_csv(web_export.H5_PREDICTIONS)
    saved = saved[saved["model"] == "m0"]
    series = national(payload)
    price = {h["month"]: h["price_mnt"] for h in series["history"]}
    rows = series["backtest"]["predictions"]
    assert [r["month"] for r in rows] == saved["target"].tolist() and len(rows) == 129
    previous = np.array([price[str(pd.Period(r["month"], "M") - 1)] for r in rows])
    for key, column in (("price_mnt", "pred"), ("lo80", "lo80"), ("hi80", "hi80")):
        np.testing.assert_allclose(np.log(np.array([r[key] for r in rows]) / previous), saved[column], atol=1e-12)


def test_the_preregistration_shown_is_the_one_in_force_at_the_freeze(payload):
    """Amendment 5 came after the forecast was frozen, so the page must not list it for the forecast."""
    shown = payload["metadata"]["preregistration"]
    assert shown == web_export.preregistration(web_export.frozen_commit())
    assert shown["amendments"] == [1, 2, 3, 4]
    assert web_export.preregistration("HEAD")["amendments"][:4] == [1, 2, 3, 4]


def test_the_level_shown_is_the_one_in_the_summary(summary, frozen):
    """Check 2.2 and H5 are both at 95%, so only a changed summary shows which of the two is read."""
    changed = copy.deepcopy(summary)
    changed["h5"]["level"] = 0.9
    rows = {h["id"]: h for h in web_export.evaluation(frozen, changed)["hypotheses"]}
    assert rows["H5"]["ci_level"] == 0.9


# ---------------------------------------------------------------- vintage, words and names

def test_data_hashes_are_those_of_the_files(payload):
    load_clean("nso_prices_monthly")                                  # skips on a clone without data
    rows = {v["table"]: v for v in payload["metadata"]["data_vintage"]}
    actual = hashlib.sha256(web_export.PRICES.read_bytes()).hexdigest()
    assert rows["nso_prices_monthly"]["sha256"] == actual
    assert rows["nso_prices_monthly"]["source_updated"] == "2026-11-09"


def test_the_forecast_is_said_to_use_nothing_after_its_origin(payload, frozen):
    """The files on hand reach 2026-11 for FX and FAO; the forecast read September FX and no FAO value."""
    rows = {v["table"]: v for v in payload["metadata"]["data_vintage"]}
    used = frozen["latest_month_used"]
    assert (rows["nso_prices_monthly"]["used_through"], rows["fx_monthly"]["used_through"],
            rows["fao_ffpi_monthly"]["used_through"]) == (used["price"], used["fx"], used["fao"])
    assert (used["price"], used["fx"], used["fao"]) == ("2026-10", "2026-09", None)


def test_forecast_change_range_and_skill_without_interval(payload, frozen):
    series = national(payload)
    last = frozen["origin_price_mnt"]
    f = frozen["forecasts"]["m0"]
    assert series["summary"]["forecast_change_range_pct"] == pytest.approx(
        [(f[k] / last - 1) * 100 for k in ("lo80_mnt", "hi80_mnt")], abs=0.0001)
    assert series["backtest"]["skill_vs_last_value"] is None


def test_the_note_says_when_the_forecast_was_committed(payload, frozen):
    note = payload["metadata"]["forecast_note"]
    assert f"on {frozen['run']['generated_at'][:10]}, after November had ended" in note
    assert "had ended" not in web_export.forecast_note("2026-11", "2026-11-20T00:00:00+00:00")


def test_the_november_wording_follows_the_disclosure(payload):
    note = payload["metadata"]["forecast_note"]
    disclosure = (ROOT / "docs" / "notes" / "forecast_freeze.md").read_text(encoding="utf-8")
    for phrase in ("pre-committed", "official monthly", "not a blind test", "weekly November prices"):
        assert phrase in note and phrase in disclosure, phrase
    assert "One month is an anecdote." in note
    # the disclosure's own sentence, with the month named
    sentence = "It is not a blind test, because weekly November prices were available at freeze time."
    assert sentence in note and sentence in disclosure
    published = [PUBLIC.read_text(encoding="utf-8")] + [
        (ROOT / "web" / "public" / public).read_text(encoding="utf-8-sig") for _, public in web_data.CARDS]
    assert not any("prospective" in text.lower() for text in published)


def test_every_model_has_a_label_and_sentences_use_it(payload):
    meta = payload["metadata"]
    assert meta["method"]["model_label"] == "M0" and "Seasonal naive" in meta["method"]["why_chosen"]
    assert "seasonal_naive" not in meta["method"]["why_chosen"]
    for m in payload["evaluation"]["methods"]:
        assert m["model_label"] == web_export.LABELS[m["model_id"]] != m["model_id"]


def test_cards_are_copies_of_their_sources(payload):
    assert payload["metadata"]["model_card"] == web_data.FORECAST_CARD_PUBLIC
    for source, public in web_data.CARDS:
        copy_ = (ROOT / "web" / "public" / public).read_text(encoding="utf-8-sig")
        assert copy_ == source.read_text(encoding="utf-8"), "run scripts/build_web_data.py"


# ---------------------------------------------------------------- refusals

@pytest.fixture(scope="module")
def inputs():
    load_clean("nso_prices_monthly")
    got = web_export.read_inputs()
    median = got.pop("prices")
    median = web_export.features.national_median(median, MUTTON)
    return {**got, "median": median}


@pytest.mark.parametrize("key, edit, expected", [
    ("frozen", lambda f: f.update(preview=True), "not a frozen forecast"),
    ("frozen", lambda f: f.update(origin_price_mnt=1.0), "origin price"),
    ("summary", lambda s: s["run"].update(kind="dry"), "not from the real run"),
    ("summary", lambda s: s["h5"].update(skill=0.2), "no longer says"),
    ("summary", lambda s: s["models"]["m1"].update(mse=1.0), "MSE of the summary"),
])
def test_inputs_that_do_not_belong_together_are_refused(inputs, key, edit, expected):
    changed = dict(inputs)
    changed[key] = copy.deepcopy(inputs[key])
    edit(changed[key])
    with pytest.raises(web_export.Refused, match=expected):
        web_export.check_inputs(**changed)


def test_the_inputs_as_they_are_pass(inputs):
    web_export.check_inputs(**inputs)


def test_another_price_file_is_refused(inputs):
    with pytest.raises(web_export.Refused, match="newer NSO release"):
        web_export.check_inputs(**{**inputs, "prices_sha256": "0" * 64})


def test_another_summary_file_is_refused(inputs):
    with pytest.raises(web_export.Refused, match="frozen with"):
        web_export.check_inputs(**{**inputs, "summary_sha256": "0" * 64})


def test_the_summary_hash_does_not_depend_on_line_ends():
    assert web_export.summary_hash(b"a\nb\n") == web_export.summary_hash(b"a\r\nb\r\n")


def test_an_h5_output_changed_after_the_freeze_is_refused(monkeypatch):
    answers = {"ls-files": "file", "status": "", "diff": "file"}
    monkeypatch.setattr(web_export, "_git", lambda command, *args: answers.get(command, ""))
    with pytest.raises(web_export.Refused, match="after the forecast was frozen"):
        web_export.require_committed(web_export.H5_SUMMARY, since="abc")


def test_the_builder_holds_both_h5_outputs_to_the_freeze_commit(monkeypatch):
    load_clean("nso_prices_monthly")
    seen = []
    monkeypatch.setattr(web_export, "require_committed", lambda path, since=None: seen.append((path, since)))
    web_export.build_payload("2026-12-08T00:00:00+00:00")
    frozen_in = web_export.frozen_commit()
    assert seen == [(web_export.H5_SUMMARY, frozen_in), (web_export.H5_PREDICTIONS, frozen_in)]


def test_the_builder_checks_its_inputs(monkeypatch):
    load_clean("nso_prices_monthly")

    def refuse(*args):
        raise web_export.Refused("the check ran")
    monkeypatch.setattr(web_export, "check_inputs", refuse)
    with pytest.raises(web_export.Refused, match="the check ran"):
        web_export.build_payload("2026-12-08T00:00:00+00:00")


def test_saved_actuals_that_do_not_match_the_prices_are_refused(inputs):
    predictions = inputs["predictions"].copy()
    predictions.loc[0, "actual"] += 0.01
    with pytest.raises(web_export.Refused, match="not those of the price table"):
        web_export.check_inputs(**{**inputs, "predictions": predictions})


@pytest.mark.parametrize("answers, expected", [
    ({"rev-parse": "true", "log": "abc"}, "shallow clone"),
    ({"log": ""}, "not committed"),
    ({"log": "abc", "status": " M file"}, "uncommitted changes"),
    ({"log": "abc", "status": "", "diff": "file"}, "changed after it was committed"),
])
def test_a_frozen_file_that_is_not_the_committed_one_is_refused(monkeypatch, answers, expected):
    monkeypatch.setattr(web_export, "_git", lambda command, *args: answers.get(command, ""))
    with pytest.raises(web_export.Refused, match=expected):
        web_export.frozen_commit()


@pytest.mark.parametrize("answers, expected", [
    ({"ls-files": ""}, "is not committed"),
    ({"ls-files": "file", "status": " M file"}, "uncommitted changes"),
])
def test_an_h5_output_that_is_not_the_committed_one_is_refused(monkeypatch, answers, expected):
    monkeypatch.setattr(web_export, "_git", lambda command, *args: answers.get(command, ""))
    with pytest.raises(web_export.Refused, match=expected):
        web_export.require_committed(web_export.H5_SUMMARY)


def test_a_widened_range_that_holds_the_same_months_is_refused(inputs):
    predictions = inputs["predictions"].copy()
    held = (predictions["model"] == "m0") & (predictions["lo80"] <= predictions["actual"]) & (
        predictions["actual"] <= predictions["hi80"])
    predictions.loc[held, "hi80"] += 0.05
    with pytest.raises(web_export.Refused, match="mean width"):
        web_export.check_inputs(**{**inputs, "predictions": predictions})


def test_a_range_that_holds_other_months_is_refused(inputs):
    predictions = inputs["predictions"].copy()
    predictions.loc[predictions["model"] == "m0", "lo80"] += 1.0
    with pytest.raises(web_export.Refused, match="coverage"):
        web_export.check_inputs(**{**inputs, "predictions": predictions})


def test_a_forecast_price_that_does_not_follow_from_the_change_is_refused(frozen):
    changed = copy.deepcopy(frozen)
    changed["forecasts"]["m0"]["point_mnt"] += 1
    with pytest.raises(web_export.Refused, match="differs from the frozen file"):
        web_export.national_forecast(changed)


def test_a_unit_with_a_missing_month_or_another_code_is_refused(mutton):
    units_ = web_data.read_units()
    months = sorted(mutton["month"].unique())
    with pytest.raises(web_export.Refused, match="months differ"):
        web_export.unit_series(mutton[mutton["month"] != months[5]], MUTTON, units_, months)
    with pytest.raises(web_export.Refused, match="geo_code"):
        web_export.unit_series(mutton, MUTTON, [{**units_[0], "id": "999"}], months)


def test_nothing_is_written_when_the_export_refuses(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("build_web_data", ROOT / "scripts" / "build_web_data.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    def refuse(generated_at):
        raise web_export.Refused("test")
    monkeypatch.setattr(script, "OUT", tmp_path)
    monkeypatch.setattr(script.web_export, "build_payload", refuse)
    with pytest.raises(SystemExit, match="refused: test"):
        script.main()
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------- the contract catches a broken file

@pytest.mark.parametrize("level, accepted", [(1 - 0.1 / 3, True), (0.95, False)])
def test_a_confirmatory_test_is_shown_at_its_registered_level(payload, level, accepted):
    """H1 to H3 are registered at 96.7%, not at the 95% of the controls."""
    changed = copy.deepcopy(payload)
    next(h for h in changed["evaluation"]["hypotheses"] if h["id"] == "H1").update(
        status="not detected by this design", skill=0.01, ci=[-0.02, 0.04], ci_level=level, n_test_months=100,
        reading="x", short_reading="x")
    problems = web_contract.check_payload(changed)
    assert (problems == []) == accepted, problems

def unit(p, i=3):
    return p["series"][i]


def method(p, model):
    return next(m for m in p["evaluation"]["methods"] if m["model_id"] == model)


def hypothesis(p, ident):
    return next(h for h in p["evaluation"]["hypotheses"] if h["id"] == ident)


@pytest.mark.parametrize("edit, expected", [
    (lambda p: p["metadata"].pop("is_fixture"), "is_fixture"),
    (lambda p: p["metadata"].pop("forecast_source"), "forecast_source"),
    (lambda p: p["metadata"].update(forecast_note="A prospective test, not a blind test."), "prospective"),
    (lambda p: p["metadata"]["method"].update(model_id="m1"), "never the published"),
    (lambda p: p["metadata"]["data_vintage"][0].update(sha256=None), "sha256"),
    (lambda p: unit(p)["history"][5].update(price_mnt=float("nan")), "finite"),
    (lambda p: unit(p)["history"].pop(7), "every month"),
    (lambda p: unit(p)["quality"].update(zero_change_share_36m=0.99), "quality"),
    (lambda p: unit(p)["summary"].update(change_1m_pct=99.0), "change_1m_pct"),
    (lambda p: unit(p)["summary"].update(latest_price_mnt=1.0), "latest_price_mnt"),
    (lambda p: unit(p).update(forecast=copy.deepcopy(p["series"][0]["forecast"])), "must have no forecast"),
    (lambda p: p["series"][0]["history"][5].update(price_mnt=1.0), "median"),     # before the backtest
    (lambda p: p["series"].pop(), "22 different units"),
    (lambda p: p["series"][0].update(forecast=None), "needs its forecast"),
    (lambda p: p["series"][0]["forecast"].update(price_mnt=20900.0), "origin price times exp"),
    (lambda p: p["series"][0]["forecast"].update(origin_price_mnt=1.0), "origin_price_mnt"),
    (lambda p: p["series"][0]["forecast"]["baselines"].pop(), "other baselines"),
    (lambda p: p["series"][0]["forecast"]["baselines"][0].update(lo80=10 ** 9), "lo80 <= price"),
    (lambda p: p["series"][0]["backtest"].update(coverage80=0.999), "backtest.coverage80"),
    (lambda p: p["series"][0]["backtest"].update(skill_vs_last_value=0.999), "backtest.skill_vs_last_value"),
    (lambda p: p["series"][0]["backtest"]["predictions"].pop(4), "last months of the history"),
    (lambda p: p["series"][0]["backtest"]["predictions"][4].update(lo80=10 ** 9), "backtest prediction needs"),
    (lambda p: method(p, "m0").update(ci95=[-0.1, 0.5]), "does not lie above zero"),
    (lambda p: method(p, "m0").update(skill_vs_best_baseline=0.9), "skill does not equal"),
    (lambda p: method(p, "m1").update(skill_vs_best_baseline=None, ci95=None), "are required"),
    (lambda p: method(p, "ar1").update(skill_vs_best_baseline=0.1), "come together"),
    (lambda p: method(p, "m1").update(published=True), "marked published"),
    (lambda p: p["evaluation"].update(best_baseline="ar1"), "best_baseline"),
    (lambda p: p["evaluation"]["hypotheses"].pop(), "H1 to H5"),
    (lambda p: hypothesis(p, "H4").update(skill=0.0), "was not run has no result"),
    (lambda p: hypothesis(p, "H5").update(reading=None), "a run test needs"),
    (lambda p: hypothesis(p, "H5").update(ci=[0.1, 0.2]), "status must be 'control failed'"),
    (lambda p: hypothesis(p, "H5").update(status="supported"), "status must be 'control passes'"),
    (lambda p: p["series"][0].update(level="aimag", forecast=None, backtest=None), "only the series 'national'"),
    (lambda p: unit(p).update(level="national", forecast=copy.deepcopy(p["series"][0]["forecast"])),
     "only the series 'national'"),
    (lambda p: method(p, "m0").update(model_label="m0"), "not the id"),
    (lambda p: p["series"][0]["forecast"]["baselines"][0].update(
        model_label=p["series"][0]["forecast"]["baselines"][0]["model_id"]), "not the id"),
    (lambda p: method(p, "m0").update(coverage80=0.3), "coverage floor"),
    (lambda p: method(p, "m0").update(coverage80=0.9), "not that of the backtest"),
    (lambda p: p["evaluation"].update(n_test_months=500), "not that of the backtest"),
    (lambda p: p["metadata"].update(forecast_note="It is not a blind test."), "forecast_note must say"),
    (lambda p: p["metadata"]["data_vintage"][1].update(used_through="2026-11"), "after its origin"),
    (lambda p: p["series"][0]["backtest"]["predictions"][3].pop("hi80"), "missing 'hi80'"),
    (lambda p: p["series"][0]["summary"].update(forecast_change_range_pct=[0.0, 1.0]), "forecast change or its range"),
    (lambda p: p["series"][0]["backtest"].update(mean_width_dlog=0.5), "backtest.mean_width_dlog"),
    (lambda p: hypothesis(p, "H5").update(ci_level=None), "a run test needs"),
    (lambda p: hypothesis(p, "H5").update(ci_level=0.8), "registered interval level"),
    (lambda p: hypothesis(p, "H1").update(ci_level=0.95), "was not run has no result"),
    (lambda p: hypothesis(p, "H5").update(skill=0.5), "H5 skill is not"),
    (lambda p: hypothesis(p, "H5").update(n_test_months=12), "another number of test months"),
    (lambda p: p["evaluation"]["not_published"].update(model_label="m1"), "not the id"),
    (lambda p: p["evaluation"].update(not_published={}), "evaluation.not_published: missing"),
])
def test_the_check_catches_a_broken_payload(payload, edit, expected):
    broken = copy.deepcopy(payload)
    edit(broken)
    problems = web_contract.check_payload(broken)
    assert any(expected in p for p in problems), problems
