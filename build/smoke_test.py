"""Check a built app folder: the bundled OCRia-nano model loads and reads the sample invoice.

Usage: python build/smoke_test.py dist/PKF-OCR   (or the .app's Contents/Frameworks folder on macOS)
"""
import os
import sys
from pathlib import Path

root = Path(sys.argv[1])
hits = [p.parent.parent for p in root.rglob("models/ocria-nano/manifest.json")]
if not hits:
    sys.exit(f"FAIL: no bundled models/ocria-nano under {root}")
os.environ["LITEPARSE_MODEL_DIR"] = str(hits[0])

from liteparse import LiteParse, models  # noqa: E402

m = [x for x in models.list() if x.name == "ocria-nano"]
assert m and m[0].complete, f"FAIL: bundled model incomplete: {m}"
assert str(hits[0]) in m[0].path, f"FAIL: model loaded from {m[0].path}, not the bundle"
sample = Path(__file__).with_name("sample_invoice.png")
text = LiteParse(output_format="markdown", quiet=True, ocr_backend="ocria-nano", dpi=300).parse(str(sample)).text
for needle in ["INV-2026-1042", "| Cloud SQL (MySQL 8) | 1 |", "62,292.20"]:
    assert needle in text, f"FAIL: '{needle}' not in OCR output:\n{text}"
exe = [p for p in root.rglob("PKF-OCR*") if p.is_file() and p.suffix in ("", ".exe")]
assert exe, "FAIL: PKF-OCR executable missing"
print("OK: bundled model", m[0].version, "read the sample invoice; executable", exe[0].name)
