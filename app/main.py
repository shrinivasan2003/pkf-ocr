"""PKF OCR — desktop app (pywebview window + local HTML UI)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import winfix

_UNBLOCKED = winfix.unblock_bundle()  # before webview loads pythonnet

import webview  # noqa: E402
from webview.dom import DOMEventHandler

import brand
import engine

UI = engine.resource_dir() / "ui" / "index.html"
LICENCE = engine.resource_dir() / "licences" / "OCRia-nano-LICENSE.txt"
if not LICENCE.exists():  # running from source
    LICENCE = Path(__file__).resolve().parent.parent / "licences" / "OCRia-nano-LICENSE.txt"

FILE_TYPES = ("Documents (*.pdf;*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.bmp;*.webp)", "All files (*.*)")


def _describe(path: str) -> dict:
    p = Path(path)
    return {"path": str(p), "name": p.name, "size": p.stat().st_size, "ext": p.suffix.lower()}


class Api:
    def __init__(self):
        self._window = None
        self._launch = []

    def launch_files(self):
        files, self._launch = self._launch, []
        return files

    # ---- info ----
    def info(self):
        return {
            "app": brand.APP_NAME, "version": brand.APP_VERSION, "firm": brand.FIRM_NAME,
            "evaluation": brand.EVALUATION, "evaluation_notice": brand.EVALUATION_NOTICE,
            "show_evaluation": brand.SHOW_EVALUATION_BANNER, "show_about": brand.SHOW_ABOUT,
            "engine": brand.ENGINE_NAME, "credit": brand.ENGINE_CREDIT, "link": brand.ENGINE_LINK,
            "status": engine.engine_status(),
        }

    def licence(self):
        return LICENCE.read_text(encoding="utf-8") if LICENCE.exists() else "Licence file missing."

    # ---- input ----
    def pick_files(self):
        res = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True, file_types=FILE_TYPES)
        return [_describe(p) for p in (res or []) if Path(p).suffix.lower() in engine.SUPPORTED]

    def pick_folder(self):
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if not res:
            return None  # cancelled
        return [_describe(p) for p in engine.batch_files(res[0])]

    # ---- OCR ----
    def js_error(self, msg):
        print("JS error:", str(msg)[:500], file=sys.stderr, flush=True)

    def run(self, path, pages=""):
        try:
            return {"ok": True, **engine.ocr(path, "markdown", pages)}
        except Exception as e:  # shown in the UI
            return {"ok": False, "error": str(e)}

    def plain_text(self, path, pages=""):
        try:
            return {"ok": True, **engine.ocr(path, "text", pages)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def preview(self, path, page=1):
        try:
            return {"ok": True, "src": engine.page_image(path, page)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---- output ----
    def save(self, path, kind, text):
        stem = Path(path).stem
        default = f"{stem}.{kind}"
        res = self._window.create_file_dialog(
            webview.FileDialog.SAVE, directory=str(Path(path).parent), save_filename=default)
        if not res:
            return {"ok": False, "cancelled": True}
        dest = res if isinstance(res, str) else res[0]
        if not dest.lower().endswith("." + kind):
            dest += "." + kind
        try:
            engine.save_output(path, kind, dest, text)
            return {"ok": True, "dest": dest}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def save_all(self, items):
        """items: [{path, text}] → <folder>/<name>.md and .xlsx (when tables exist)."""
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if not res:
            return {"ok": False, "cancelled": True}
        folder = Path(res[0])
        written = []
        for it in items:
            stem = Path(it["path"]).stem
            md = folder / f"{stem}.md"
            md.write_text(it["text"], encoding="utf-8")
            written.append(md.name)
            if engine.md_tables(it["text"]):
                x = folder / f"{stem}.xlsx"
                engine.save_xlsx(it["text"], str(x), Path(it["path"]).name)
                written.append(x.name)
        return {"ok": True, "folder": str(folder), "files": written}

    def reveal(self, path):
        p = Path(path)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(p)] if p.is_file() else ["explorer", str(p)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)] if p.is_file() else ["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p.parent if p.is_file() else p)])

    def open_link(self, url):
        if url == brand.ENGINE_LINK:  # only the attribution link
            import webbrowser
            webbrowser.open(url)


def _bind_drop(window, api):
    def on_drop(e):
        files = e.get("dataTransfer", {}).get("files", [])
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        items = []
        for p in paths:
            if os.path.isdir(p):
                items += [_describe(x) for x in engine.batch_files(p)]
            elif Path(p).suffix.lower() in engine.SUPPORTED:
                items.append(_describe(p))
        window.evaluate_js(f"window.App && window.App.addFiles({json.dumps(items)})")

    window.dom.document.events.dragover += DOMEventHandler(lambda e: None, prevent_default=True)
    window.dom.document.events.drop += DOMEventHandler(on_drop, prevent_default=True)


def selftest(out_path: str) -> int:
    """`PKF-OCR.exe --selftest result.json`: load the window toolkit (pythonnet on Windows)
    and the OCR model without opening a window. Used by the build to catch start-up failures."""
    result = {"unblocked": _UNBLOCKED}
    try:
        import importlib
        result["gui"] = importlib.import_module("webview.guilib").initialize().__name__
        result["engine"] = engine.engine_status()
        result["ok"] = bool(result["engine"]["ok"])
    except Exception as e:  # report, don't crash
        import traceback
        result.update(ok=False, error=repr(e), trace=traceback.format_exc())
    Path(out_path).write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0 if result["ok"] else 1


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    api = Api()
    window = webview.create_window(
        brand.APP_NAME + (" — Evaluation" if brand.EVALUATION and brand.SHOW_EVALUATION_BANNER else ""),
        url=str(UI), js_api=api, width=1320, height=860, min_size=(980, 640),
        background_color="#F4F7FB", text_select=True)
    api._window = window
    # Files passed on the command line (e.g. dropped onto the .exe icon or "Open with").
    api._launch = [_describe(p) for p in sys.argv[1:]
                   if Path(p).is_file() and Path(p).suffix.lower() in engine.SUPPORTED]
    window.events.loaded += lambda: _bind_drop(window, api)
    icon = engine.resource_dir() / "assets" / "icon.png"
    webview.start(icon=str(icon) if icon.exists() else None, debug=bool(os.environ.get("CCOCR_DEBUG")))


if __name__ == "__main__":
    main()
