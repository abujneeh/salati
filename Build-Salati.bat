@echo off
setlocal
cd /d "%~dp0"
title Salati 1.5.3 build
set PYTHONUTF8=1
echo Close Salati completely first: right-click its icon near the clock and choose full exit.
pause
if not exist .venv\Scripts\python.exe py -3.15 -m venv .venv
if not exist .venv\Scripts\python.exe "%LOCALAPPDATA%\Programs\Python\Python315\python.exe" -m venv .venv
if not exist .venv\Scripts\python.exe goto bad
echo [1/3] Installing build tools...
.venv\Scripts\python.exe -m pip install -q -r requirements-build.txt || goto bad
echo [2/3] Running tests. Small windows may flash for a moment...
.venv\Scripts\python.exe -m unittest discover > tests.txt 2>&1 || goto tests
echo [3/3] Building Salati.exe...
.venv\Scripts\python.exe -m PyInstaller --noconfirm --workpath build\standalone PrayerDesk.spec > build.txt 2>&1 || goto bad
echo DONE. Opening the new version.
start "" "dist\Salati.exe"
pause
exit /b 0
:tests
echo Some tests failed. Nothing was built. Send Claude the file tests.txt
pause
exit /b 1
:bad
echo Build stopped. Take a photo of this window and send it to Claude.
pause
exit /b 1
