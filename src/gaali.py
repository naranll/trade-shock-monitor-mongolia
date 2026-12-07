"""gaali.mn annual trade extracts: one small function per cleaning step.

Raw input : data/raw/gaali-extracts/*.xlsx   (32 files, read-only, CLAUDE.md rule 1)
Clean out : data/clean/trade_total, trade_by_hs, trade_by_partner, trade_hs_partner (.parquet)

Facts these functions rely on (all shown in docs/session2_report.md section B):
  * a file's TYPE is decided from its header row only (01 total, 02 by goods, 03 by country, 04, 05, 07);
  * the key of a quantity line is (HS code, unit), not HS code alone;
  * HS 9999 appears in 02 and 03 only, never in 05;
  * trade values are thousand USD; 2026 is January-October year-to-date.
"""
import re

import pandas as pd

from . import RAW, CLEAN, xlsx_io

EXTRACT_DIR = RAW / "gaali-extracts"

H_YEAR, H_CODE, H_NAME, H_CTRY, H_CONT, H_CAT = "Он", "Барааны код", "Барааны нэр", "Улс", "Тив", "Ангилал"
H_XV, H_IV, H_UNIT = "Экспорт үнийн дүн", "Импорт үнийн дүн", "Нэгж"
H_XQ, H_IQ = "Экспорт тоо хэмжээ", "Импорт тоо хэмжээ"

NUMERIC = ["exp_qty", "exp_value_kusd", "imp_qty", "imp_value_kusd"]
NUM_RE = re.compile(r"-?\d+(\.\d+)?")
YTD_YEAR = 2026                      # Jan-Oct 2026 in the data we hold
YTD_LABEL = "YTD Jan-Oct"
HOMOGLYPH = {"H": "Н", "K": "К"}     # Latin look-alikes found inside Cyrillic country names
UNCLASSIFIED_HS = "9999"


# ----------------------------------------------------------------------------- step 1: find and classify
def list_extract_files(directory=EXTRACT_DIR):
    """All .xlsx extracts, sorted by name."""
    return sorted(directory.glob("*.xlsx"))


def read_header(path):
    """The header row (row 1) of the first sheet, as a list of trimmed strings."""
    row = pd.read_excel(path, header=None, nrows=1, dtype=str, keep_default_na=False, engine="openpyxl")
    return [str(x).strip() for x in row.iloc[0].tolist()]


def classify_header(header):
    """Names of every file type whose rule this header satisfies. A good rule set returns exactly one."""
    pos = {n: i for i, n in enumerate(header)}
    has = lambda n: n in pos  # noqa: E731
    hits = []
    if header and set(header) == {H_YEAR, H_XV, H_IV}:
        hits.append("01")
    if has(H_CODE) and has(H_NAME) and not has(H_CTRY):
        hits.append("02")
    if has(H_CONT) and has(H_CTRY) and not has(H_CODE):
        hits.append("03")
    if has(H_CTRY) and has(H_CODE) and pos[H_CTRY] < pos[H_CODE] and not has(H_CAT):
        hits.append("04")
    if (has(H_CODE) and has(H_NAME) and has(H_CTRY) and pos[H_CODE] < pos[H_CTRY] and pos[H_NAME] < pos[H_CTRY]
            and not has(H_CAT)):
        hits.append("05")
    if has(H_CAT):
        hits.append("07")
    return hits


def classify_files(files=None):
    """One row per file: detected type (must be exactly one) and the header it was decided from."""
    rows = []
    for f in files or list_extract_files():
        h = read_header(f)
        hits = classify_header(h)
        rows.append({"file": f.name, "types": "+".join(hits) or "NONE", "header": " | ".join(h)})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- step 2: read one file as text
