"""The build must never overwrite a partner_dim.csv that already exists (the owner edits it by hand)."""
import pandas as pd

from src import partners


def test_existing_file_is_left_byte_for_byte(tmp_path, monkeypatch):
    path = tmp_path / "partner_dim.csv"
    edited = "rank,partner_mn,partner_en,iso3,note\n1,БНХАУ,China (edited by hand),CHN,\n".encode("utf-8")
    path.write_bytes(edited)
    monkeypatch.setattr(partners, "build_partner_dim", lambda *a: (_ for _ in ()).throw(AssertionError("built")))
    table, written = partners.write_partner_dim(path)
    assert written is False and path.read_bytes() == edited
    assert table["partner_en"].tolist() == ["China (edited by hand)"] and table["note"].tolist() == [""]


def test_missing_file_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(partners.pd, "read_parquet", lambda *a, **k: None)
    monkeypatch.setattr(partners, "build_partner_dim", lambda _: pd.DataFrame({"rank": [1]}))
    path = tmp_path / "partner_dim.csv"
    table, written = partners.write_partner_dim(path)
    assert written is True and pd.read_csv(path)["rank"].tolist() == table["rank"].tolist() == [1]
