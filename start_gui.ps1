<#
.SYNOPSIS
  启动 LabScope GUI：自动挑空闲端口 → 等 /api/status 就绪 → 打印醒目地址。

.DESCRIPTION
  流程：环境自检（scripts/check_env.py）→ 选端口（从 8000 起自动挑第一个空闲的；也可以 -Port 指定）
  → 后台启动 `src/main.py serve` → 轮询 http://127.0.0.1:<port>/api/status 直到返回 200
  → 打印「✔ 服务已就绪：http://127.0.0.1:<port>（Ctrl+C 停止）」，可选 -Open 自动开浏览器。
  之后再按 Ctrl+C 就停服务。
  默认把服务输出写进 reports/logs/gui_<yyyyMMdd>.log（加 -NoLog 改为直接打在控制台）。

.PARAMETER Port
  固定端口。不指定时从 8000 起自动挑空闲端口（最多试到 8049）；
  也可用环境变量 SAFETY_GUI_PORT 指定默认值。

.PARAMETER Open
  就绪后用默认浏览器打开页面。

.PARAMETER NoBrowser
  不自动开浏览器（默认就不开；和 -Open 同时给时以 -NoBrowser 为准）。

.PARAMETER CheckOnly
  只做环境检查 + 选端口 + 打印将使用的地址，不启动服务。退出码 0 表示可以起。

.PARAMETER WaitSeconds
  等待就绪的秒数，默认 60。

.PARAMETER NoLog
  不写日志：服务输出直接显示在控制台（默认是写日志到 reports/logs/gui_<yyyyMMdd>.log）。

.PARAMETER Log
  显式要求写日志（默认就写；这个开关留着是为了兼容/显式表达）。

.PARAMETER LogPath
  自定义日志路径（隐含 -Log）。

.EXAMPLE
  .\start_gui.ps1
  .\start_gui.ps1 -Open
  .\start_gui.ps1 -Port 8001
  .\start_gui.ps1 -CheckOnly
  .\start_gui.ps1 -NoLog

.NOTES
  执行策略拦 .ps1 时用：
    powershell -NoProfile -ExecutionPolicy Bypass -File .\start_gui.ps1 -Open
  环境体检：powershell -NoProfile -ExecutionPolicy Bypass -File .\start_gui.ps1 -CheckOnly
  详细说明：docs/OPS_r875.md
