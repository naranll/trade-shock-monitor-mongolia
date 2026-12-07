"""Cleaning steps for the Mongolia Trade Shock Monitor.

One small named function per cleaning step. Notebooks in notebooks/ and tests in tests/ import from here.
Run everything with `py -I` from the repo root; notebooks add the repo root to sys.path themselves.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
CLEAN = ROOT / "data" / "clean"
