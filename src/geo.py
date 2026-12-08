"""geoBoundaries ADM1 for Mongolia: copy into data/interim, list polygons, map them to NSO names.

Raw input : data/raw/geoboundaries/ (read-only)  ->  COPY in data/interim/geoboundaries/
Nothing here changes a table. The owner approved the mapping; the approved copy is data/reference/aimag_polygon.csv.
"""
import json
import shutil

import pandas as pd

from . import RAW, INTERIM, ROOT

GEO_RAW = RAW / "geoboundaries"
GEO_COPY = INTERIM / "geoboundaries"
LOOKUPS = ROOT / "src" / "lookups"
APPROVED_MAPPING = ROOT / "data" / "reference" / "aimag_polygon.csv"

# The mapping as first proposed (approved unchanged), written from knowledge of Mongolian place names (NOT from a file). Confidence says how sure.
# The NSO spellings are the ones in the price panel (checked in assert below via `check_mapping`).
PROPOSED = [
    # shapeName,   shapeISO,  NSO name,       confidence, note
    ("Arkhangai", "MN-073", "Архангай", "high", ""),
    ("Bayan-Ölgii", "MN-071", "Баян-Өлгий", "high", ""),
    ("Bayankhongor", "MN-069", "Баянхонгор", "high", ""),
    ("Bulgan", "MN-067", "Булган", "high", ""),
    ("Darkhan-Uul", "MN-037", "Дархан-Уул", "high", ""),
    ("Dornod", "MN-061", "Дорнод", "high", ""),
    ("Dornogovi", "MN-063", "Дорноговь", "high", ""),
    ("Dundgovi", "MN-059", "Дундговь", "high", ""),
    ("Govi-Altai", "MN-065", "Говь-Алтай", "high", ""),
    ("Govisumber", "MN-064", "Говьсүмбэр", "medium", "NSO writes one word; other sources write Govi-Sumber"),
    ("Hovsgel", "MN-041", "Хөвсгөл", "medium", "ASCII spelling without ö; ISO 3166-2 code MN-041 is Khövsgöl"),
    ("Khentii", "MN-039", "Хэнтий", "high", ""),
    ("Khovd", "MN-043", "Ховд", "high", ""),
    ("Orkhon", "MN-035", "Орхон", "high", "split from Selenge in 1994; present in this 2017 boundary"),
    ("Selenge", "MN-049", "Сэлэнгэ", "high", ""),
    ("Sükhbaatar", "MN-051", "Сүхбаатар", "high", "the AIMAG; not the town Sükhbaatar in Selenge"),
    ("Töv", "MN-047", "Төв", "high", "surrounds Ulaanbaatar; the capital Zuunmod is a town inside this polygon"),
    ("Ulaanbaatar", "MN-1", "Улаанбаатар", "high", "NSO price panel keeps UB as a separate 'capital' row, not an aimag"),
    ("Uvs", "MN-046", "Увс", "high", ""),
    ("Zavkhan", "MN-057", "Завхан", "high", ""),
    ("Ömnögovi", "MN-053", "Өмнөговь", "high", ""),
    ("Övörkhangai", "MN-055", "Өвөрхангай", "high", ""),
]


def copy_geoboundaries():
    """Copy every geoBoundaries file into data/interim/geoboundaries/ (raw stays untouched)."""
    GEO_COPY.mkdir(parents=True, exist_ok=True)
    for f in GEO_RAW.iterdir():
        shutil.copy2(f, GEO_COPY / f.name)
    return sorted(p.name for p in GEO_COPY.iterdir())


def _n_points(geom):
    def count(c):
        return len(c) if c and isinstance(c[0][0], (int, float)) else sum(count(x) for x in c)
    return count(geom["coordinates"])


def read_polygons(name="geoBoundaries-MNG-ADM1.geojson", directory=GEO_COPY):
    """One row per feature: names, ISO code, geometry type, number of parts and points."""
    gj = json.loads((directory / name).read_text(encoding="utf-8"))
    rows = []
    for ft in gj["features"]:
        g = ft["geometry"]
        parts = 1 if g["type"] == "Polygon" else len(g["coordinates"])
        rows.append({**{k: ft["properties"][k] for k in ("shapeName", "shapeISO", "shapeID")},
                     "geometry_type": g["type"], "parts": parts, "points": _n_points(g)})
    return pd.DataFrame(rows).sort_values("shapeISO").reset_index(drop=True)


def proposed_mapping():
    return pd.DataFrame(PROPOSED, columns=["shapeName", "shapeISO", "nso_name", "confidence", "note"])


def check_mapping(polygons, mapping, nso_names):
    """Every polygon mapped once, every NSO name used once, ISO codes agree. Returns problems (empty = clean)."""
    problems = []
    m = mapping.merge(polygons[["shapeName", "shapeISO"]], on="shapeName", how="outer", suffixes=("", "_poly"),
                      indicator="where")
    problems += [f"polygon/mapping mismatch: {r.shapeName}" for r in m.itertuples() if r.where != "both"]
    problems += [f"ISO differs for {r.shapeName}" for r in m.itertuples() if r.where == "both" and r.shapeISO != r.shapeISO_poly]
    if mapping["nso_name"].duplicated().any():
        problems.append("an NSO name is used twice")
    problems += [f"NSO name not in panel: {n}" for n in mapping["nso_name"] if n not in set(nso_names)]
    problems += [f"NSO name without polygon: {n}" for n in set(nso_names) - set(mapping["nso_name"])]
    return problems


def approval_failures(mapping, panel_names, file_isos):
    """The owner's condition for the aimag mapping, row by row. Returns the failures (empty = passes).

    mapping     : table with nso_name and shapeISO
    panel_names : one name per unit of nso_prices_monthly (repeats kept, so a doubled unit shows)
    file_isos   : one shapeISO per feature of a geoBoundaries file
    """
    panel_names, file_isos = list(panel_names), list(file_isos)
    names, isos = list(mapping["nso_name"]), list(mapping["shapeISO"])
    failures = []
    for row, (name, iso) in enumerate(zip(names, isos), start=2):          # row 1 of the CSV is the header
        if panel_names.count(name) != 1:
            failures.append(f"row {row}: nso_name {name!r} appears {panel_names.count(name)} times in the panel units")
        if file_isos.count(iso) != 1:
            failures.append(f"row {row}: shapeISO {iso!r} appears {file_isos.count(iso)} times in the boundary file")
        if isos.count(iso) != 1:
            failures.append(f"row {row}: shapeISO {iso!r} is used by {isos.count(iso)} rows")
    for unit in sorted(set(panel_names)):
        if names.count(unit) != 1:
            failures.append(f"panel unit {unit!r} is used {names.count(unit)} times in the mapping")
    if len(set(panel_names)) != 22:
        failures.append(f"the panel has {len(set(panel_names))} units, not 22")
    return failures
