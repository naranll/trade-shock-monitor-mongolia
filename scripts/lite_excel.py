"""Minimal, read-only, stdlib-only peek into .xlsx and .xls files.

Purpose: inventory work (sheet names, sheet size, first cells) when openpyxl / xlrd
are not installed. NOT a parser for modelling data: it ignores formats, dates,
merged cells and formulas. Real parsing goes in pipeline/ with pandas.read_excel.

Public functions
    sniff(path)                      -> 'xlsx' | 'xls' | 'rar' | 'zip' | 'ole2' | 'text' | 'unknown'
    sheet_names(path, kind=None)     -> list[str]  (hidden sheets get a ' [hidden]' suffix)
    first_cells(path, sheet=0, max_rows=12, kind=None)
                                     -> (dims, {(row, col): value})   dims = (n_rows, n_cols) or None
"""
import re
import struct
import zipfile
import xml.etree.ElementTree as ET

# --------------------------------------------------------------------------- sniffing
MAGIC_OLE2 = bytes.fromhex("D0CF11E0A1B11AE1")


def sniff(path):
    with open(path, "rb") as f:
        head = f.read(4096)
    if head.startswith(b"Rar!\x1a\x07\x01\x00") or head.startswith(b"Rar!\x1a\x07\x00"):
        return "rar"
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(path) as z:
                names = set(z.namelist())
            if "xl/workbook.xml" in names:
                return "xlsx"
            if "word/document.xml" in names:
                return "docx"
            return "zip"
        except zipfile.BadZipFile:
            return "zip-corrupt"
    if head.startswith(MAGIC_OLE2):
        try:
            cfb = _CFB(path)
            if cfb.find("Workbook") or cfb.find("Book"):
                return "xls"
            if cfb.find("WordDocument"):
                return "doc"
        except Exception:
            pass
        return "ole2"
    for cut in range(4):  # the 4096-byte read may end inside a multi-byte character
        try:
            head[:len(head) - cut].decode("utf-8")
            return "text"
        except UnicodeDecodeError:
            continue
    return "unknown"


# --------------------------------------------------------------------------- xlsx
_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def _xlsx_sheet_targets(z):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels.findall("rel:Relationship", _NS)}
    out = []
    for s in wb.find("m:sheets", _NS).findall("m:sheet", _NS):
        rid = s.get("{%s}id" % _NS["r"])
        t = target.get(rid, "")
        t = t.lstrip("/")
        if not t.startswith("xl/"):
            t = "xl/" + t
        name = s.get("name")
        if s.get("state") in ("hidden", "veryHidden"):
            name += " [hidden]"
        out.append((name, t))
    return out


def _xlsx_shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    tag_si = "{%s}si" % _NS["m"]
    tag_t = "{%s}t" % _NS["m"]
    tag_rph = "{%s}rPh" % _NS["m"]
    with z.open("xl/sharedStrings.xml") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag == tag_si:
                parts = []
                for t in el.iter(tag_t):
                    parts.append(t.text or "")
                # drop phonetic runs
                for ph in el.iter(tag_rph):
                    for t in ph.iter(tag_t):
                        if parts and parts[-1] == (t.text or ""):
                            parts.pop()
                out.append("".join(parts))
                el.clear()
    return out


