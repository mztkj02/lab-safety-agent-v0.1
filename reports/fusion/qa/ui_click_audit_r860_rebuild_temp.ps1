$ErrorActionPreference = 'Stop'
$proj = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$tmp = 'D:\XHHinfo\tmp\r860_ui_click_audit'
$root = Join-Path $tmp 'root'
$py = Join-Path $proj '.venv\Scripts\python.exe'

# 1) stop temp server (only 8123, never 8000)
$conns = Get-NetTCPConnection -State Listen -LocalPort 8123 -ErrorAction SilentlyContinue
if ($conns) { $conns | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }
Start-Sleep -Milliseconds 800

# 2) fresh copy of the temp root (never touches the live project root)
if (Test-Path $root) { cmd /c rmdir /s /q "$root" }
New-Item -ItemType Directory -Path $root -Force | Out-Null
Push-Location $proj
foreach ($d in 'ui','src','app','configs','config','knowledge','rules','versions','plugins','memory','candidates','dataset','legacy','vision','docs') {
  robocopy $d (Join-Path $root $d) /E /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy $d failed: $LASTEXITCODE" }
}
New-Item -ItemType Directory -Path (Join-Path $root 'reports') -Force | Out-Null
robocopy reports (Join-Path $root 'reports') /LEV:1 /NFL /NDL /NJH /NJS /NP | Out-Null
foreach ($d in 'sessions','uploads','twin') {
  robocopy (Join-Path 'reports' $d) (Join-Path $root "reports\$d") /E /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy reports\$d failed: $LASTEXITCODE" }
}
robocopy data (Join-Path $root 'data') /E /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy data failed: $LASTEXITCODE" }
cmd /c mklink /J "$root\models" "$proj\models" | Out-Null
cmd /c mklink /J "$root\weights" "$proj\weights" | Out-Null
Copy-Item (Join-Path $proj '.env') (Join-Path $root '.env')
(Get-Content (Join-Path $root '.env') -Encoding UTF8) -replace '^SAFETY_LLM_API_KEY=.*','SAFETY_LLM_API_KEY=' | Set-Content (Join-Path $root '.env') -Encoding UTF8
& $py (Join-Path $PSScriptRoot 'ui_click_audit_r860_fix_temp.py')
Pop-Location

# 3) start temp server on 8123
$p = Start-Process -FilePath $py -ArgumentList 'src\main.py','serve','--port','8123' -WorkingDirectory $root -RedirectStandardOutput (Join-Path $tmp 'server.out.log') -RedirectStandardError (Join-Path $tmp 'server.err.log') -PassThru -WindowStyle Hidden
for ($i = 0; $i -lt 40; $i++) {
  try { $st = (Invoke-WebRequest 'http://127.0.0.1:8123/api/status' -UseBasicParsing -TimeoutSec 3).StatusCode; if ($st -eq 200) { break } } catch { Start-Sleep -Milliseconds 300 }
}
$e = (Invoke-WebRequest 'http://127.0.0.1:8123/api/events' -UseBasicParsing).Content | ConvertFrom-Json
$v = (Invoke-WebRequest 'http://127.0.0.1:8123/api/versions' -UseBasicParsing).Content | ConvertFrom-Json
$l = (Invoke-WebRequest 'http://127.0.0.1:8123/api/latest' -UseBasicParsing).Content | ConvertFrom-Json
$f = (Invoke-WebRequest 'http://127.0.0.1:8123/api/fusion_sources' -UseBasicParsing).Content | ConvertFrom-Json
Write-Output "temp ready: events=$($e.count)/queue=$($e.queue_count) versions=$($v.versions.Count)/current=$($v.current) fusion=$($f.sources.Count) latest=$($l.sample_id) input=$($l.input_path)"
(Get-NetTCPConnection -State Listen -LocalPort 8123).OwningProcess | Set-Content (Join-Path $tmp 'server.pid')

