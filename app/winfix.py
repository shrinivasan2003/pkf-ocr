"""Windows: clear the "downloaded from the internet" mark from the app's own files.

When the portable zip is unzipped with Explorer, every file inherits the zip's Mark of the Web
(an NTFS stream named Zone.Identifier). .NET Framework then refuses to load pythonnet's
Python.Runtime.dll, and the window fails with "Failed to resolve Python.Runtime.Loader.Initialize".
Removing the mark from files inside the app's own folder fixes it. Must run before importing webview.
"""

import os
import sys
from pathlib import Path


def unblock_bundle() -> int:
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or os.environ.get("PKF_OCR_NO_UNBLOCK"):
        return 0
    root = Path(sys.executable).parent  # the app folder: PKF-OCR.exe and _internal\
    cleared = 0
    for p in root.rglob("*"):
        if p.suffix.lower() in (".dll", ".exe", ".pyd", ".config") and p.is_file():
            try:
                os.remove(str(p) + ":Zone.Identifier")
                cleared += 1
            except OSError:
                pass  # no mark, or a read-only install folder (the installer does not add marks)
    return cleared
