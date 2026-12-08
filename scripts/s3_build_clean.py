"""Session 3: build every table in data/clean/ and the proposed lookups.   py -I scripts/s3_build_clean.py

Reads data/raw/ (read-only). Writes data/clean/*.parquet, data/clean/partner_dim.csv (only if it does not exist),
data/interim/geoboundaries/ (a copy) and src/lookups/*_proposed.csv.
All logic lives in src/; this file only calls it in order.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore", message="Workbook contains no default style")
sys.stdout.reconfigure(encoding="utf-8")

from src import fao, fx, geo, gaali, nso_prices, nso_trade, partners, stations  # noqa: E402


def main():
    tables = gaali.build_all()
    for k, v in tables.items():
        print(f"{k}: {v.shape}")
    dim, written = partners.write_partner_dim()
    print("partner_dim:", dim.shape, "written" if written else "kept (file exists, not overwritten)")
    print("nso_prices_monthly:", nso_prices.write_nso_prices_monthly().shape)
    print("nso_trade_monthly:", nso_trade.write_nso_trade_monthly().shape)
    print("fx_monthly:", fx.write_fx_monthly().shape)
    print("fao_ffpi_monthly:", fao.write_fao_ffpi_monthly().shape)
    geo.copy_geoboundaries()
    # the aimag-polygon mapping is approved and lives in data/reference/aimag_polygon.csv: never rewritten here
    stations.proposed_station_table(stations.list_stations()).to_csv(
        geo.LOOKUPS / "station_aimag_proposed.csv", index=False, encoding="utf-8")
    print("lookups written")


if __name__ == "__main__":
    main()
