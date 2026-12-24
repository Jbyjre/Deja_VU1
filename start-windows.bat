@echo off
rem Deja Vu1: double-click to start the dashboard. It stops by itself 5 minutes after its last page closes, and never starts with the computer.
rem It runs on Python 3.8 or newer. Without one, install.ps1 gets a copy from python.org that only Deja Vu1 uses.
setlocal
cd /d "%~dp0"
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "OWN=%LOCALAPPDATA%\DejaVu1\python\python.exe"
if not exist start.py (
  echo This file was opened from inside the zip, so Deja Vu1 is being installed the other way: into a folder of its own.
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://deja-vu1.pages.dev/install.ps1 | iex"
  pause
  exit /b
)
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul && set "PY=python"
if not defined PY for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do if exist "%%~d\python.exe" set PY="%%~d\python.exe"
if not defined PY if not exist "%OWN%" powershell -NoProfile -ExecutionPolicy Bypass -File frontend\install.ps1 -PythonOnly
if not defined PY if exist "%OWN%" set PY="%OWN%"
if not defined PY (
  echo.
  echo Deja Vu1 needs Python. Get it from https://www.python.org/downloads/ and double-click this file again.
  pause
  exit /b 1
)
rem When an update replaces this file while start.py runs, Windows goes on reading the new one at the same byte. So the line
rem after start.py stays at byte 1759, as in every version since 0.20.103 (tests/test_install_scripts.py).
rem .......................................................................................................................................................
%PY% start.py
if errorlevel 1 (
  echo.
  echo Deja Vu1 couldn't start. The reason is printed above. Its notes are in backend\data\logs.
)
pause
