"""PKF OCR — desktop app (pywebview window + local HTML UI)."""

import startlog  # first: log file + visible errors (the Windows build has no console)

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

try:
    import winfix

    _UNBLOCKED = winfix.unblock_bundle()  # before webview loads pythonnet
    startlog.step(f"cleared download mark from {_UNBLOCKED} files")

    import webview
    from webview.dom import DOMEventHandler

    import brand
    import engine
    startlog.step("modules loaded")
except Exception as _e:
    startlog.fatal(_e)
    sys.exit(1)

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
        startlog.log.warning("JS error: %s", str(msg)[:500])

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


def _check_renderer() -> bool:
    """Windows: the UI needs Microsoft Edge WebView2. Without it pywebview silently falls back
    to Internet Explorer (MSHTML), which cannot run the app's page."""
    if sys.platform != "win32":
        return True
    import importlib
    gui = importlib.import_module("webview.guilib").initialize()
    renderer = getattr(gui, "renderer", "?")
    startlog.step(f"window toolkit: {gui.__name__}, renderer: {renderer}")
    if renderer == "mshtml":
        startlog.show_error(
            f"{brand.APP_NAME} needs Microsoft Edge WebView2",
            f"{brand.APP_NAME} needs the Microsoft Edge WebView2 Runtime, which is not installed "
            "on this PC (or .NET Framework is older than 4.6.2).\n\n"
            "Ask IT to install \"Microsoft Edge WebView2 Runtime (Evergreen)\" from Microsoft, "
            "then open the app again.\n\nLog file:\n" + str(startlog.LOG_PATH))
        return False
    try:
        import winhooks
        winhooks.install()
    except Exception:
        startlog.log.exception("could not install window diagnostics")
    return True


def window_test(out_path: str) -> int:
    """`PKF-OCR.exe --windowtest result.json`: open the real window, wait until the page and its
    Python bridge are ready, record the result, close. Used by the build on a real Windows runner."""
    result = {"unblocked": _UNBLOCKED, "ok": False}

    def finish():
        Path(out_path).write_text(json.dumps(result, indent=1), encoding="utf-8")

    try:
        if not _check_renderer():
            result["error"] = "WebView2 missing"
            finish()
            return 1
        api = Api()
        window = webview.create_window(brand.APP_NAME, url=str(UI), js_api=api, width=1100, height=760)
        api._window = window

        def on_loaded():
            import time
            for _ in range(40):  # up to 20 s for the page's script and the js_api bridge
                state = window.evaluate_js(
                    "JSON.stringify({app: !!window.App, api: !!(window.pywebview && window.pywebview.api),"
                    " title: (document.querySelector('.app-name')||{}).textContent || document.title})")
                result["page"] = json.loads(state) if state else None
                if result["page"] and result["page"]["app"] and result["page"]["api"]:
                    result["ok"] = True
                    break
                time.sleep(0.5)
            startlog.step(f"window test: {result}")
            finish()
            window.destroy()

        def watchdog():
            import time
            time.sleep(60)
            if result.get("ok"):  # page loaded fine; the window just did not close
                os._exit(0)
            result.setdefault("error", "window did not load within 60 s")
            finish()
            os._exit(2)

        window.events.loaded += lambda: threading.Thread(target=on_loaded, daemon=True).start()
        threading.Thread(target=watchdog, daemon=True).start()
        webview.start(storage_path=str(startlog.LOG_PATH.parent / "webview"))
    except Exception as e:
        import traceback
        result.update(ok=False, error=repr(e), trace=traceback.format_exc())
        finish()
    return 0 if result["ok"] else 1


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    if len(sys.argv) >= 3 and sys.argv[1] == "--windowtest":
        sys.exit(window_test(sys.argv[2]))
    if not _check_renderer():
        sys.exit(1)
    api = Api()
    window = webview.create_window(
        brand.APP_NAME + (" — Evaluation" if brand.EVALUATION and brand.SHOW_EVALUATION_BANNER else ""),
        url=str(UI), js_api=api, width=1320, height=860, min_size=(980, 640),
        background_color="#F4F7FB", text_select=True)
    api._window = window
    # Files passed on the command line (e.g. dropped onto the .exe icon or "Open with").
    api._launch = [_describe(p) for p in sys.argv[1:]
                   if Path(p).is_file() and Path(p).suffix.lower() in engine.SUPPORTED]
    def on_loaded():
        startlog.step("window loaded")
        _bind_drop(window, api)

    window.events.loaded += on_loaded
    window.events.shown += lambda: startlog.step("window shown")
    window.events.closed += lambda: startlog.step("window closed")
    icon = engine.resource_dir() / "assets" / "icon.png"
    # A fixed, writable WebView2 data folder (the default is a temp folder that some PCs restrict).
    storage = startlog.LOG_PATH.parent / "webview"
    startlog.step(f"starting window (WebView2 data: {storage})")
    webview.start(icon=str(icon) if icon.exists() else None, debug=bool(os.environ.get("CCOCR_DEBUG")),
                  storage_path=str(storage))
    startlog.step("exit")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        startlog.fatal(e)
        sys.exit(1)
