<#
.SYNOPSIS
  重新构建 LabScope.exe（r885 最小启动器，PyInstaller --onefile）。

.DESCRIPTION
  只打包 scripts\launcher_r885.py（标准库）：exe 不含 app / 依赖 / 模型，
  运行时找到项目根（exe 所在目录或其上级里的 src\main.py），
  先调用 start_gui.ps1 -Open，失败再回退到 .venv 的 python src\main.py serve。
  构建用独立 venv：reports\fusion\qa\launcher_r885_work\build_venv（不污染项目 .venv）。
  产物：reports\fusion\qa\launcher_r885_work\dist\LabScope.exe，再复制到项目根 LabScope.exe。

  需要：Python 3.9+、网络（首次 pip install pyinstaller）、ui\labscope_r885.ico。

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe_r885.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe_r885.ps1 -Force
#>
[CmdletBinding()]
param(
    [switch]$Force,
    [switch]$NoCopy
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root 'reports\fusion\qa\launcher_r885_work'
$venv = Join-Path $work 'build_venv'
$py = Join-Path $venv 'Scripts\python.exe'
$src = Join-Path $root 'scripts\launcher_r885.py'
$icon = Join-Path $root 'ui\labscope_r885.ico'
$dist = Join-Path $work 'dist'
$exe = Join-Path $dist 'LabScope.exe'
$final = Join-Path $root 'LabScope.exe'

if (-not (Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing launcher source: $src" }
if (-not (Test-Path -LiteralPath $icon -PathType Leaf)) { throw "Missing icon: $icon" }
New-Item -ItemType Directory -Force -Path $work | Out-Null

if ($Force -and (Test-Path -LiteralPath $venv)) {
    Write-Host "[build] -Force: removing build venv $venv"
    Remove-Item -LiteralPath $venv -Recurse -Force
}
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) {
    Write-Host "[build] creating build venv: $venv"
    & (Get-Command python -ErrorAction Stop).Source -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed' }
}
& $py -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host '[build] installing pyinstaller into the build venv ...'
    & $py -m pip install --disable-pip-version-check pyinstaller
    if ($LASTEXITCODE -ne 0) { throw 'pip install pyinstaller failed (network?)' }
}

Write-Host "[build] PyInstaller --onefile $src"
& $py -m PyInstaller --noconfirm --clean --onefile --name LabScope `
    --icon $icon --distpath $dist --workpath (Join-Path $work 'build') --specpath $work $src
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'PyInstaller build failed' }
if (-not $NoCopy) {
    Copy-Item -LiteralPath $exe -Destination $final -Force
}
$info = Get-Item -LiteralPath $exe
Write-Host ("[build] OK: {0} ({1:N1} MB)" -f $exe, ($info.Length / 1MB))
if (-not $NoCopy) {
    Write-Host ("[build] copied to: {0} ({1:N1} MB)" -f $final, ((Get-Item -LiteralPath $final).Length / 1MB))
}
Write-Host '[build] smoke test:  .\LabScope.exe --help'
