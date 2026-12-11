@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
)
"%PY%" scripts\check_env.py
"%PY%" src\main.py serve --host 127.0.0.1 --port 8000
pause