def layout(tp, header):
    """(output column, source column position) pairs for the types we keep. Positions come from the header."""
    p = {n: i for i, n in enumerate(header)}
    if tp == "01":
        return [("year", p[H_YEAR]), ("exp_value_kusd", p[H_XV]), ("imp_value_kusd", p[H_IV])]
    if tp == "02":
        return [("year", p[H_YEAR]), ("hs4", p[H_CODE]), ("hs_name", p[H_NAME]), ("unit", p[H_UNIT]),
                ("exp_qty", p[H_XQ]), ("exp_value_kusd", p[H_XV]), ("imp_qty", p[H_IQ]), ("imp_value_kusd", p[H_IV])]
    if tp == "03":
        # quantity columns are NOT carried over: in 03 they add across HS codes with different units
        return [("year", p[H_YEAR]), ("continent", p[H_CONT]), ("partner", p[H_CTRY]),
                ("exp_value_kusd", p[H_XV]), ("imp_value_kusd", p[H_IV])]
    if tp == "05":
        return [("year", p[H_YEAR]), ("hs4", p[H_CODE]), ("hs_name", p[H_NAME]), ("partner", p[H_CTRY]),
                ("unit", p[H_UNIT]), ("exp_qty", p[H_XQ]), ("exp_value_kusd", p[H_XV]),
                ("imp_qty", p[H_IQ]), ("imp_value_kusd", p[H_IV])]
    raise ValueError(f"type {tp} is not kept (04 and 07 are dropped, see docs/session2_report.md B5)")


def read_extract(path, tp):
    """One file -> DataFrame of TEXT with the columns of `layout`, plus source_file and source_row (Excel row)."""
    grid = xlsx_io.read_grid(path)
    header = [str(x).strip() for x in grid.iloc[0].tolist()]
    out = pd.DataFrame({name: grid.iloc[1:, i].fillna("").str.strip() for name, i in layout(tp, header)})
    out["source_file"] = path.name
    out["source_row"] = grid.index[1:] + 1          # grid index 0 = Excel row 1
    return out.reset_index(drop=True)


def read_all_chunks(tp, classification=None):
    """Read and stack every file of type `tp` (one file per two-year chunk)."""
    cl = classification if classification is not None else classify_files()
    names = cl.loc[cl["types"] == tp, "file"].tolist()
    return pd.concat([read_extract(EXTRACT_DIR / n, tp) for n in names], ignore_index=True)


# ----------------------------------------------------------------------------- step 3: types and sanity
def parse_numbers(df, cols=NUMERIC + []):
    """Strip thousands separators and convert text to float. Fails loudly on any non-numeric text."""
    df = df.copy()
    for c in cols:
        if c not in df:
            continue
        txt = df[c].str.replace(",", "", regex=False)
        bad = txt[~txt.str.fullmatch(NUM_RE.pattern)]
        if len(bad):
            raise ValueError(f"{len(bad)} non-numeric cells in {c}: {bad.head(3).tolist()}")
        df[c] = txt.astype(float)
    return df


def parse_year(df):
    df = df.copy()
    df["year"] = df["year"].astype(int)
    return df


def assert_hs4(df):
    """HS codes are strings of exactly four digits (leading zeros kept)."""
    bad = df.loc[~df["hs4"].str.fullmatch(r"\d{4}"), "hs4"]
    if len(bad):
        raise ValueError(f"{len(bad)} HS codes are not 4 digits: {bad.unique()[:5]}")
    return df


def fix_glyphs(s):
    return "".join(HOMOGLYPH.get(ch, ch) for ch in s)


def fix_partner_glyphs(df):
    """Replace Latin H and K that sit inside Cyrillic country names by Cyrillic Н and К (deterministic, no fuzzy match)."""
    df = df.copy()
    df["partner"] = df["partner"].map(fix_glyphs)
    return df


def add_period_label(df):
    """'full' for complete years, 'YTD Jan-Oct' for 2026 (never compare 2026 to a full year)."""
    df = df.copy()
    df["period_label"] = df["year"].map(lambda y: YTD_LABEL if y == YTD_YEAR else "full")
    return df


def check_unique(df, key):
    dup = df.duplicated(key, keep=False)
    if dup.any():
        raise ValueError(f"{int(dup.sum())} rows share a key {key}: {df.loc[dup, key].head(3).values.tolist()}")
    return df


# ----------------------------------------------------------------------------- step 4: table-specific steps
def drop_blank_unit(df):
    """Drop rows whose unit is blank (8 rows in file 02, about 4 thousand USD, decision of session 3)."""
    return df[df["unit"] != ""].reset_index(drop=True)


