"""Windows start-up test: copy the built app, mark every file as downloaded from the internet
(as Explorer does when unzipping a downloaded zip), then run `PKF-OCR.exe --selftest`.

Usage: python build/startup_test.py dist/PKF-OCR [--no-fix] [--window]
  --window  opens the real window (WebView2) instead of only loading the toolkit.
  --no-fix  removes the fix (config file + unblocking) to show the crash reproduces.
Exit 0 = the window toolkit (pythonnet) and the OCR model load.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

src, no_fix = Path(sys.argv[1]), "--no-fix" in sys.argv
mode = "--windowtest" if "--window" in sys.argv else "--selftest"
work = Path(tempfile.mkdtemp()) / "PKF-OCR"
shutil.copytree(src, work)
if no_fix:
    (work / "PKF-OCR.exe.config").unlink(missing_ok=True)
for p in work.rglob("*"):
    if p.is_file():
        with open(str(p) + ":Zone.Identifier", "w") as f:
            f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
dll = work / "_internal" / "pythonnet" / "runtime" / "Python.Runtime.dll"
print("marked as downloaded:", os.path.exists(str(dll) + ":Zone.Identifier") or "(check)")

out = work.parent / "selftest.json"
env = dict(os.environ, PKF_OCR_NO_DIALOG="1", **({"PKF_OCR_NO_UNBLOCK": "1"} if no_fix else {}))
p = subprocess.Popen([str(work / "PKF-OCR.exe"), mode, str(out)], env=env)
try:
    code = p.wait(timeout=90)
except subprocess.TimeoutExpired:
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print("FAIL: app did not exit within 90 s (an error dialog was showing)")
    sys.exit(1)
print(out.read_text() if out.exists() else "no self-test output")
log = Path(os.environ.get("LOCALAPPDATA", "")) / "PKF OCR" / "pkf-ocr.log"
print("---- app log ----\n" + (log.read_text(errors="replace")[-6000:] if log.exists() else "(no log)"))
ok = code == 0 and out.exists() and json.loads(out.read_text()).get("ok")
if mode == "--windowtest" and ok and log.exists():
    ok = "WebView2 browser ready" in log.read_text(errors="replace")  # diagnostics hooks ran
    print("diagnostic hooks:", "logged" if ok else "MISSING")
print("PASS" if ok else f"FAIL (exit {code})")
sys.exit(0 if ok else 1)
