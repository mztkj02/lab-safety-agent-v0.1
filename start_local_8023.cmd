@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "SAFETY_GUI_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%SAFETY_GUI_PYTHON%" set "SAFETY_GUI_PYTHON=python"
if not exist "%~dp0.venv\Scripts\python.exe" if exist "%~dp0..\lab-safety-agent-v0.1-1218noon\.venv\Lib\site-packages" set "SAFETY_GUI_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%~dp0.venv\Scripts\python.exe" if exist "%~dp0..\lab-safety-agent-v0.1-1218noon\.venv\Lib\site-packages" set "PYTHONPATH=%~dp0..\lab-safety-agent-v0.1-1218noon\.venv\Lib\site-packages"
if /i "%~1"=="check" (
  "%SAFETY_GUI_PYTHON%" scripts\check_env.py
  exit /b
)
set "LABSCOPE_LOCAL_UNLOCK=1"
"%SAFETY_GUI_PYTHON%" src\main.py serve --port 8023
if errorlevel 1 pause

