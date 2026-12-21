@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
)

rem r864: port/host are configurable. Usage:
rem   start_gui.bat            -> 8000 (or SAFETY_GUI_PORT)
rem   start_gui.bat 8001       -> argument wins
rem   start_gui.bat 8001 0.0.0.0
set "PORT=%~1"
if not defined PORT set "PORT=%SAFETY_GUI_PORT%"
if not defined PORT set "PORT=8000"
set "HOST=%~2"
if not defined HOST set "HOST=%SAFETY_GUI_HOST%"
if not defined HOST set "HOST=127.0.0.1"

echo [LabScope] Starting on http://%HOST%:%PORT% (port: argument ^> SAFETY_GUI_PORT ^> 8000)
call "%PY%" scripts\check_env.py
call "%PY%" src\main.py serve --host %HOST% --port %PORT%
if errorlevel 1 (
  echo.
  echo [ERROR] Server exited. If port %PORT% is in use, try: start_gui.bat 8001
)
pause
