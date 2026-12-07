# What Git stores, and how to rebuild the rest (2026-12-07)

## Raw files are stored byte for byte

`.gitattributes` marks `data/raw/**` as `-text`, so Git never converts line endings there.
Without it, a machine with `core.autocrlf=true` could rewrite text files on checkout and break the hash check in `tests/test_fx_geo.py`.
Checked: a simulated fresh checkout matched all 235 files in `data/interim/raw_sha256_session3_before.csv`.
This covers `data/raw/` only. Text files elsewhere can still differ in line endings between machines.

## `data/interim/extracted/` is not in Git

It is unpacked from the archives in `data/raw/2016` to `data/raw/2019`. To rebuild it:

    py -I scripts/extract_gaali_archives.py

- Needs 7-Zip at `C:\Program Files\7-Zip\7z.exe`.
- The script stops without changing anything if the folders already hold files.
- Checked: a rebuild in a temporary folder gave all 777 files with the hashes in `data/interim/extracted_inventory.csv`.
- One Cyrillic filename is very long. Clone to a short path: in a deeper temporary folder the file was extracted, but the script left it out of the new inventory (776 rows instead of 777).

## Large file

The monthly average price CSV in `data/raw/statics-center/` is about 69 MB.
GitHub warns above 50 MB and rejects above 100 MB. A new download of 100 MB or more would need Git LFS or a different way of storing it.
