"""Read an .xlsx sheet as a grid of TEXT with pandas.read_excel (replaces scripts/xlsx_text.py).

Why text: HS codes such as "0101" must keep their leading zero (CLAUDE.md data-pipeline rule), and thousands
separators are stripped by us, not guessed by a parser. `dtype=str` keeps every cell as text, and
`keep_default_na=False` stops pandas turning the strings "NA" or "null" into missing values.

    sheet_names(path)        -> list of sheet names
    read_grid(path, sheet)   -> DataFrame, header=None, every cell str or None, row i = Excel row i+1
    iter_rows(path, sheet)   -> yields (excel_row_number, {col_index: text}); empty cells are absent
"""
import pandas as pd


def sheet_names(path):
    with pd.ExcelFile(path, engine="openpyxl") as xf:
        return list(xf.sheet_names)


def read_grid(path, sheet=0):
    df = pd.read_excel(path, sheet_name=sheet, header=None, dtype=str, keep_default_na=False,
                       na_values=[], engine="openpyxl")
    return df


def iter_rows(path, sheet=0):
    df = read_grid(path, sheet)
    for i, row in enumerate(df.itertuples(index=False, name=None), start=1):
        cells = {j: v for j, v in enumerate(row) if isinstance(v, str) and v != ""}
        yield i, cells
