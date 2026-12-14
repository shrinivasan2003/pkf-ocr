# PyInstaller spec — PKF OCR (Windows .exe folder, or macOS .app for testing).
# Run from the project root:  pyinstaller build/pkf_ocr.spec --noconfirm
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
APP = ROOT / "app"
sys.path.insert(0, str(APP))
import brand  # noqa: E402

# The OCRia-nano package (models + this platform's ONNX Runtime), from `lit models pull ocria-nano`.
from liteparse import models  # noqa: E402

model_src = os.environ.get("OCRIA_MODEL_SRC") or next(
    (m.path for m in models.list() if m.name == "ocria-nano" and m.complete), None)
if not model_src or not (Path(model_src) / "manifest.json").exists():
    raise SystemExit("OCRia-nano model not found: run  python -c \"from liteparse import models; models.pull('ocria-nano')\"")

datas = [
    (str(APP / "ui"), "ui"),
    (str(APP / "assets"), "assets"),
    (str(ROOT / "licences"), "licences"),
    (str(model_src), "models/ocria-nano"),
]
binaries, hiddenimports = [], ["brand", "engine", "winfix", "startlog", "winhooks"]
for pkg in ("liteparse", "webview"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
if sys.platform == "win32":
    for pkg in ("clr_loader", "pythonnet"):
        try:
            d, b, h = collect_all(pkg)
            datas += d
            binaries += b
            hiddenimports += h
        except Exception:
            pass

a = Analysis(
    [str(APP / "main.py")],
    pathex=[str(APP)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "numpy.tests", "PIL.ImageQt", "PyQt5", "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)

is_win = sys.platform == "win32"
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PKF-OCR",
    console=False,
    icon=str(APP / "assets" / ("icon.ico" if is_win else "icon.icns")),
    version=str(ROOT / "build" / "version_info.txt") if is_win else None,
    upx=False,
)
extra = []
if is_win:
    # Same app with a console and the loader's own trace, for diagnosing PCs where the app
    # does not open. Run it via "Troubleshoot PKF OCR.bat" so the window stays open.
    extra.append(EXE(
        pyz, a.scripts, [], exclude_binaries=True, name="PKF-OCR-debug", console=True, debug="all",
        icon=str(APP / "assets" / "icon.ico"), version=str(ROOT / "build" / "version_info.txt"), upx=False))
coll = COLLECT(exe, *extra, a.binaries, a.datas, name="PKF-OCR", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="PKF OCR.app",
        icon=str(APP / "assets" / "icon.icns"),
        bundle_identifier="com.pkfss.ocr",
        info_plist={"CFBundleShortVersionString": brand.APP_VERSION, "NSHighResolutionCapable": True},
    )

if is_win:
    # Let .NET Framework load pythonnet's DLL even if Windows marked the files as downloaded.
    import shutil
    out = Path(DISTPATH) / "PKF-OCR"
    shutil.copy(ROOT / "build" / "PKF-OCR.exe.config", out / "PKF-OCR.exe.config")
    shutil.copy(ROOT / "build" / "PKF-OCR.exe.config", out / "PKF-OCR-debug.exe.config")
    shutil.copy(ROOT / "build" / "troubleshoot.bat", out / "Troubleshoot PKF OCR.bat")
