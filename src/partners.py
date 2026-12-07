"""Partner dimension: the 30 biggest trade partners 2016-2025, with English name, ISO3 and continent.

Input : data/clean/trade_by_partner.parquet (from file 03, so it includes HS 9999 lines inside each total)
Output: data/clean/partner_dim.csv   -> owner reviews it; no other table uses it yet.
        The file is written only if it does not exist, so hand edits survive a rebuild.
"""
import pandas as pd

from . import CLEAN

# Mongolian spelling as it appears in file 03 (after the H/K glyph fix) -> (English name, ISO3, note).
# ISO3 is left blank when not sure. Written from general knowledge, NOT from a source file: please review.
ENGLISH = {
    "БНХАУ": ("China", "CHN", ""), "ОХУ": ("Russia", "RUS", ""), "Япон": ("Japan", "JPN", ""),
    "Швейцар": ("Switzerland", "CHE", "exports are mostly gold (inferred from the size, not from the file)"),
    "БНСУ": ("South Korea", "KOR", ""), "Америкийн Нэгдсэн Улс": ("United States", "USA", ""),
    "Их британи": ("United Kingdom", "GBR", ""), "ХБНГУ": ("Germany", "DEU", ""), "Итали": ("Italy", "ITA", ""),
    "Сингапур": ("Singapore", "SGP", ""), "Вьетнам": ("Vietnam", "VNM", ""), "Франц": ("France", "FRA", ""),
    "Польш": ("Poland", "POL", ""), "Турк": ("Turkey (Türkiye)", "TUR", ""), "Энэтхэг": ("India", "IND", ""),
    "Малайз": ("Malaysia", "MYS", ""), "Австрали": ("Australia", "AUS", ""), "Тайланд": ("Thailand", "THA", ""),
    "Казахстан": ("Kazakhstan", "KAZ", ""), "Швед": ("Sweden", "SWE", ""), "Австри": ("Austria", "AUT", ""),
    "Финланд": ("Finland", "FIN", "file 07 spells it Финлянд; not used here"), "Канад": ("Canada", "CAN", ""),
    "Беларусь": ("Belarus", "BLR", ""), "Индонез": ("Indonesia", "IDN", ""), "Украйн": ("Ukraine", "UKR", ""),
    "Тайвань": ("Taiwan", "TWN", "political naming is the owner's call"), "Иран": ("Iran", "IRN", ""),
    "Испани": ("Spain", "ESP", ""), "Нидерланд": ("Netherlands", "NLD", ""),
}


def top_partners(by_partner, n=30, first_year=2016, last_year=2025):
    """Rank partners by exports + imports over the full years 2016-2025 (2026 is year-to-date and left out)."""
    d = by_partner[(by_partner["year"] >= first_year) & (by_partner["year"] <= last_year)]
    g = d.groupby("partner")[["exp_value_kusd", "imp_value_kusd"]].sum()
    g["trade_kusd_2016_2025"] = g["exp_value_kusd"] + g["imp_value_kusd"]
    g = g.sort_values("trade_kusd_2016_2025", ascending=False).head(n)
    cont = by_partner[by_partner["continent"] != ""].drop_duplicates("partner").set_index("partner")["continent"]
    out = g.reset_index().rename(columns={"partner": "partner_mn"})
    out.insert(0, "rank", range(1, len(out) + 1))
    out["share_of_all_trade"] = out["trade_kusd_2016_2025"] / d[["exp_value_kusd", "imp_value_kusd"]].sum().sum()
    out["continent_mn"] = out["partner_mn"].map(cont)
    return out


def build_partner_dim(by_partner):
    t = top_partners(by_partner)
    missing = [p for p in t["partner_mn"] if p not in ENGLISH]
    if missing:
        raise ValueError(f"no English name for {missing}")
    t["partner_en"] = t["partner_mn"].map(lambda p: ENGLISH[p][0])
    t["iso3"] = t["partner_mn"].map(lambda p: ENGLISH[p][1])
    t["note"] = t["partner_mn"].map(lambda p: ENGLISH[p][2])
    return t[["rank", "partner_mn", "partner_en", "iso3", "continent_mn", "exp_value_kusd", "imp_value_kusd",
              "trade_kusd_2016_2025", "share_of_all_trade", "note"]]


def write_partner_dim(path=CLEAN / "partner_dim.csv"):
    """Write the partner table ONLY if there is none. Returns (table on disk, True if it was written now).

    An existing file is never overwritten: the owner reviews and edits it by hand.
    To rebuild it from the data, delete or rename the file first.
    """
    if path.exists():
        return pd.read_csv(path, dtype={"iso3": str, "note": str}, keep_default_na=False), False
    d = build_partner_dim(pd.read_parquet(CLEAN / "trade_by_partner.parquet"))
    d.to_csv(path, index=False, encoding="utf-8")
    return d, True
