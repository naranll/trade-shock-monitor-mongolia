"""Build the three JSON files the website reads. Pure functions; scripts/build_web_data.py writes them.

1. mutton_forecast.sample.v1.json  INVENTED prices and scores, in the shape of the real export (SAMPLE DATA).
2. events.v1.json                  real: dates and confidence from data/reference/events_log.csv; the text a reader
                                   sees comes from src/lookups/event_public_text_proposed.csv.
3. mn_adm1.v1.json                 real: geoBoundaries ADM1 (simplified file), one polygon per NSO unit.

The sample builder reads NO file with real prices: it never opens data/clean/. Nothing is fitted.
"""
import csv
import json

import numpy as np
import pandas as pd

from . import ROOT, RAW
from . import web_contract as contract

LOOKUPS = ROOT / "src" / "lookups"
UNIT_CODES = LOOKUPS / "aimag_geo_code.csv"
POLYGON_MAPPING = ROOT / "data" / "reference" / "aimag_polygon.csv"  # approved by the owner, tests/test_aimag_polygon.py
EVENTS_LOG = ROOT / "data" / "reference" / "events_log.csv"
# PROPOSED: not yet approved by the owner. The log's own notes are working notes with unchecked figures
EVENT_TEXT = LOOKUPS / "event_public_text_proposed.csv"
BOUNDARIES = RAW / "geoboundaries" / "geoBoundaries-MNG-ADM1_simplified.geojson"
CONFIDENCE = ("High", "Medium-High", "Medium", "Low")
SEED = 20261208
CAPITAL_CODE = "511"
GOOD = {"id": "mutton", "name_mn": "Хонины мах, ястай, кг", "name_en": "Mutton, bone-in", "unit": "MNT/kg"}
# the card each chart links to; copied into web/public/ by scripts/build_web_data.py
CARD_SOURCE = ROOT / "docs" / "cards" / "web_data_flow.md"
CARD_PUBLIC = "cards/web_data_flow.txt"
N_TEST_MONTHS = 129
# id, good and role as registered (docs/preregistrations.md). No status: the sample must not invent an outcome.
HYPOTHESES = (("H1", "first-grade flour", "Confirmatory"), ("H2", "sugar (HS 1701)", "Confirmatory"),
              ("H3", "vegetable oil (HS 1512)", "Confirmatory"), ("H4", "loose milk", "Negative control"),
              ("H5", "mutton", "Negative control"))


# ---------------------------------------------------------------- units

def read_units(codes_path=UNIT_CODES, mapping_path=POLYGON_MAPPING):
    """One dict per NSO unit: id (geo_code), name_mn, name_en, shapeISO, level. Fails on any unmatched name."""
    codes = pd.read_csv(codes_path, dtype=str)
    mapping = pd.read_csv(mapping_path, dtype=str, keep_default_na=False)
    merged = codes.merge(mapping, on="nso_name", how="outer", indicator="found", validate="1:1")
    unmatched = merged.loc[merged["found"] != "both", "nso_name"].tolist()
    if unmatched or len(merged) != contract.N_UNITS:
        raise ValueError(f"units and polygons do not match one to one: {unmatched}")
    return [{"id": r.geo_code, "name_mn": r.nso_name, "name_en": r.shapeName, "shape_iso": r.shapeISO,
             "level": "capital" if r.geo_code == CAPITAL_CODE else "aimag"}
            for r in merged.sort_values("geo_code").itertuples()]


# ---------------------------------------------------------------- events

def read_events(path=EVENTS_LOG, text_path=EVENT_TEXT):
    """data/reference/events_log.csv -> list of events. Every row is kept; dates and labels are copied as written.

    Two columns of the log are NOT published: `products_affected` and `notes_what_to_verify`. They are notes to
    the researcher and quote figures that are still unchecked (CLAUDE.md rule 7). The public wording comes from
    `text_path`, which must name exactly the same events.
    """
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with open(text_path, newline="", encoding="utf-8") as f:
        text = {r["event_id"]: r for r in csv.DictReader(f)}
    if sorted(text) != sorted(r["event_id"] for r in rows):
        raise ValueError("the events log and the public text do not name the same events")
    events = []
    for r in rows:
        for side in ("start", "end"):
            label = r[f"{side}_confidence"]
            if r[side] and label not in CONFIDENCE:
                raise ValueError(f"{r['event_id']}: unknown {side} confidence {label!r}")
        events.append({
            "id": r["event_id"], "name": r["event"],
            "start": r["start"], "start_precision": r["start_precision"], "start_confidence": r["start_confidence"],
            "end": r["end"] or None, "end_precision": r["end_precision"] or None,
            "end_confidence": r["end_confidence"] or None,
            "products": text[r["event_id"]]["public_products"],
            "sources": [u.strip() for u in r["source_urls"].split(" ; ")],
            "note": text[r["event_id"]]["public_note"],
        })
    return events


def build_events_file(path=EVENTS_LOG):
    # text_status stays "proposed" until the owner approves EVENT_TEXT; the page prints it on every event
    return {"schema_version": "1", "source_file": "data/reference/events_log.csv", "text_status": "proposed",
            "card": CARD_PUBLIC, "events": read_events(path)}


