"""NSO monthly average prices of 43 goods by aimag -> data/clean/nso_prices_monthly.parquet.

Raw input : data/raw/statics-center/ГОЛ НЭРИЙН ЗАРИМ БАРААНЫ ДУНДАЖ ҮНЭ ... .csv
            (named .csv but really an .xlsx workbook; prices are Mongolian tugrik, monthly, updated 2026-11-09)
Rules protected: 1 (raw read-only), 4 (units: the unit is kept per good, goods are never mixed),
                 7 (every site number traces to data/clean/).
"""
import re

import pandas as pd

from . import RAW, CLEAN, ROOT, xlsx_io

# Unit as STATED in the good's own label. Blank = the label does not say (we do not guess).
UNIT = {
    "Цагаан будаа, кг": "кг", "Шар будаа, задгай, кг, импортын": "кг",
    "Гурил, 1-р зэрэг, савласан, кг, дотоодын үйлдвэрийн": "кг", "Гурил, 2-р зэрэг, савласан, кг, дотоодын үйлдвэрийн": "кг",
    "Талх, зүсээгүй, ш": "ш", "Үхрийн мах, ястай, кг": "кг", "Үхрийн мах, гуяны цул, кг": "кг",
    "Хонины мах, ястай, кг": "кг", "Ямааны мах, ястай, кг": "кг", "Тахианы мах, гуя, кг, импортын": "кг",
    "Адууны мах, ястай, кг": "кг", "Сүү, үнээний, задгай, л": "л", "Сүү, савласан, хайрцагтай, 1 л, дотоодын үйлдвэрийн": "1 л",
    "Тараг, задгай, 1 л": "1 л", "Өндөг, ш, дотоодын": "ш", "Ургамлын тос, 1 л, импортын": "1 л",
    "Мандарин, кг, импортын": "кг", "Алим, шар, кг, импортын": "кг", "Үзэм, кг, импортын": "кг",
    "Байцаа, кг, импортын": "кг", "Улаан лооль, бөөрөнхий, кг, импортын": "кг", "Амтат чинжүү, кг, импортын": "кг",
    "Лууван, кг, импортын": "кг", "Сонгино, кг, БНХАУ": "кг", "Сармис, 1 булцуу, БНХАУ": "1 булцуу",
    "Төмс, дотоод, кг": "кг", "Элсэн чихэр, задгай, кг, импортын": "кг", "Цагаан архи, 0.75л": "0.75 л",
    "Шар айраг, 0.5 л, шилтэй": "0.5 л", "Янжуур тамхи, импортын": "", "Янжуур тамхи, дотоод": "",
    "Цемент, 1уут, БНХАУ": "1 уут", "Түлшний мод, шуудайгаар": "шуудай", "Эдийн саван": "",
    "Угаалгын нунтаг, 800 гр": "800 гр", "Аяга, таваг угаагч шингэн, 500мл": "500 мл", "Шүдэнз, толгой, ОХУ": "",
    "Бензин, А-92, 1 литр": "1 л", "Дизелийн түлш, 1 литр": "1 л", "Гуанзны хоолны үнэ": "", "Гар нүүрийн саван": "",
    "Эрэгтэй үс засуулах хөлс": "", "Эмэгтэй үс засуулах хөлс, энгийн тайралт": "",
}
LATIN_TO_CYR = {"Y": "Ү"}            # the only Latin look-alike in this file ("Yхрийн", "Yзэм")
EXPECTED_HEADER = ["Бүс", "Код", "Бараа, үйлчилгээ", "Сар", "Утга"]
GOOD_GROUPS_FILE = ROOT / "src" / "lookups" / "good_groups_proposed.csv"


def find_panel():
    return next((RAW / "statics-center").glob("ГОЛ НЭРИЙН ЗАРИМ*"))


def read_panel_raw(path=None):
    """Raw sheet as text, one row per (geography, good, month) cell; source_row = Excel row."""
    path = path or find_panel()
    grid = xlsx_io.read_grid(path, 0)
    header = [str(x).strip() for x in grid.iloc[0].tolist() if str(x).strip()]
    if header != EXPECTED_HEADER:
        raise ValueError(f"unexpected header {header}")
    df = grid.iloc[1:, :5].copy()
    df.columns = ["geo_raw", "geo_code", "good_raw", "month", "price_raw"]
    df["source_row"] = df.index + 1
    return df.replace("", None).reset_index(drop=True)