#>
[CmdletBinding()]
param(
    [ValidateRange(0, 65535)]
    [int]$Port = 0,

    # NOTE: $Host 是 PowerShell 只读自动变量，所以 -Host 用 [Alias] 映射到 $BindHost。
    [Alias('Host')]
    [string]$BindHost = '127.0.0.1',

    [switch]$Open,
    [switch]$NoBrowser,
    [switch]$CheckOnly,

    [ValidateRange(5, 600)]
    [int]$WaitSeconds = 60,

    [switch]$Log,
    [switch]$NoLog,
    [string]$LogPath = ''
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$ProjectRoot = $PSScriptRoot
$MainPy = Join-Path $ProjectRoot 'src\main.py'
$DefaultPort = 8000
$PortScanLimit = 50

function Write-Ok { param([string]$Message) Write-Host $Message -ForegroundColor Green }
function Write-Bad { param([string]$Message) Write-Host $Message -ForegroundColor Red }
function Write-Note { param([string]$Message) Write-Host $Message -ForegroundColor DarkGray }
function Write-Step { param([string]$Message) Write-Host $Message -ForegroundColor Gray }

function Test-PortListening {
    param([string]$TargetHost, [int]$TargetPort)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($TargetHost, $TargetPort, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(250)) { return $false }
        $client.EndConnect($async)
        return $client.Connected
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Test-PortBindable {
    param([string]$TargetHost, [int]$TargetPort)
    [System.Net.IPAddress]$address = $null
    if (-not [System.Net.IPAddress]::TryParse($TargetHost, [ref]$address)) {
        try {
            $address = [System.Net.Dns]::GetHostAddresses($TargetHost) |
                Where-Object { $_.AddressFamily -eq 'InterNetwork' } |
                Select-Object -First 1
        } catch {
            $address = $null
        }
    }
    if (-not $address) { return $true }  # 解析不了就别拦着，让 python 自己去报错
    $listener = $null
    try {
        $listener = New-Object System.Net.Sockets.TcpListener($address, $TargetPort)
        $listener.Start()
        return $true
    } catch {
        return $false
    } finally {
        if ($listener) { $listener.Stop() }
    }
}

function Test-PortFree {
    param([string]$TargetHost, [int]$TargetPort)
    if (Test-PortListening -TargetHost $TargetHost -TargetPort $TargetPort) { return $false }
    return (Test-PortBindable -TargetHost $TargetHost -TargetPort $TargetPort)
}

# 轻量 HTTP 就绪探测：raw TCP 取状态行，避免 Invoke-WebRequest 在 PS5 上的 IE 依赖与开销。
function Test-HttpReady {
    param([string]$Url, [int]$TimeoutMs = 1500)
    $uri = [System.Uri]$Url
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($uri.Host, $uri.Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne($TimeoutMs)) { return $false }
        $client.EndConnect($async)
        $stream = $client.GetStream()
        $stream.ReadTimeout = $TimeoutMs
        $stream.WriteTimeout = $TimeoutMs
        $request = "GET " + $uri.PathAndQuery + " HTTP/1.0`r`nHost: " + $uri.Host + "`r`nConnection: close`r`n`r`n"
        $bytes = [System.Text.Encoding]::ASCII.GetBytes($request)
        $stream.Write($bytes, 0, $bytes.Length)
        $buffer = New-Object byte[] 512
        $read = $stream.Read($buffer, 0, $buffer.Length)
        if ($read -le 0) { return $false }
        $head = [System.Text.Encoding]::ASCII.GetString($buffer, 0, $read)
        return ($head -match '^HTTP/1\.[01]\s+(200|401)')  # 401=账号门禁已启动，服务同样就绪
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

# ------------------------------------------------------------------ 1) 绑定地址与探测地址
$wildcard = ($BindHost -eq '0.0.0.0' -or $BindHost -eq '::' -or $BindHost -eq '[::]')
if ($wildcard) { $probeHost = '127.0.0.1' } else { $probeHost = $BindHost }
$displayHost = $probeHost

# ------------------------------------------------------------------ 2) 选端口
$portSource = ''
if ($PSBoundParameters.ContainsKey('Port') -and $Port -gt 0) {
    $portSource = '-Port'
} elseif ($env:SAFETY_GUI_PORT) {
    $envPort = 0
    if ([int]::TryParse([string]$env:SAFETY_GUI_PORT, [ref]$envPort) -and $envPort -ge 1 -and $envPort -le 65535) {
        $Port = $envPort
        $portSource = '环境变量 SAFETY_GUI_PORT'
    } else {
        Write-Bad "[WARN] SAFETY_GUI_PORT=$($env:SAFETY_GUI_PORT) 不是合法端口（1-65535），忽略，改为自动挑端口。"
    }
}

if ($Port -gt 0) {
    if (-not (Test-PortFree -TargetHost $probeHost -TargetPort $Port)) {
        Write-Bad "[ERROR] 端口 $Port 已被占用（来源：$portSource）。"
        Write-Note "  换端口：.\start_gui.ps1 -Port $($Port + 1)"
        Write-Note "  或者干脆省略 -Port，让脚本从 $DefaultPort 起自动挑空闲端口。"
        Write-Note "  想看看谁占着：netstat -ano | findstr :$Port"
        exit 1
    }
} else {
    $picked = 0
    for ($candidate = $DefaultPort; $candidate -lt ($DefaultPort + $PortScanLimit); $candidate++) {
        if (Test-PortFree -TargetHost $probeHost -TargetPort $candidate) {
            $picked = $candidate
            break
        }
    }
    if ($picked -eq 0) {
        Write-Bad "[ERROR] $DefaultPort-$($DefaultPort + $PortScanLimit - 1) 全被占用，没有可用端口。"
        Write-Note "  查占用：netstat -ano | findstr :$DefaultPort"
        Write-Note "  或指定：.\start_gui.ps1 -Port 9000"
        exit 1
    }
    $Port = $picked
    $portSource = '自动挑选'
}

$url = 'http://' + $displayHost + ':' + $Port
$statusUrl = $url + '/api/status'

# ------------------------------------------------------------------ 3) 找 Python 解释器
$python = $null
$pythonLabel = ''
$venvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
    $python = $venvPython
    $pythonLabel = '.venv\Scripts\python.exe'
} elseif ($env:SAFETY_GUI_PYTHON -and (Test-Path -LiteralPath $env:SAFETY_GUI_PYTHON -PathType Leaf)) {
    $python = $env:SAFETY_GUI_PYTHON
    $pythonLabel = $env:SAFETY_GUI_PYTHON
} else {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        $python = $pythonCmd.Source
        $pythonLabel = $pythonCmd.Source
    }
}
if (-not $python) {
    Write-Bad '[ERROR] 找不到 Python 解释器。'
    Write-Note '  没有 .venv\Scripts\python.exe，PATH 里也没有 python。'
    Write-Note '  先装 Python 3.9+，然后在项目根目录跑：python scripts/bootstrap.py'
    exit 1
}
if (-not (Test-Path -LiteralPath $MainPy -PathType Leaf)) {
    Write-Bad "[ERROR] 找不到 $MainPy，仓库不完整。"
    Write-Note '  git status / git lfs pull 检查一下是不是没拉全。'
    exit 1
}

# ------------------------------------------------------------------ 4) 环境自检
Write-Step '[1/2] 环境自检：scripts\check_env.py'
& $python (Join-Path $ProjectRoot 'scripts\check_env.py')
if ($LASTEXITCODE -ne 0) {
    Write-Bad "[WARN] 环境自检返回 $LASTEXITCODE（check_env.py 只报信息，不拦启动）。"
}

if ($CheckOnly) {
    Write-Host ''
    Write-Ok '[自检完成] 没有启动服务。'
    Write-Host "   解释器：$pythonLabel"
    Write-Host "   端口：$Port（来源：$portSource）"
    Write-Host "   将使用地址：$url"
    Write-Host "   就绪探测：$statusUrl"
    Write-Host ''
    Write-Note '   去掉 -CheckOnly 就会启动；加 -Open 启动后自动开浏览器；-Log 把输出写进报告目录。'
    exit 0
}

# ------------------------------------------------------------------ 5) 日志与启动
# 默认写日志：失败时能把后端的真实报错贴出来（Start-Process 默认可控性差，日志是最稳的证据）。
$useLog = -not $NoLog
if ($LogPath -or $Log) { $useLog = $true }
if ($useLog -and -not $LogPath) {
    $logDir = Join-Path $ProjectRoot 'reports\logs'
    if (-not (Test-Path -LiteralPath $logDir -PathType Container)) {
        New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    }
    $LogPath = Join-Path $logDir ('gui_{0}.log' -f (Get-Date -Format 'yyyyMMdd'))
}

Write-Host ''
Write-Step '[2/2] 启动 GUI：'
Write-Host "      地址：$url"
Write-Note "      端口来源：$portSource；解释器：$pythonLabel"
if ($useLog) { Write-Note "      日志：$LogPath（-NoLog 可改为直接显示在控制台）" } else { Write-Note '      日志：未开启（-NoLog），输出直接显示在控制台' }
Write-Note "      等待就绪（最多 $WaitSeconds 秒）…"

$arguments = @('"' + $MainPy + '"', 'serve', '--host', $BindHost, '--port', [string]$Port)
$proc = $null
try {
    if ($useLog) {
        $errPath = $LogPath + '.err'
        $proc = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $ProjectRoot `
            -NoNewWindow -PassThru -RedirectStandardOutput $LogPath -RedirectStandardError $errPath
    } else {
        $proc = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $ProjectRoot `
            -NoNewWindow -PassThru
    }
} catch {
    Write-Bad "[ERROR] 启动进程失败：$($_.Exception.Message)"
    Write-Note '  跑 .\start_gui.ps1 -CheckOnly 看看环境，或 python scripts\doctor.py 体检。'
    exit 1
}

# ------------------------------------------------------------------ 6) 轮询就绪
$deadline = (Get-Date).AddSeconds($WaitSeconds)
$ready = $false
$polls = 0
while ((Get-Date) -lt $deadline) {
    if ($proc.HasExited) { break }
    if (Test-HttpReady -Url $statusUrl) {
        $ready = $true
        break
    }
    Start-Sleep -Milliseconds 400
    $polls++
    if (($polls % 5) -eq 0) { Write-Host '.' -NoNewline -ForegroundColor DarkGray }
}
if ($polls -ge 5) { Write-Host '' }

# ------------------------------------------------------------------ 7) 结果播报
if ($ready) {
    Write-Host ''
    Write-Ok "✔ 服务已就绪：$url （Ctrl+C 停止）"
    Write-Host "   Ready: $statusUrl  (HTTP 200/401，服务已响应)"
    if ($useLog) { Write-Host "   日志：$LogPath" }
    if ($Open -and -not $NoBrowser) {
        try {
            Start-Process $url | Out-Null
            Write-Host "   已用默认浏览器打开 $url"
        } catch {
            Write-Note "   自动开浏览器失败（$($_.Exception.Message)），手动复制地址打开即可。"
        }
    } elseif ($Open -and $NoBrowser) {
        Write-Note '   -Open 被 -NoBrowser 覆盖，没有自动开浏览器。'
    }
    Write-Host ''
} elseif ($proc.HasExited) {
    # PS 5.1 的 Start-Process -PassThru 拿不到 ExitCode（已知限制，返回空），
    # 所以这里不依赖退出码：只要「没就绪就退出」就是失败，一律 exit 1。
    $code = ''
    try { $code = [string]$proc.ExitCode } catch { $code = '' }
    Write-Host ''
    if ($code) {
        Write-Bad "[ERROR] 服务启动失败（进程退出码 $code），没能就绪。"
    } else {
        Write-Bad '[ERROR] 服务启动失败：进程在就绪前就退出了。'
    }
    Write-Note '  常见原因：'
    Write-Note '    · 依赖没装全：python scripts\doctor.py 看「关键依赖」'
    Write-Note '    · 端口被别的程序抢了：换端口 .\start_gui.ps1 -Port 8001'
    Write-Note '    · 权重/配置缺失：python scripts\doctor.py 看「模型权重」「配置目录」'
    if ($useLog) {
        Write-Host ''
        Write-Note "  日志尾部（$LogPath）："
        if (Test-Path -LiteralPath $LogPath) {
            Get-Content -LiteralPath $LogPath -Tail 15 | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
        }
        $errPath = $LogPath + '.err'
        if (Test-Path -LiteralPath $errPath) {
            Get-Content -LiteralPath $errPath -Tail 15 | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
        }
        Write-Note "  完整日志：$LogPath（错误输出在 $errPath）"
    } else {
        Write-Note '  后端的报错应该已经在上面（-NoLog 时直接打在控制台）。'
        Write-Note '  想留证据就重跑一次、去掉 -NoLog，日志会写到 reports\logs\。'
    }
    exit 1
} else {
    Write-Host ''
    Write-Bad "[WARN] $WaitSeconds 秒内没等到 $statusUrl 返回 200，但进程还在跑（PID $($proc.Id)）。"
    Write-Note '  可能只是启动慢（首次加载模型）：等一会儿或加大 -WaitSeconds。'
    Write-Note "  也可以直接浏览器打开 $url 看有没有响应。"
    Write-Note '  要停就 Ctrl+C。'
}

# ------------------------------------------------------------------ 8) 保持前台，Ctrl+C 停止
if (-not $proc.HasExited) {
    try {
        Wait-Process -Id $proc.Id -ErrorAction Stop
    } catch {
        # Ctrl+C / 进程先一步退出都走这里，不算错误
    }
}
$finalCode = ''
if ($proc.HasExited) {
    try { $finalCode = [string]$proc.ExitCode } catch { $finalCode = '' }
}
if ($finalCode -and $finalCode -ne '0') {
    Write-Bad "[INFO] 服务已退出，退出码 $finalCode。"
    exit 1
}
if ($useLog) { Write-Note "日志：$LogPath" }
Write-Note '服务已退出。'
exit 0
