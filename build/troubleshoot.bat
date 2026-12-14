@echo off
rem PKF OCR - troubleshooting. Runs the app with a console that shows every start-up step.
rem Send a screenshot of this window (or the file PKF-OCR-troubleshoot.txt) to support.
cd /d "%~dp0"
echo PKF OCR troubleshooting - %DATE% %TIME%
echo Folder: %CD%
echo Windows: & ver
echo.
"%~dp0PKF-OCR-debug.exe" 2>&1
echo.
echo ===== App ended with exit code %ERRORLEVEL% =====
if exist "%LOCALAPPDATA%\PKF OCR\pkf-ocr.log" (echo Log: %LOCALAPPDATA%\PKF OCR\pkf-ocr.log) else (echo No log file was written - the app was stopped before it started.)
echo.
pause
