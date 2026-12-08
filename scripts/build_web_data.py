"""Write the website's JSON files into web/public/data/.   Run:  py -I scripts/build_web_data.py

The forecast file needs data/clean/, models/out/ and Git; the map needs data/raw/geoboundaries/.
A file that breaks the contract, or inputs that do not belong together, stop the run: nothing is written.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import web_contract, web_data, web_export      # noqa: E402

OUT = ROOT / "web" / "public" / "data"


def write(name, obj):
    path = OUT / name
    path.write_text(web_data.to_json(obj), encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT).as_posix()}  ({path.stat().st_size:,} bytes)")


def copy_cards():
    """The cards the charts link to, as plain text with a byte-order mark so a browser reads them as UTF-8."""
    for source, public in web_data.CARDS:
        path = ROOT / "web" / "public" / public
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8-sig", newline=chr(10))
        print(f"wrote {path.relative_to(ROOT).as_posix()}")


def refuse_if(problems, name):
    if problems:
        raise SystemExit(f"{name} breaks the contract:" + chr(10) + chr(10).join(problems))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # everything is built and checked before anything is written
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        forecast = web_export.build_payload(generated_at=now)
    except web_export.Refused as reason:
        raise SystemExit(f"refused: {reason}")
    refuse_if(web_contract.check_payload(forecast), "the forecast file")
    events = web_data.build_events_file()
    refuse_if(web_contract.check_events(events), "the events file")
    mapped = web_data.build_map_file() if web_data.BOUNDARIES.is_file() else None
    if mapped:
        refuse_if(web_contract.check_map(mapped), "the map file")

    write("mutton_forecast.v1.json", forecast)
    write("events.v1.json", events)
    copy_cards()
    if mapped:
        write("mn_adm1.v1.json", mapped)
    else:
        print("skipped the map: data/raw/geoboundaries/ is not here")


if __name__ == "__main__":
    main()
