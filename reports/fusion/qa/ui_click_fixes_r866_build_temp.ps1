$ErrorActionPreference = 'Stop'
$proj = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$tmp = 'D:\XHHinfo\tmp\r866_ui_click_fix'
$root = Join-Path $tmp 'root'
$py = Join-Path $proj '.venv\Scripts\python.exe'
$port = 8137

# stop an old r866 temp server (only 8137; never touches 8000/8123)
$conns = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if ($conns) { $conns | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }
Start-Sleep -Milliseconds 800

if (Test-Path $root) { cmd /c rmdir /s /q "$root" }
New-Item -ItemType Directory -Path $root -Force | Out-Null
Push-Location $proj
foreach ($d in 'ui','src','app','configs','config','knowledge','rules','versions','memory','plugins') {
  if (Test-Path $d) {
    robocopy $d (Join-Path $root $d) /E /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy $d failed: $LASTEXITCODE" }
  }
}
New-Item -ItemType Directory -Path (Join-Path $root 'reports\uploads\20261211_103051') -Force | Out-Null
Copy-Item 'reports\uploads\20261211_103051\synth_ppe_missing_01.jpg' (Join-Path $root 'reports\uploads\20261211_103051\')
if (Test-Path '.env') {
  Copy-Item '.env' (Join-Path $root '.env')
  $lines = Get-Content (Join-Path $root '.env') -Encoding UTF8 | ForEach-Object {
    if ($_ -match '^SAFETY_LLM_API_KEY=') { 'SAFETY_LLM_API_KEY=' } else { $_ }
  }
  Set-Content (Join-Path $root '.env') $lines -Encoding UTF8
}
& $py (Join-Path $PSScriptRoot 'ui_click_fixes_r866_seed_temp.py') $root
Pop-Location

Write-Output "temp root built: $root (port $port). Start the server separately as a managed background job:"
Write-Output "  workdir=$root ; <project>\.venv\Scripts\python.exe src\main.py serve --port $port"

