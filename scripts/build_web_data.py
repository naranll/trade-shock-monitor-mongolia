"""Write the website's JSON files into web/public/data/.   Run:  py -I scripts/build_web_data.py

The sample forecast and the events need only files that are in Git. The map needs data/raw/geoboundaries/.
The sample file is refused if it breaks the contract.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import web_contract, web_data      # noqa: E402

OUT = ROOT / "web" / "public" / "data"


def write(name, obj):
    path = OUT / name
    path.write_text(web_data.to_json(obj), encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT).as_posix()}  ({path.stat().st_size:,} bytes)")


def copy_card():
    """The card the charts link to, as plain text with a byte-order mark so a browser reads it as UTF-8."""
    path = ROOT / "web" / "public" / web_data.CARD_PUBLIC
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(web_data.CARD_SOURCE.read_text(encoding="utf-8"), encoding="utf-8-sig", newline=chr(10))
    print(f"wrote {path.relative_to(ROOT).as_posix()}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sample = web_data.build_sample_payload()
    problems = web_contract.check_payload(sample)
    if problems:
        raise SystemExit("sample payload breaks the contract:\n" + "\n".join(problems))
    write("mutton_forecast.sample.v1.json", sample)
    write("events.v1.json", web_data.build_events_file())
    copy_card()
    if web_data.BOUNDARIES.is_file():
        write("mn_adm1.v1.json", web_data.build_map_file())
    else:
        print("skipped the map: data/raw/geoboundaries/ is not here")


if __name__ == "__main__":
    main()
