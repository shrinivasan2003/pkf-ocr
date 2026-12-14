@echo off
REM Build PKF OCR on a Windows 10/11 x64 PC.
REM Needs: Python 3.12 (python.org, "Add to PATH") and Inno Setup 6 (for the installer step).
REM Run from the project root:  build\build_windows.bat
setlocal
cd /d "%~dp0\.."

if not exist .venv-win (py -3.12 -m venv .venv-win || python -m venv .venv-win)
call .venv-win\Scripts\activate.bat || exit /b 1
python -m pip install --upgrade pip
pip install -r requirements.txt || exit /b 1

REM Download the OCRia-nano model + Windows ONNX Runtime (prints the model licence).
python -c "from liteparse import models; models.pull('ocria-nano')" || exit /b 1

pyinstaller build\pkf_ocr.spec --noconfirm --distpath dist --workpath build\work || exit /b 1
python build\smoke_test.py dist\PKF-OCR || exit /b 1

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% build\installer.iss || exit /b 1
  echo Installer: dist\PKF-OCR-Setup-1.0.0.exe
) else (
  echo Inno Setup not found - skipped installer. Portable app: dist\PKF-OCR\PKF-OCR.exe
)
endlocal