def add_same_unit_lines(df):
    """Add lines that share (year, HS code, unit). Quantities are added only inside one unit (rule 4).

    The repeated keys are 2201, 2207 and 3402 (unit litre): two sub-lines of one heading with different numbers.
    `n_lines` says how many source lines were added; `source_rows` keeps all their Excel row numbers.
    """
    key = ["year", "hs4", "unit"]
    g = df.groupby(key, sort=False)
    out = g[NUMERIC].sum().reset_index()
    out["n_lines"] = g.size().values
    out["hs_name"] = g["hs_name"].first().values
    out["source_file"] = g["source_file"].first().values
    out["source_row"] = g["source_row"].min().values
    out["source_rows"] = g["source_row"].agg(lambda s: ";".join(str(x) for x in sorted(s))).values
    return out


def sort_rows(df, key):
    """Chunks are read newest-first in some files; sort so every table is ordered by its key."""
    return df.sort_values(key, kind="stable").reset_index(drop=True)


def flag_unclassified(df):
    """HS 9999 is an unlabelled line with mixed units. Keep it in the by-goods table, flagged."""
    df = df.copy()
    df["unclassified"] = df["hs4"] == UNCLASSIFIED_HS
    return df


def exclude_unclassified(df):
    """Partner-level tables never carry HS 9999 (it is absent from 05; this makes the rule explicit)."""
    return df[df["hs4"] != UNCLASSIFIED_HS].reset_index(drop=True)


# ----------------------------------------------------------------------------- step 5: assemble each clean table
def build_trade_total(classification=None):
    df = read_all_chunks("01", classification)
    df = parse_year(parse_numbers(df))
    df = sort_rows(add_period_label(check_unique(df, ["year"])), ["year"])
    return df[["year", "exp_value_kusd", "imp_value_kusd", "period_label", "source_file", "source_row"]]


def build_trade_by_hs(classification=None):
    df = read_all_chunks("02", classification)
    df = assert_hs4(parse_year(parse_numbers(df)))
    df = drop_blank_unit(df)
    df = add_same_unit_lines(df)
    df = flag_unclassified(check_unique(df, ["year", "hs4", "unit"]))
    df = sort_rows(add_period_label(df), ["year", "hs4", "unit"])
    cols = ["year", "hs4", "hs_name", "unit", "exp_qty", "exp_value_kusd", "imp_qty", "imp_value_kusd", "n_lines",
            "unclassified", "period_label", "source_file", "source_row", "source_rows"]
    return df[cols]


def build_trade_by_partner(classification=None):
    df = read_all_chunks("03", classification)
    df = fix_partner_glyphs(parse_year(parse_numbers(df)))
    df = sort_rows(add_period_label(check_unique(df, ["year", "partner"])), ["year", "partner"])
    return df[["year", "partner", "continent", "exp_value_kusd", "imp_value_kusd", "period_label",
               "source_file", "source_row"]]


def build_trade_hs_partner(classification=None):
    df = read_all_chunks("05", classification)
    df = assert_hs4(parse_year(parse_numbers(df)))
    df = exclude_unclassified(fix_partner_glyphs(df))
    df = sort_rows(add_period_label(check_unique(df, ["year", "hs4", "unit", "partner"])),
                   ["year", "hs4", "unit", "partner"])
    return df[["year", "hs4", "unit", "partner", "exp_qty", "exp_value_kusd", "imp_qty", "imp_value_kusd",
               "period_label", "source_file", "source_row"]]


def write_clean(df, name):
    CLEAN.mkdir(parents=True, exist_ok=True)
    path = CLEAN / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path


def build_all():
    """Classify once, build the four tables, write them. Returns {name: DataFrame}."""
    cl = classify_files()
    tables = {"trade_total": build_trade_total(cl), "trade_by_hs": build_trade_by_hs(cl),
              "trade_by_partner": build_trade_by_partner(cl), "trade_hs_partner": build_trade_hs_partner(cl)}
    for name, df in tables.items():
        write_clean(df, name)
    return tables
