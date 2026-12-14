"""OCR engine wrapper: OCRia-nano through LiteParse, plus Markdown/Excel/JSON export.

Everything runs locally; no document leaves the machine.
"""

import base64
import html
import json
import os
import re
import sys
import threading
import time
from html.parser import HTMLParser
from pathlib import Path


def resource_dir() -> Path:
    """Folder holding bundled resources (PyInstaller) or the source app folder."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


# In the packaged app the model ships inside the bundle: point LiteParse at it before import.
_bundled_models = resource_dir() / "models"
if (_bundled_models / "ocria-nano" / "manifest.json").exists():
    os.environ["LITEPARSE_MODEL_DIR"] = str(_bundled_models)

import markdown as _md  # noqa: E402
from liteparse import LiteParse, models  # noqa: E402

SUPPORTED = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}

# PDFium inside LiteParse is not thread-safe: one parse at a time.
_lock = threading.Lock()


def engine_status() -> dict:
    for m in models.list():
        if m.name == "ocria-nano":
            return {"ok": bool(m.complete), "version": m.version, "path": m.path}
    return {"ok": False, "version": None, "path": None}


# The engine sometimes drops a lone character (e.g. a Qty of "1") in a table cell, and which
# cell it drops changes with the render resolution. So tables are read at 300 dpi and, when a
# table has empty cells, read again at 250 dpi to fill only those cells (see _fill_empty_cells).
DPI, DPI_CHECK = 300, 250


def _parser(fmt: str, pages: str | None, dpi: int = DPI) -> LiteParse:
    kw = {"output_format": fmt, "quiet": True, "ocr_backend": "ocria-nano", "image_mode": "off", "dpi": dpi}
    if pages:
        kw["target_pages"] = pages
    return LiteParse(**kw)


def clean_pages(pages: str | None) -> str | None:
    """Accept '1-3, 5' style page ranges; anything else is rejected."""
    if not pages or not pages.strip():
        return None
    p = re.sub(r"\s+", "", pages)
    if not re.fullmatch(r"\d+(-\d+)?(,\d+(-\d+)?)*", p):
        raise ValueError("Pages must look like 1-3,5")
    return p


def ocr(path: str, fmt: str = "markdown", pages: str | None = None) -> dict:
    """OCR one file. fmt: markdown | text | json."""
    ext = Path(path).suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Unsupported file type {ext}")
    t = time.time()
    pages = clean_pages(pages)
    with _lock:
        r = _parser(fmt, pages).parse(path)
    text, filled = r.text, 0
    if fmt == "markdown" and _pipe_tables(text) and any(
            c == "" for tb in _pipe_tables(text) for row in tb[1] for c in row):
        with _lock:
            second = _parser(fmt, pages, DPI_CHECK).parse(path).text
        text, filled = _fill_empty_cells(text, second)
    out = {
        "text": text,
        "filled_cells": filled,
        "total_pages": r.total_pages,
        "pages_read": len(r.pages),
        "seconds": round(time.time() - t, 2),
    }
    if fmt == "markdown":
        out["html"] = md_to_html(text)
        out["tables"] = len(md_tables(text))
    return out


def _pipe_tables(text: str) -> list:
    """Markdown pipe tables as (line indexes, rows of cells), separator rows excluded."""
    tables, idx, rows = [], [], []
    for i, line in enumerate(text.split("\n")):
        st = line.strip()
        if st.startswith("|"):
            if not _SEP.match(st):
                idx.append(i)
                rows.append(_cells(line))
        elif rows:
            tables.append((idx, rows))
            idx, rows = [], []
    if rows:
        tables.append((idx, rows))
    return tables


def _fill_empty_cells(primary: str, second: str) -> tuple[str, int]:
    """Fill empty cells of primary's tables from the second read, only where the two reads
    agree on the table's shape and on every first-column label."""
    lines = primary.split("\n")
    filled = 0
    for (idx, a), (_, b) in zip(_pipe_tables(primary), _pipe_tables(second)):
        if len(a) != len(b) or any(len(x) != len(y) or x[0] != y[0] for x, y in zip(a, b)):
            continue
        for li, ra, rb in zip(idx, a, b):
            if any(c == "" and d != "" for c, d in zip(ra, rb)):
                new = [d if c == "" and d != "" else c for c, d in zip(ra, rb)]
                filled += sum(1 for c, d in zip(ra, rb) if c == "" and d != "")
                lines[li] = "| " + " | ".join(new) + " |"
    return "\n".join(lines), filled


