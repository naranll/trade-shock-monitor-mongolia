"""Repository setup: Git keeps raw bytes exact, re-extraction cannot damage the logs, and the host config builds web/ only."""
import importlib.util
import json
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


def test_vercel_serves_only_the_static_web_build():
    # The site is static (docs/notes/deployment.md): no Python service, no rewrite to a backend, no env needed
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert config["outputDirectory"] == "web/dist"
    assert config["installCommand"] == "npm ci --prefix web"  # the locked versions in web/package-lock.json
    assert config["buildCommand"] == "npm run build --prefix web"  # type check, then vite build
    assert not {"services", "rewrites", "functions", "env", "build"} & config.keys()
    assert (ROOT / "web" / "package-lock.json").exists()
