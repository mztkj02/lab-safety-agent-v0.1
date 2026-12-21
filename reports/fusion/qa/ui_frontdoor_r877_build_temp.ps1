# r877 frontdoor walkthrough: build an isolated copy (never touches real reports/configs/memory).
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File reports\fusion\qa\ui_frontdoor_r877_build_temp.ps1
$ErrorActionPreference = 'Stop'
$proj = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$tmp = 'D:\XHHinfo\tmp\r877_frontdoor'
$root = Join-Path $tmp 'root'
$port = 8139

$conns = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if ($conns) { $conns | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }
Start-Sleep -Milliseconds 600

if (Test-Path $root) { cmd /c rmdir /s /q "$root" }
New-Item -ItemType Directory -Path $root -Force | Out-Null
Push-Location $proj
foreach ($d in 'ui','src','app','configs','config','knowledge','rules','versions','memory','plugins') {
  if (Test-Path $d) {
    robocopy $d (Join-Path $root $d) /E /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy $d failed: $LASTEXITCODE" }
  }
}
New-Item -ItemType Directory -Path (Join-Path $root 'reports\sessions') -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $root 'reports\uploads') -Force | Out-Null
# .env must exist, but keys are blanked so the app takes the "no API key -> mock" branch.
$lines = @(
  'SAFETY_LLM_API_KEY=',
  'SAFETY_LLM_BASE_URL=',
  'SAFETY_LLM_MODEL=',
  'SAFETY_LLM_PROVIDER=openai'
)
Set-Content (Join-Path $root '.env') $lines -Encoding UTF8
# Do not carry the real llm_config into the copy (it may hold a real key).
$llmCfg = Join-Path $root 'configs\llm_config.json'
if (Test-Path $llmCfg) { Remove-Item $llmCfg -Force }
Pop-Location
Write-Output "temp root built: $root (port $port)"