def ocr_json(path: str) -> dict:
    """Text lines with positions (PDF points) and OCR confidence, page by page."""
    with _lock:
        r = _parser("json", None).parse(path)
    r2 = lambda v: round(v, 2) if isinstance(v, float) else v  # noqa: E731
    return {
        "source": Path(path).name,
        "total_pages": r.total_pages,
        "pages": [{
            "page": pg.page_num, "width": r2(pg.width), "height": r2(pg.height),
            "lines": [{"text": t.text, "x": r2(t.x), "y": r2(t.y), "width": r2(t.width), "height": r2(t.height),
                       "confidence": r2(t.confidence)} for t in pg.text_items],
        } for pg in r.pages],
    }


def page_image(path: str, page: int) -> str:
    """PNG of one page as a data URL, for the preview pane."""
    with _lock:
        shots = LiteParse(quiet=True).screenshot(path, page_numbers=[int(page)])
    if not shots:
        return ""
    return "data:image/png;base64," + base64.b64encode(shots[0].image_bytes).decode()


_HTML_TABLE = re.compile(r"<table\b.*?</table>", re.I | re.S)


def md_to_html(text: str) -> str:
    """Markdown → HTML. OCR output is untrusted: all HTML is escaped, except tables,
    which are parsed and rebuilt from plain cell text (no attributes but colspan/rowspan)."""
    out, pos = [], 0
    for m in _HTML_TABLE.finditer(text):
        out.append(_md_part(text[pos:m.start()]))
        out.append(_table_html(_parse_html_table(m.group(0))))
        pos = m.end()
    out.append(_md_part(text[pos:]))
    return "\n".join(x for x in out if x)


def _md_part(chunk: str) -> str:
    if not chunk.strip():
        return ""
    return _md.markdown(html.escape(chunk, quote=False), extensions=["tables", "sane_lists"])


