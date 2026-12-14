"""Start-up log and visible error reporting.

The Windows build has no console, so without this a failure at start-up is silent: the user
double-clicks PKF-OCR.exe and nothing happens. This module:
  * writes a log to %LOCALAPPDATA%\\PKF OCR\\pkf-ocr.log (Mac/Linux: ~/.pkf-ocr/pkf-ocr.log),
  * sends print/stderr and pywebview's own log messages there,
  * records hard crashes (faulthandler),
  * shows any unhandled error in a message box, with the log's location.
Import it first, before anything else in the app.
"""

import faulthandler
import logging
import os
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

APP = "PKF OCR"


def _log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else None
    d = Path(base) / APP if base else Path.home() / ".pkf-ocr"
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write-test"
        probe.write_text("ok")
        probe.unlink()
        return d
    except OSError:
        d = Path(tempfile.gettempdir()) / "PKF-OCR"
        d.mkdir(parents=True, exist_ok=True)
        return d


LOG_PATH = _log_dir() / "pkf-ocr.log"

# Keep the last run's log next to this one, then start fresh.
try:
    if LOG_PATH.exists():
        LOG_PATH.replace(LOG_PATH.with_name("pkf-ocr.previous.log"))
except OSError:
    pass

_fh = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
faulthandler.enable(_fh)  # native crashes (access violations) still leave a trace

# PKF-OCR-debug.exe: the console build used for troubleshooting — log to the console as well.
DEBUG_BUILD = "debug" in Path(sys.executable).stem.lower() and sys.stdout is not None

# A windowed (no console) build has sys.stdout / sys.stderr = None.
if not DEBUG_BUILD:
    if sys.stdout is None or getattr(sys, "frozen", False):
        sys.stdout = _fh
    if sys.stderr is None or getattr(sys, "frozen", False):
        sys.stderr = _fh

_handlers = [logging.StreamHandler(_fh)] + ([logging.StreamHandler(sys.stdout)] if DEBUG_BUILD else [])
logging.basicConfig(
    level=logging.INFO, handlers=_handlers, force=True,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("pywebview").setLevel(logging.DEBUG)
log = logging.getLogger("pkf-ocr")
_t0 = time.perf_counter()


def step(msg: str) -> None:
    log.info("[%.1fs] %s", time.perf_counter() - _t0, msg)


def show_error(title: str, message: str) -> None:
    """A plain OS message box; works even when the window toolkit failed to load."""
    log.error("%s: %s", title, message)
    if os.environ.get("PKF_OCR_NO_DIALOG"):  # automated tests
        return
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10 | 0x40000)  # error icon, topmost
        elif sys.platform == "darwin":
            import subprocess
            safe = message.replace('"', "'")
            subprocess.run(["osascript", "-e", f'display alert "{title}" message "{safe}"'], timeout=300)
    except Exception:
        pass


def fatal(exc: BaseException) -> None:
    log.error("Fatal error\n%s", "".join(traceback.format_exception(exc)))
    show_error(
        f"{APP} could not start",
        f"{APP} could not start.\n\n{type(exc).__name__}: {exc}\n\n"
        f"Please send this file to IT support:\n{LOG_PATH}")


def _excepthook(t, e, tb):
    fatal(e)


def _thread_excepthook(args):
    log.error("Error in thread %s\n%s", args.thread and args.thread.name,
              "".join(traceback.format_exception(args.exc_value)))


sys.excepthook = _excepthook
threading.excepthook = _thread_excepthook

if DEBUG_BUILD:
    print(f"Log file: {LOG_PATH}", flush=True)
step(f"{APP} starting — python {sys.version.split()[0]}, frozen={getattr(sys, 'frozen', False)}, "
     f"exe={sys.executable}, platform={sys.platform}, cwd={os.getcwd()}")
