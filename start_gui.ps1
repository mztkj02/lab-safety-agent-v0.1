<#
.SYNOPSIS
  Start the lab-safety-agent GUI (PowerShell equivalent of start_gui.bat).

.DESCRIPTION
  Runs scripts/check_env.py first, then starts `src/main.py serve`.
  Defaults to http://127.0.0.1:8000; press Ctrl+C to stop the server.
  -Port overrides the port; when -Port is not given, the SAFETY_GUI_PORT
  environment variable is honoured (otherwise 8000).
  -Host changes the bind address (default 127.0.0.1).

.EXAMPLE
  .\start_gui.ps1
  .\start_gui.ps1 -Port 8001
  .\start_gui.ps1 -Port 8001 -Host 0.0.0.0

.NOTES
  If running .ps1 is blocked by execution policy, use:
    powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001
#>
[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,

    # NOTE: $Host is a read-only PowerShell automatic variable, so the -Host
    # parameter is exposed as an alias for $BindHost.
    [Alias('Host')]
    [string]$BindHost = '127.0.0.1'
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

# -Port not passed explicitly -> allow SAFETY_GUI_PORT to override the default.
if (-not $PSBoundParameters.ContainsKey('Port') -and $env:SAFETY_GUI_PORT) {
    $envPort = 0
    if ([int]::TryParse([string]$env:SAFETY_GUI_PORT, [ref]$envPort) -and $envPort -ge 1 -and $envPort -le 65535) {
        $Port = $envPort
    } else {
        Write-Warning "SAFETY_GUI_PORT is not a valid port (1-65535); using 8000 instead."
    }
}

function Test-PortListening {
    param([string]$TargetHost, [int]$TargetPort)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($TargetHost, $TargetPort, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(300)) { return $false }
        $client.EndConnect($async)
        return $client.Connected
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

# Fail early with an actionable message instead of a raw Flask/OSError.
$probeHost = $BindHost
if ($BindHost -eq '0.0.0.0' -or $BindHost -eq '::' -or $BindHost -eq '[::]') { $probeHost = '127.0.0.1' }
if (Test-PortListening -TargetHost $probeHost -TargetPort $Port) {
    Write-Host "[WARN] 端口 $Port 已被占用（$BindHost）。请换一个端口重试：.\start_gui.ps1 -Port $($Port + 1)，或先停止占用该端口的进程。" -ForegroundColor Yellow
    exit 1
}

$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
    $python = $venvPython
} else {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        Write-Host '[ERROR] 未找到 .venv\Scripts\python.exe，也没有可用的 python 命令。请先运行 python scripts/bootstrap.py 或安装 Python。' -ForegroundColor Red
        exit 1
    }
    $python = $pythonCmd.Source
}

Write-Host '[1/2] 环境自检：scripts\check_env.py'
& $python (Join-Path $PSScriptRoot 'scripts\check_env.py')
if ($LASTEXITCODE -ne 0) {
    Write-Warning "环境自检返回 $LASTEXITCODE；check_env.py 是信息性自检，继续启动。"
}

$displayHost = if ($BindHost -eq '0.0.0.0' -or $BindHost -eq '::' -or $BindHost -eq '[::]') { '127.0.0.1' } else { $BindHost }
Write-Host ''
Write-Host '[2/2] 启动 GUI：'
Write-Host "      URL:   http://${displayHost}:$Port"
Write-Host '      按 Ctrl+C 停止服务。'
Write-Host ''

& $python (Join-Path $PSScriptRoot 'src\main.py') serve --host $BindHost --port $Port
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    Write-Host "[ERROR] 服务退出（exit $exitCode）。若为端口占用，可换端口：.\start_gui.ps1 -Port $($Port + 1)（或设置 SAFETY_GUI_PORT）。" -ForegroundColor Red
    exit $exitCode
}
