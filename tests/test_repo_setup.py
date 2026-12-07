"""Repository setup: Git keeps raw bytes exact, and re-extraction cannot damage the logs."""
import importlib.util
import subprocess

import pytest

from conftest import ROOT


def test_git_never_converts_line_endings_in_raw():
    path = "data/raw/fao/food_price_indices_data.csv"
    out = subprocess.run(["git", "check-attr", "text", "--", path], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    assert out.strip().endswith("text: unset")


def test_extraction_stops_before_touching_logs_if_already_extracted(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("extract", ROOT / "scripts" / "extract_gaali_archives.py")
    extract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extract)

    raw, interim = tmp_path / "raw", tmp_path / "interim"
    for year in extract.YEARS:
        (raw / year).mkdir(parents=True)
    (raw / "2016" / "2016-2.rar").write_bytes(b"x")
    (interim / "extracted" / "2016-2").mkdir(parents=True)
    (interim / "extracted" / "2016-2" / "a.xls").write_bytes(b"x")
    logs = [interim / "extraction_log.csv", interim / "extracted_inventory.csv"]
    for log in logs:
        log.write_text("keep me", encoding="utf-8")
    monkeypatch.setattr(extract, "RAW", raw)
    monkeypatch.setattr(extract, "INTERIM", interim)
    monkeypatch.setattr(extract, "DEST_ROOT", interim / "extracted")

    with pytest.raises(SystemExit):
        extract.main()
    assert [log.read_text(encoding="utf-8") for log in logs] == ["keep me", "keep me"]