def _col_to_idx(letters):
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _xlsx_first_cells(path, sheet, max_rows):
    cells = {}
    dims = None
    with zipfile.ZipFile(path) as z:
        targets = _xlsx_sheet_targets(z)
        name, part = targets[sheet]
        sst = None
        tag_c = "{%s}c" % _NS["m"]
        tag_v = "{%s}v" % _NS["m"]
        tag_is = "{%s}is" % _NS["m"]
        tag_t = "{%s}t" % _NS["m"]
        tag_dim = "{%s}dimension" % _NS["m"]
        with z.open(part) as f:
            for _, el in ET.iterparse(f, events=("end",)):
                if el.tag == tag_dim:
                    m = re.match(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?", el.get("ref", ""))
                    if m:
                        c2 = m.group(3) or m.group(1)
                        r2 = m.group(4) or m.group(2)
                        dims = (int(r2) - int(m.group(2)) + 1, _col_to_idx(c2) - _col_to_idx(m.group(1)) + 1)
                elif el.tag == tag_c:
                    ref = el.get("r")
                    m = re.match(r"([A-Z]+)(\d+)", ref)
                    row = int(m.group(2)) - 1
                    if row >= max_rows:
                        break
                    col = _col_to_idx(m.group(1))
                    t = el.get("t")
                    v = el.find(tag_v)
                    val = None
                    if t == "s" and v is not None:
                        if sst is None:
                            sst = _xlsx_shared_strings(z)
                        val = sst[int(v.text)]
                    elif t == "inlineStr":
                        val = "".join(x.text or "" for x in el.find(tag_is).iter(tag_t))
                    elif v is not None and v.text is not None:
                        if t in ("str", "e", "b"):
                            val = v.text
                        else:
                            try:
                                val = float(v.text)
                            except ValueError:
                                val = v.text
                    if val not in (None, ""):
                        cells[(row, col)] = val
                    el.clear()
    return dims, cells


# --------------------------------------------------------------------------- OLE2 / BIFF
class _CFB:
    """Just enough of the OLE2 compound file format to read one big stream."""

    def __init__(self, path):
        with open(path, "rb") as f:
            self.buf = f.read()
        b = self.buf
        if b[:8] != MAGIC_OLE2:
            raise ValueError("not an OLE2 file")
        self.ssz = 1 << struct.unpack_from("<H", b, 30)[0]
        self.mini_ssz = 1 << struct.unpack_from("<H", b, 32)[0]
        n_fat = struct.unpack_from("<I", b, 44)[0]
        dir_start = struct.unpack_from("<I", b, 48)[0]
        self.mini_cutoff = struct.unpack_from("<I", b, 56)[0]
        minifat_start = struct.unpack_from("<I", b, 60)[0]
        difat_start = struct.unpack_from("<I", b, 68)[0]
        n_difat = struct.unpack_from("<I", b, 72)[0]
        difat = list(struct.unpack_from("<109I", b, 76))
        sec = difat_start
        for _ in range(n_difat):
            if sec >= 0xFFFFFFFA:
                break
            vals = struct.unpack_from("<%dI" % (self.ssz // 4), b, self._off(sec))
            difat.extend(vals[:-1])
            sec = vals[-1]
        fat = []
        for s in difat[:n_fat]:
            if s >= 0xFFFFFFFA:
                continue
            fat.extend(struct.unpack_from("<%dI" % (self.ssz // 4), b, self._off(s)))
        self.fat = fat
        d = self._chain_bytes(dir_start)
        self.entries = []
        for i in range(len(d) // 128):
            e = d[i * 128:(i + 1) * 128]
            nlen = struct.unpack_from("<H", e, 64)[0]
            name = e[:max(nlen - 2, 0)].decode("utf-16-le", "replace")
            typ = e[66]
            start = struct.unpack_from("<I", e, 116)[0]
            size = struct.unpack_from("<Q", e, 120)[0] & 0xFFFFFFFF
            self.entries.append((name, typ, start, size))
        self._minifat = None
        self._minifat_start = minifat_start
        self._root = next((e for e in self.entries if e[1] == 5), None)

    def _off(self, sec):
        return (sec + 1) * self.ssz

    def _chain_bytes(self, start, size=None):
        out = []
        sec = start
        seen = 0
        while sec < 0xFFFFFFFA and seen <= len(self.fat):
            o = self._off(sec)
            out.append(self.buf[o:o + self.ssz])
            sec = self.fat[sec]
            seen += 1
        data = b"".join(out)
        return data if size is None else data[:size]

    def find(self, name):
        return next((e for e in self.entries if e[0] == name and e[1] == 2), None)

    def read(self, name):
        e = self.find(name)
        if e is None:
            raise KeyError(name)
        _, _, start, size = e
        if size < self.mini_cutoff:
            raise NotImplementedError("mini-stream workbook (unexpected for a real .xls)")
        return self._chain_bytes(start, size)


def _records(wb, pos=0):
    n = len(wb)
    while pos + 4 <= n:
        rid, ln = struct.unpack_from("<HH", wb, pos)
        yield rid, wb[pos + 4:pos + 4 + ln], pos
        pos += 4 + ln


def _read_workbook(path):
    cfb = _CFB(path)
    name = "Workbook" if cfb.find("Workbook") else "Book"
    return cfb.read(name)


def _xls_globals(wb):
    """Return (biff_version, codepage, sheets[(name, offset, hidden)], sst_chunks)"""
    ver = 8
    codepage = 1252
    sheets = []
    sst_chunks = None
    last = None
    first_bof = True
    for rid, d, pos in _records(wb):
        if rid == 0x0809:
            if first_bof:
                v = struct.unpack_from("<H", d, 0)[0]
                ver = 8 if v >= 0x0600 else 5
                first_bof = False
            continue
        if rid == 0x0042:
            codepage = struct.unpack_from("<H", d, 0)[0]
        elif rid == 0x0085:
            off, state, typ = struct.unpack_from("<IBB", d, 0)
            cch = d[6]
            if ver >= 8:
                flags = d[7]
                if flags & 1:
                    nm = d[8:8 + 2 * cch].decode("utf-16-le", "replace")
                else:
                    nm = d[8:8 + cch].decode("latin-1")
            else:
                nm = d[7:7 + cch].decode("cp%d" % codepage, "replace")
            sheets.append((nm, off, state != 0, typ))
        elif rid == 0x00FC:
            sst_chunks = [d]
            last = "sst"
            continue
        elif rid == 0x003C and last == "sst" and sst_chunks is not None:
            sst_chunks.append(d)
            continue
        elif rid == 0x000A:  # EOF of globals
            break
        last = None
    return ver, codepage, sheets, sst_chunks


def _parse_sst(chunks):
    if not chunks:
        return []
    n_unique = struct.unpack_from("<I", chunks[0], 4)[0]
    ci, pos = 0, 8
    out = []
    while len(out) < n_unique and ci < len(chunks):
        data = chunks[ci]
        if pos >= len(data):
            ci += 1
            pos = 0
            continue
        cch = struct.unpack_from("<H", data, pos)[0]
        flags = data[pos + 2]
        pos += 3
        nrt = 0
        sz = 0
        if flags & 8:
            nrt = struct.unpack_from("<H", data, pos)[0]
            pos += 2
        if flags & 4:
            sz = struct.unpack_from("<I", data, pos)[0]
            pos += 4
        wide = flags & 1
        parts = []
        remaining = cch
        while remaining > 0:
            data = chunks[ci]
            bpc = 2 if wide else 1
            take = min((len(data) - pos) // bpc, remaining)
            raw = data[pos:pos + take * bpc]
            parts.append(raw.decode("utf-16-le", "replace") if wide else raw.decode("latin-1"))
            pos += take * bpc
            remaining -= take
            if remaining > 0:
                ci += 1
                data = chunks[ci]
                wide = data[0] & 1
                pos = 1
        skip = 4 * nrt + sz
        while skip > 0:
            data = chunks[ci]
            n = min(skip, len(data) - pos)
            pos += n
            skip -= n
            if skip > 0:
                ci += 1
                pos = 0
        out.append("".join(parts))
    return out


def _rk(v):
    if v & 2:
        x = v >> 2
        if x & 0x20000000:
            x -= 0x40000000
        val = float(x)
    else:
        val = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0]
    return val / 100.0 if v & 1 else val


def _xls_first_cells(path, sheet, max_rows):
    wb = _read_workbook(path)
    ver, cp, sheets, sst_chunks = _xls_globals(wb)
    sst = _parse_sst(sst_chunks)
    _, off, _, _ = sheets[sheet]
    cells = {}
    dims = None
    depth = 0
    for rid, d, _ in _records(wb, off):
        if rid == 0x0809:
            depth += 1
            continue
        if rid == 0x000A:
            depth -= 1
            if depth <= 0:
                break
            continue
        if depth != 1:
            continue
        if rid == 0x0200:  # DIMENSIONS
            if ver >= 8:
                r1, r2, c1, c2 = struct.unpack_from("<IIHH", d, 0)
            else:
                r1, r2, c1, c2 = struct.unpack_from("<HHHH", d, 0)
            dims = (max(r2 - r1, 0), max(c2 - c1, 0))
        elif rid == 0x00FD:
            r, c, _x, i = struct.unpack_from("<HHHI", d, 0)
            if r < max_rows and i < len(sst):
                cells[(r, c)] = sst[i]
        elif rid == 0x0204:
            r, c, _x, n = struct.unpack_from("<HHHH", d, 0)
            if r < max_rows:
                if ver >= 8:
                    fl = d[8]
                    s = d[9:9 + 2 * n].decode("utf-16-le", "replace") if fl & 1 else d[9:9 + n].decode("latin-1")
                else:
                    s = d[8:8 + n].decode("cp%d" % cp, "replace")
                cells[(r, c)] = s
        elif rid == 0x0203:
            r, c, _x = struct.unpack_from("<HHH", d, 0)
            if r < max_rows:
                cells[(r, c)] = struct.unpack_from("<d", d, 6)[0]
        elif rid == 0x027E:
            r, c, _x, v = struct.unpack_from("<HHHI", d, 0)
            if r < max_rows:
                cells[(r, c)] = _rk(v)
        elif rid == 0x00BD:
            r, c1 = struct.unpack_from("<HH", d, 0)
            if r < max_rows:
                n = (len(d) - 6) // 6
                for k in range(n):
                    v = struct.unpack_from("<I", d, 4 + 2 + 6 * k)[0]  # skip row, col, then xf(2)
                    cells[(r, c1 + k)] = _rk(v)
    return dims, cells


# --------------------------------------------------------------------------- public API
def sheet_names(path, kind=None):
    kind = kind or sniff(path)
    if kind == "xlsx":
        with zipfile.ZipFile(path) as z:
            return [n for n, _ in _xlsx_sheet_targets(z)]
    if kind == "xls":
        _, _, sheets, _ = _xls_globals(_read_workbook(path))
        return [n + (" [hidden]" if hid else "") for n, _, hid, _t in sheets]
    raise ValueError("not an Excel workbook: %s" % kind)


def first_cells(path, sheet=0, max_rows=12, kind=None):
    kind = kind or sniff(path)
    if kind == "xlsx":
        return _xlsx_first_cells(path, sheet, max_rows)
    if kind == "xls":
        return _xls_first_cells(path, sheet, max_rows)
    raise ValueError("not an Excel workbook: %s" % kind)
