"""The website's reference files (events, map), the unit table and the shared names. Pure functions.

1. events.v1.json    dates and confidence from data/reference/events_log.csv; the text a reader sees comes from
                     src/lookups/event_public_text_proposed.csv.
2. mn_adm1.v1.json   geoBoundaries ADM1 (simplified file), one polygon per NSO unit.
The forecast file is built by src/web_export.py; scripts/build_web_data.py writes all three.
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
CAPITAL_CODE = "511"
GOOD = {"id": "mutton", "name_mn": "Хонины мах, ястай, кг", "name_en": "Mutton, bone-in", "unit": "MNT/kg"}
# the cards the charts link to; copied into web/public/ by scripts/build_web_data.py
CARD_SOURCE = ROOT / "docs" / "cards" / "web_data_flow.md"
CARD_PUBLIC = "cards/web_data_flow.txt"
FORECAST_CARD_SOURCE = ROOT / "docs" / "cards" / "mutton_national_forecast.md"
FORECAST_CARD_PUBLIC = "cards/mutton_national_forecast.txt"
CARDS = ((CARD_SOURCE, CARD_PUBLIC), (FORECAST_CARD_SOURCE, FORECAST_CARD_PUBLIC))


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


def to_json(obj):
    """Compact UTF-8 JSON. allow_nan=False makes a NaN an error instead of invalid JSON."""
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
