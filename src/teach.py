"""Tiny helpers used by the teaching notebooks (they print, they never write files)."""


def before_after(label, before, after):
    """Print row counts before and after one cleaning step and return the new table."""
    print(f"{label}: {len(before):,} rows -> {len(after):,} rows ({len(after) - len(before):+,})")
    return after