def norm_label(s):
    """Trim, collapse double spaces, replace the Latin look-alike Y by Cyrillic Ү."""
    s = re.sub(r"\s+", " ", s.strip())
    return "".join(LATIN_TO_CYR.get(ch, ch) for ch in s)


def add_geography_level(df):
    """level = region / capital_group / capital / aimag; the file lists a region, then its aimags, in order.

    The UNINDENTED 'Улаанбаатар' (code 5) is a group header with no values; the INDENTED one (code 511) holds the data.
    Aimags are found by exclusion, never by indentation: Завхан has no leading spaces.
    """
    df = df.copy()
    df["geo_name"] = df["geo_raw"].str.strip()
    level, parent, cur = {}, {}, ""
    for g in dict.fromkeys(df["geo_raw"]):
        n = g.strip()
        if n.endswith("бүс"):
            level[g], cur = "region", n
            parent[g] = n
        elif n == "Улаанбаатар" and g == g.lstrip():
            level[g], parent[g], cur = "capital_group", n, n
        elif n == "Улаанбаатар":
            level[g], parent[g] = "capital", n
        else:
            level[g], parent[g] = "aimag", cur
    df["level"] = df["geo_raw"].map(level)
    df["region"] = df["geo_raw"].map(parent)
    return df


def drop_header_rows(df):
    """Region and group-header rows carry no price in any month (checked): drop them."""
    hdr = df["level"].isin(["region", "capital_group"])
    if df.loc[hdr, "price_raw"].notna().any():
        raise ValueError("a header row has values")
    return df[~hdr].reset_index(drop=True)


def add_good_and_unit(df):
    df = df.copy()
    df["good"] = df["good_raw"].map(norm_label)
    missing = sorted(set(df["good"]) - set(UNIT))
    if missing:
        raise ValueError(f"goods without a unit entry: {missing}")
    df["unit"] = df["good"].map(UNIT)
    return df


def parse_prices(df):
    df = df.copy()
    num = pd.to_numeric(df["price_raw"], errors="coerce")
    if (num.isna() & df["price_raw"].notna()).any():
        raise ValueError("non-numeric price text")
    df["price_mnt"] = num
    return df


def drop_missing_cells(df):
    """Keep only observed prices. Missing cells are NOT filled (sweet pepper has no values before 2016-01)."""
    return df[df["price_mnt"].notna()].reset_index(drop=True)


def add_month_columns(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["month"] + "-01")
    return df


def read_good_groups(path=GOOD_GROUPS_FILE):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def add_good_group_proposed(df, groups):
    """PROPOSED group per good (meat, dairy, flour and cereal, produce, fuel, other). Not yet approved by the owner."""
    df = df.merge(groups[["good", "good_group_proposed"]], on="good", how="left", validate="m:1")
    if df["good_group_proposed"].isna().any():
        raise ValueError("a good has no group")
    return df


def build_nso_prices_monthly():
    df = read_panel_raw()
    df = add_geography_level(df)
    df = drop_header_rows(df)
    df = add_good_and_unit(df)
    df = parse_prices(df)
    df = drop_missing_cells(df)
    df = add_month_columns(df)
    df = add_good_group_proposed(df, read_good_groups())
    df = df.rename(columns={"geo_name": "aimag", "geo_code": "geo_code"})
    df["source_file"] = find_panel().name
    cols = ["aimag", "level", "region", "geo_code", "good", "good_group_proposed", "unit", "month", "date",
            "price_mnt", "source_file", "source_row"]
    return df[cols].sort_values(["level", "aimag", "good", "date"]).reset_index(drop=True)


def write_nso_prices_monthly():
    CLEAN.mkdir(parents=True, exist_ok=True)
    df = build_nso_prices_monthly()
    df.to_parquet(CLEAN / "nso_prices_monthly.parquet", index=False)
    return df
