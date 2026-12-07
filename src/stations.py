"""Weather stations: list the 29 names in the NSO weather tables and PROPOSE an aimag for each.

Input : data/raw/statics-center/АГААРЫН ДУНДАЖ ТЕМПЕРАТУР... (an .xlsx saved as .csv; column "Станцын байршил")
Output: src/lookups/station_aimag_proposed.csv
The files hold names only: no coordinates, elevation or station id. Coordinates stay UNKNOWN here; nothing is invented.
The aimag column is written from knowledge of Mongolian geography (not from a file), so each row carries a confidence.
"""
import warnings

import pandas as pd

from . import RAW

# station, aimag (NSO spelling), confidence, basis
PROPOSED = [
    ("Алтай", "Говь-Алтай", "high", "Altai city is the aimag centre of Govi-Altai; other places are also called Altai"),
    ("Арвайхээр", "Өвөрхангай", "high", "aimag centre"),
    ("Баруун-Урт", "Сүхбаатар", "high", "aimag centre of Sukhbaatar aimag"),
    ("Баруунхараа", "Сэлэнгэ", "medium", "Baruunkharaa is a town in Selenge; not an aimag centre"),
    ("Баянхонгор", "Баянхонгор", "high", "aimag centre"),
    ("Булган", "Булган", "medium", "Bulgan town is the aimag centre; several soums elsewhere are also named Bulgan"),
    ("Даланзадгад", "Өмнөговь", "high", "aimag centre"),
    ("Дархан", "Дархан-Уул", "high", "Darkhan city"),
    ("Замын-Үүд", "Дорноговь", "high", "border town on the Chinese border, Dornogovi"),
    ("Зуунмод", "Төв", "high", "aimag centre of Töv; lies inside the Töv polygon, not in Ulaanbaatar"),
    ("Зүүнхараа", "Сэлэнгэ", "medium", "Zuunkharaa is a town in Selenge; not an aimag centre"),
    ("Мандалговь", "Дундговь", "high", "aimag centre"),
    ("Мөрөн", "Хөвсгөл", "high", "aimag centre"),
    ("Сайншанд", "Дорноговь", "high", "aimag centre"),
    ("Сүхбаатар", "Сэлэнгэ", "medium", "this is Sükhbaatar TOWN, the centre of Selenge; NOT Sukhbaatar aimag (that is Баруун-Урт)"),
    ("Тосонцэнгэл", "Завхан", "medium", "Tosontsengel is a soum of Zavkhan; check against a station list"),
    ("Улаанбаатар", "Улаанбаатар", "high", "capital; the NSO price panel treats it as a separate 'capital' row"),
    ("Улаангом", "Увс", "high", "aimag centre"),
    ("Улиастай", "Завхан", "high", "aimag centre"),
    ("Ханбогд", "Өмнөговь", "medium", "Khanbogd is a soum of Ömnögovi (Oyu Tolgoi area)"),
    ("Хархорин", "Өвөрхангай", "high", "Kharkhorin is a soum of Övörkhangai"),
    ("Хатгал", "Хөвсгөл", "high", "Khatgal is a soum of Khövsgöl (lake Khövsgöl)"),
    ("Ховд", "Ховд", "high", "aimag centre"),
    ("Цэцэрлэг", "Архангай", "high", "aimag centre"),
    ("Чойбалсан", "Дорнод", "high", "aimag centre"),
    ("Чойр", "Говьсүмбэр", "high", "centre of Govisumber"),
    ("Эрдэнэт", "Орхон", "high", "Erdenet city is the centre of Orkhon"),
    ("Өлгий", "Баян-Өлгий", "high", "aimag centre"),
    ("Өндөрхаан", "Хэнтий", "high", "aimag centre"),
]


def list_stations():
    path = next((RAW / "statics-center").glob("АГААРЫН ДУНДАЖ ТЕМПЕРАТУР*"))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = pd.read_excel(path, dtype=str, keep_default_na=False, engine="openpyxl")
    labels = df["Станцын байршил"].str.strip().unique()
    return sorted(x for x in labels if x and not x.endswith("бүс") and x != "Улсын дүн")


def proposed_station_table(stations):
    t = pd.DataFrame(PROPOSED, columns=["station", "aimag_proposed", "confidence", "basis"])
    missing = set(stations) ^ set(t["station"])
    if missing:
        raise ValueError(f"station list and proposal differ: {missing}")
    t["latitude"] = ""
    t["longitude"] = ""
    t["coordinates_note"] = "unknown: not in any file; not invented"
    return t
