# PKF OCR

Desktop OCR app for PKF Sridhar & Santhanam LLP. Open or drop PDFs and scans; get text and
tables back; save as Excel (tables, merged cells kept), Markdown, plain text or JSON with positions.
Everything runs offline on the PC — no document is uploaded.

**Engine:** OCRia-nano 1.5 by LlamaIndex, run through LiteParse. **Licence:** the OCRia-nano
Model License bars use by organisations over US$2M revenue without a commercial licence.
Do not roll out to staff until the LlamaIndex licence (request draft in
`LlamaIndex_OCRia-nano_licence_request.md`) is signed. Keep the engine credit in the footer
and `licences/` unless the signed licence says otherwise.

## Layout
- `app/main.py` — window (pywebview) and the Python API the screen calls
- `app/engine.py` — OCR, table parsing, Excel/Markdown/JSON export
- `app/brand.py` — app name, firm name, and the evaluation/About switches
- `app/ui/` — screen (HTML/CSS/JS), PKF logo
- `build/` — PyInstaller spec, Windows version info, Inno Setup installer, build script, smoke test

## Run from source (Mac)
```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -c "from liteparse import models; models.pull('ocria-nano')"
cd app && ../.venv/bin/python main.py
```

## Build the Windows EXE
Either:
- **Windows PC** (Python 3.12 + Inno Setup 6): run `build\build_windows.bat` from the project root.
  Output: `dist\PKF-OCR-Setup-1.0.0.exe` (installer) and `dist\PKF-OCR\PKF-OCR.exe` (portable).
- **GitHub Actions:** push this folder to a private repo and run the "Windows EXE" workflow;
  download the installer and portable zip from the run's artifacts.

Target PCs need Windows 10/11 x64 with Microsoft Edge WebView2 (built into Windows 11 and current Windows 10).

## Notes on accuracy
The engine can drop a lone character in a table cell (seen: a Qty of "1"), and which cell
changes with resolution. Tables are read at 300 dpi; if a table has empty cells it is read again
at 250 dpi and only those empty cells are filled when both reads agree on the table's shape.
The screen says when this happened. Excel export converts amounts to numbers (Indian and
Western grouping, brackets as negatives); always check figures against the source.