# ---------------------------------------------------------------- map

def _ring_area(ring):
    x, y = np.asarray(ring, dtype=float).T
    return 0.5 * float(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def _inside(points, ring):
    """Even-odd rule: which of `points` (n x 2) lie inside the closed `ring`."""
    x, y = points[:, 0], points[:, 1]
    result = np.zeros(len(points), dtype=bool)
    for (x1, y1), (x2, y2) in zip(ring[:-1], ring[1:]):
        crosses = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            result ^= crosses & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return result


def label_point(polygon, grid=60, x_scale=0.68):
    """A point well inside a polygon (outer ring first, then holes): the grid point farthest from every edge.

    A plain centroid is not used because Töv surrounds Ulaanbaatar and its centroid falls in the hole.
    x_scale shrinks longitude, because a degree east is shorter than a degree north at this latitude.
    """
    rings = [np.asarray(r, dtype=float) for r in polygon]
    lo, hi = rings[0].min(axis=0), rings[0].max(axis=0)
    gx, gy = np.meshgrid(np.linspace(lo[0], hi[0], grid), np.linspace(lo[1], hi[1], grid))
    points = np.column_stack([gx.ravel(), gy.ravel()])
    inside = _inside(points, rings[0])
    for hole in rings[1:]:
        inside &= ~_inside(points, hole)
    points = points[inside]
    scale = np.array([x_scale, 1.0])
    best = np.full(len(points), np.inf)
    for ring in rings:
        a, b = ring[:-1] * scale, ring[1:] * scale
        ab = b - a
        length2 = np.where((ab ** 2).sum(axis=1) == 0, 1.0, (ab ** 2).sum(axis=1))
        ap = points[:, None, :] * scale - a[None, :, :]
        t = np.clip((ap * ab).sum(axis=2) / length2, 0.0, 1.0)
        best = np.minimum(best, np.linalg.norm(ap - t[:, :, None] * ab, axis=2).min(axis=1))
    return [round(float(v), 3) for v in points[int(np.argmax(best))]]


def _round_ring(ring, digits):
    """Round coordinates and drop points that become identical to the one before."""
    out = []
    for x, y in ring:
        point = [round(x, digits), round(y, digits)]
        if not out or point != out[-1]:
            out.append(point)
    return out


def build_map_file(path=BOUNDARIES, units=None, digits=3):
    """FeatureCollection whose feature `name` is the NSO geo_code. Largest first, so small units draw on top."""
    units = units or read_units()
    by_iso = {u["shape_iso"]: u for u in units}
    source = json.loads(path.read_text(encoding="utf-8"))
    isos = [f["properties"]["shapeISO"] for f in source["features"]]
    if sorted(isos) != sorted(by_iso):
        raise ValueError("boundary file and unit table do not name the same 22 units")
    features = []
    for ft in source["features"]:
        unit = by_iso[ft["properties"]["shapeISO"]]
        geometry = ft["geometry"]
        parts = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        parts = [[_round_ring(ring, digits) for ring in part] for part in parts]
        main = max(parts, key=lambda p: abs(_ring_area(p[0])))
        features.append((sum(abs(_ring_area(p[0])) for p in parts), {
            "type": "Feature",
            "properties": {"name": unit["id"], "name_en": unit["name_en"], "name_mn": unit["name_mn"],
                           "label_point": label_point(main)},
            "geometry": {"type": "MultiPolygon", "coordinates": parts},
        }))
    features.sort(key=lambda item: -item[0])
    return {"type": "FeatureCollection",
            "card": CARD_PUBLIC,
            "attribution": "Administrative boundaries courtesy of geoBoundaries.org (ODbL 1.0; "
                           "source: OpenStreetMap, Wambacher; 2017)",
            "features": [f for _, f in features]}


# ---------------------------------------------------------------- sample forecast

def _sample_history(units, months, rng):
    """INVENTED prices per unit, MNT per kg, rounded to 50. A shared season and drift, own noise, many repeats."""
    n = len(months)
    season = 0.028 * np.sin(2 * np.pi * (np.array([m.month for m in months]) - 2) / 12)
    shared = 0.005 + season + rng.normal(0.0, 0.012, n)
    prices = {}
    for unit in units:
        level = rng.uniform(3000.0, 4200.0) * (1.25 if unit["id"] == CAPITAL_CODE else 1.0)
        carry = rng.uniform(0.05, 0.35)                     # chance that a month repeats the price before
        path, exact = [], level
        for t in range(n):
            exact *= np.exp(shared[t] + rng.normal(0.0, 0.02))
            rounded = float(int(round(exact / 50.0)) * 50)
            path.append(path[-1] if path and rng.random() < carry else rounded)
        prices[unit["id"]] = path
    return prices


def _sample_forecast(prices, level=0.8):
    """Seasonal naive on invented prices: next change = the change of the same month one year earlier.

    The interval uses the 10th and 90th percentile of the last 36 such errors (amendment 2, choice 8).
    Sample data only. The real baselines are part 2 of slice 1 and are not defined here.
    """
    d = np.diff(np.log(np.asarray(prices, dtype=float)))
    errors = d[-36:] - d[-48:-12]
    point = prices[-1] * np.exp(d[-12])
    lo_q, hi_q = np.quantile(errors, [(1 - level) / 2, 1 - (1 - level) / 2])
    lo, hi = min(point * np.exp(lo_q), point), max(point * np.exp(hi_q), point)
    return round(float(point)), round(float(lo)), round(float(hi))


def _sample_backtest(months, prices, n=N_TEST_MONTHS):
    """The same rule walked forward over the last n months: each prediction sees only the months before it."""
    predictions = []
    for t in range(len(prices) - n, len(prices)):
        point, lo, hi = _sample_forecast(prices[:t])
        predictions.append({"month": months[t], "price_mnt": point, "lo80": lo, "hi80": hi})
    return predictions


def _sample_series(unit_id, name_mn, name_en, level, months, prices):
    point, lo, hi = _sample_forecast(prices)
    predictions = _sample_backtest(months, prices)
    return {
        "id": unit_id, "name_mn": name_mn, "name_en": name_en, "level": level,
        "quality": contract.zero_change_quality(prices),
        "summary": {"n_months": len(months), "first_month": months[0], "last_month": months[-1],
                    "latest_price_mnt": prices[-1],
                    "change_1m_pct": round(contract.percent_change(prices[-1], prices[-2]), 2),
                    "forecast_change_pct": round(contract.percent_change(point, prices[-1]), 2),
                    "change_rank": None},
        "history": [{"month": m, "price_mnt": p} for m, p in zip(months, prices)],
        "forecast": {"month": contract.next_month(months[-1]), "price_mnt": point, "lo80": lo, "hi80": hi},
        "backtest": {**contract.backtest_summary(prices, predictions), "predictions": predictions},
    }


def _sample_methods(prices, predictions):
    """National scores. Seasonal naive and last value are computed on the invented series; AR(1) and M0 are made up.

    M0 is made "not useful" (its interval includes zero), so the page shows the path where a baseline is published.
    """
    actual, predicted = contract.log_changes(prices, predictions)
    best = float(np.mean((actual - predicted) ** 2))
    best_mae = float(np.mean(np.abs(actual - predicted)))
    rows = [("seasonal_naive", best, best_mae, None),
            ("last_value", float(np.mean(actual ** 2)), float(np.mean(np.abs(actual))), [-1.6, -0.5]),
            ("ar1", best * 1.22, best_mae * 1.1, [-0.45, -0.03]),
            ("M0", best * 0.97, best_mae * 0.98, [-0.09, 0.14])]
    return [{"name": name, "mse": round(mse, 7), "mae": round(mae, 5),
             "skill_vs_best_baseline": None if ci is None else round(1 - round(mse, 7) / round(best, 7), 3),
             "ci95": ci} for name, mse, mae, ci in rows]


def build_sample_payload(units=None, seed=SEED, origin="2026-10", first="2010-12"):
    """The whole sample file. Same seed, same file. Every price and score in it is made up."""
    units = units or read_units()
    rng = np.random.default_rng(seed)
    periods = pd.period_range(first, origin, freq="M")
    months = periods.strftime("%Y-%m").tolist()
    prices = _sample_history(units, periods, rng)
    national = [float(v) for v in np.median(np.array([prices[u["id"]] for u in units]), axis=0)]

    series = [_sample_series("national", "Улсын медиан", "National median", "national", months, national)]
    series += [_sample_series(u["id"], u["name_mn"], u["name_en"], u["level"], months, prices[u["id"]])
               for u in units]
    ranks = contract.competition_ranks({s["id"]: s["summary"]["change_1m_pct"] for s in series[1:]})
    for s in series[1:]:
        s["summary"]["change_rank"] = ranks[s["id"]]

    return {
        "schema_version": contract.SCHEMA_VERSION,
        "metadata": {
            "is_fixture": True,
            "model_card": CARD_PUBLIC,
            "generated_at": "2026-12-08T00:00:00Z",
            "code_commit": "sample",
            "label": "exploratory",
            "good": GOOD,
            "forecast_origin": origin,
            "target_month": contract.next_month(origin),
            "horizon_months": 1,
            "data_vintage": [{"table": "sample", "source_file": "none: invented values",
                              "source_updated": None, "last_month": origin, "sha256": None}],
            "preregistration": {"version": 1, "amendments": [1, 2], "commit": "sample"},
            "method": {"name": "seasonal_naive",
                       "why_chosen": "Sample: M0 does not beat the best baseline, so the baseline is shown.",
                       "interval_level": 0.8,
                       "interval_method": "Forecast plus the 10th and 90th percentile of the last 36 errors."},
        },
        "evaluation": {"n_test_months": N_TEST_MONTHS,
                       "methods": _sample_methods(national, series[0]["backtest"]["predictions"]),
                       "hypotheses": [{"id": i, "good": g, "role": r, "status": None} for i, g, r in HYPOTHESES]},
        "series": series,
    }


def to_json(obj):
    """Compact UTF-8 JSON. allow_nan=False makes a NaN an error instead of invalid JSON."""
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
