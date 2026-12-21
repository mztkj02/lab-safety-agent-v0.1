@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem ---------------------------------------------------------------------------
rem r875: 优先交给 start_gui.ps1（自动挑空闲端口 / 就绪提示 / 可选自动开浏览器）。
rem 找不到 start_gui.ps1 时退回内置的最小实现，保证单独拷一个 .bat 也能起。
rem
rem 用法：
rem   start_gui.bat                自动挑端口（从 8000 起，占用就 +1）
rem   start_gui.bat 8001           指定端口
rem   start_gui.bat 8001 0.0.0.0   指定端口 + 绑定地址
rem   start_gui.bat -CheckOnly     只做环境检查，不启动服务
rem   start_gui.bat -Open          启动后自动开默认浏览器
rem   start_gui.bat -Log           服务输出写进 reports\logs\gui_<date>.log
rem ---------------------------------------------------------------------------

if exist "%~dp0start_gui.ps1" goto :delegate
goto :legacy

:delegate
set "PS_ARGS="
set "ARG1=%~1"
if not defined ARG1 goto :delegate_raw
rem 第一个参数是纯数字 -> 当端口（保持 start_gui.bat 8001 的老用法）
for /f "delims=0123456789" %%A in ("%ARG1%") do goto :delegate_raw
set "PS_ARGS=-Port %ARG1%"
if not "%~2"=="" set "PS_ARGS=%PS_ARGS% -Host %~2"
goto :delegate_run

:delegate_raw
set "PS_ARGS=%*"

:delegate_run
echo [LabScope] start_gui.ps1 %PS_ARGS%
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_gui.ps1" %PS_ARGS%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo [ERROR] launcher exited with code %RC%.
  echo         Try: start_gui.bat -CheckOnly
  pause
)
exit /b %RC%

:legacy
rem 内置最小实现：没有 ps1 时用（只做端口选择 + 启动，没有就绪轮询）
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