class _TableParser(HTMLParser):
    """Collects rows of (text, colspan, rowspan, is_header) from one HTML table."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            a = dict(attrs)
            span = lambda k: max(1, min(50, int(a[k]))) if str(a.get(k, "")).isdigit() else 1  # noqa: E731
            self._cell = {"text": [], "colspan": span("colspan"), "rowspan": span("rowspan"), "th": tag == "th"}
        elif tag == "br" and self._cell is not None:
            self._cell["text"].append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._cell["text"] = re.sub(r"\s+", " ", "".join(self._cell["text"])).strip()
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"].append(data)


def _parse_html_table(src: str) -> list:
    p = _TableParser()
    p.feed(src)
    return p.rows


def _table_html(rows: list) -> str:
    h = ["<table>"]
    for row in rows:
        h.append("<tr>")
        for c in row:
            tag = "th" if c["th"] else "td"
            span = (f' colspan="{c["colspan"]}"' if c["colspan"] > 1 else "") + \
                   (f' rowspan="{c["rowspan"]}"' if c["rowspan"] > 1 else "")
            h.append(f"<{tag}{span}>{html.escape(c['text'])}</{tag}>")
        h.append("</tr>")
    h.append("</table>")
    return "".join(h)


def _grid(rows: list) -> dict:
    """Lay out cells with col/row spans on a grid → {rows: [[str]], merges: [(r1, c1, r2, c2)]} (0-based)."""
    grid, merges, taken = [], [], set()
    for r, row in enumerate(rows):
        c = 0
        for cell in row:
            while (r, c) in taken:
                c += 1
            for dr in range(cell["rowspan"]):
                for dc in range(cell["colspan"]):
                    taken.add((r + dr, c + dc))
            while len(grid) <= r + cell["rowspan"] - 1:
                grid.append({})
            grid[r][c] = cell["text"]
            if cell["rowspan"] > 1 or cell["colspan"] > 1:
                merges.append((r, c, r + cell["rowspan"] - 1, c + cell["colspan"] - 1))
            c += cell["colspan"]
    width = max([max(g, default=-1) + 1 for g in grid] + [max((m[3] + 1 for m in merges), default=0)])
    return {"rows": [[g.get(i, "") for i in range(width)] for g in grid], "merges": merges}


# ---------- Tables → Excel ----------

_SEP = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def md_tables(text: str) -> list[dict]:
    """All tables in document order → [{rows: [[str]], merges: [...]}]."""
    found = []  # (position, table)
    for m in _HTML_TABLE.finditer(text):
        t = _grid(_parse_html_table(m.group(0)))
        if t["rows"]:
            found.append((m.start(), t))
    plain = _HTML_TABLE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    cur, start, offset = [], 0, 0
    for line in plain.splitlines(keepends=True):
        if line.strip().startswith("|"):
            if not cur:
                start = offset
            if not _SEP.match(line.strip()):
                cur.append(_cells(line))
        elif cur:
            found.append((start, {"rows": cur, "merges": []}))
            cur = []
        offset += len(line)
    if cur:
        found.append((start, {"rows": cur, "merges": []}))
    return [t for _, t in sorted(found, key=lambda x: x[0]) if len(t["rows"]) >= 1]


_NUM = re.compile(r"^\(?-?(\d{1,3}(,\d{2,3})*|\d+)(\.\d+)?\)?$")


def to_number(s: str):
    """'1,23,456.00' -> 123456.0, '(1,234)' -> -1234. Leaves IDs such as '0042' as text."""
    v = s.replace("₹", "").replace("Rs.", "").replace("$", "").strip()
    if not v or not _NUM.match(v):
        return None
    neg = v.startswith("(") and v.endswith(")")
    core = v.strip("()").replace(",", "")
    digits = core.lstrip("-").split(".")[0]
    if len(digits) > 1 and digits.startswith("0"):
        return None
    try:
        n = float(core)
    except ValueError:
        return None
    return -n if neg else n


def save_xlsx(text: str, dest: str, source_name: str) -> int:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    tables = md_tables(text)
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="0055A6")
    head_font = Font(bold=True, color="FFFFFF")
    if not tables:
        ws = wb.active
        ws.title = "No tables"
        ws["A1"] = f"No tables found in {source_name}"
    for n, tbl in enumerate(tables, 1):
        ws = wb.active if n == 1 else wb.create_sheet()
        ws.title = f"Table {n}"
        t = tbl["rows"]
        for r, row in enumerate(t, 1):
            for c, val in enumerate(row, 1):
                num = to_number(val) if r > 1 else None
                cell = ws.cell(row=r, column=c, value=num if num is not None else val)
                if num is not None:
                    cell.number_format = "#,##0.00" if "." in val else "#,##0"
                if r == 1:
                    cell.fill, cell.font = head_fill, head_font
                    cell.alignment = Alignment(wrap_text=True, vertical="center")
        for r1, c1, r2, c2 in tbl["merges"]:
            ws.merge_cells(start_row=r1 + 1, start_column=c1 + 1, end_row=r2 + 1, end_column=c2 + 1)
        for col in ws.columns:
            width = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, width + 2), 60)
        ws.freeze_panes = "A2"
    src = wb.create_sheet("Source")
    src["A1"], src["B1"] = "File", source_name
    src["A2"], src["B2"] = "Extracted", time.strftime("%Y-%m-%d %H:%M")
    src["A3"], src["B3"] = "Note", "Numbers were converted from OCR text; check against the source document."
    wb.save(dest)
    return len(tables)


def save_output(path: str, kind: str, dest: str, text: str) -> str:
    """kind: md | txt | xlsx | json. txt/json re-run the parse in that format."""
    name = Path(path).name
    if kind == "md":
        Path(dest).write_text(text, encoding="utf-8")
    elif kind == "txt":
        Path(dest).write_text(ocr(path, "text")["text"], encoding="utf-8")
    elif kind == "json":
        Path(dest).write_text(json.dumps(ocr_json(path), indent=1, ensure_ascii=False), encoding="utf-8")
    elif kind == "xlsx":
        save_xlsx(text, dest, name)
    else:
        raise ValueError(kind)
    return dest


def batch_files(folder: str) -> list[str]:
    return sorted(str(p) for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED)
