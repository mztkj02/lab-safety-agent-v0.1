<#
.SYNOPSIS
  创建 / 删除 LabScope 桌面快捷方式（r885）。

.DESCRIPTION
  默认在当前用户桌面创建 LabScope.lnk：
    - 目标：项目根目录的 LabScope.bat（默认），或 LabScope.exe（-UseExe，需已构建）
    - 起始位置：项目根目录
    - 图标：ui\labscope_r885.ico（没有则退回 PowerShell 系统图标）
  可选：-Port 8001 固定端口；-NoBrowser 不自动开浏览器。
  -Destination 可改成别的目录或 .lnk 完整路径（测试时不污染真实桌面）。
  -Remove 删除快捷方式；-WhatIf 只显示将做什么，不写/不删任何文件。

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -WhatIf
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -Destination "$env:TEMP\labscope_lnk_test"
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -Remove
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\make_shortcut_r885.ps1 -UseExe
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Destination = '',
    [string]$Name = 'LabScope.lnk',
    [switch]$Remove,
    [switch]$UseExe,
    [ValidateRange(1, 65535)]
    [int]$Port = 0,
    [switch]$NoBrowser,
    [string]$IconPath = ''
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Name.EndsWith('.lnk', [System.StringComparison]::OrdinalIgnoreCase)) { $Name = $Name + '.lnk' }

function Resolve-LinkPath {
    param([string]$Dest, [string]$FileName)
    if ([string]::IsNullOrWhiteSpace($Dest)) {
        $desktop = [Environment]::GetFolderPath('Desktop')
        if ([string]::IsNullOrWhiteSpace($desktop)) { throw 'Cannot resolve the current user Desktop folder.' }
        return (Join-Path $desktop $FileName)
    }
    $full = [System.IO.Path]::GetFullPath($Dest)
    if ($full.EndsWith('.lnk', [System.StringComparison]::OrdinalIgnoreCase)) { return $full }
    return (Join-Path $full $FileName)
}

$LinkPath = Resolve-LinkPath -Dest $Destination -FileName $Name

# ------------------------------------------------------------------ -Remove
if ($Remove) {
    if (-not (Test-Path -LiteralPath $LinkPath -PathType Leaf)) {
        Write-Host "[LabScope] Shortcut not found (nothing to remove): $LinkPath"
        return
    }
    if ($PSCmdlet.ShouldProcess($LinkPath, 'Remove LabScope shortcut')) {
        Remove-Item -LiteralPath $LinkPath -Force
        if (Test-Path -LiteralPath $LinkPath) { throw "Failed to remove shortcut: $LinkPath" }
        Write-Host "[LabScope] Removed: $LinkPath"
    }
    return
}

# ------------------------------------------------------------------ target
$target = ''
if ($UseExe) {
    $exeCandidates = @(
        (Join-Path $ProjectRoot 'LabScope.exe'),
        (Join-Path $ProjectRoot 'dist\LabScope.exe')
    )
    $target = $exeCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $target) {
        throw "LabScope.exe not found in '$ProjectRoot' or '$ProjectRoot\dist'. Build it first, or drop -UseExe to use LabScope.bat."
    }
} else {
    $target = Join-Path $ProjectRoot 'LabScope.bat'
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        throw "Launcher not found: $target (run this script from the project's scripts\ folder)."
    }
}

$argParts = @()
if ($Port -gt 0) { $argParts += [string]$Port }
if ($NoBrowser) { $argParts += '-NoBrowser' }
$targetArgs = ($argParts -join ' ')

# ------------------------------------------------------------------ icon
if (-not [string]::IsNullOrWhiteSpace($IconPath)) {
    if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) { throw "Icon not found: $IconPath" }
    $iconLocation = (Resolve-Path -LiteralPath $IconPath).Path + ',0'
} elseif (Test-Path -LiteralPath (Join-Path $ProjectRoot 'ui\labscope_r885.ico') -PathType Leaf) {
    $iconLocation = (Join-Path $ProjectRoot 'ui\labscope_r885.ico') + ',0'
} else {
    $psExe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $iconLocation = $psExe + ',0'
}

$desc = 'LabScope - 实验室安全智能复核（本地）'

# ------------------------------------------------------------------ show plan
Write-Host "[LabScope] Shortcut path     : $LinkPath"
Write-Host "[LabScope] Target            : $target"
Write-Host "[LabScope] Arguments         : $targetArgs"
Write-Host "[LabScope] WorkingDirectory  : $ProjectRoot"
Write-Host "[LabScope] IconLocation      : $iconLocation"

$parent = Split-Path -Parent $LinkPath
if (-not [string]::IsNullOrWhiteSpace($parent) -and -not (Test-Path -LiteralPath $parent -PathType Container)) {
    if ($PSCmdlet.ShouldProcess($parent, 'Create shortcut folder')) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
}

if ($PSCmdlet.ShouldProcess($LinkPath, "Create LabScope shortcut -> $target $targetArgs")) {
    $wsh = New-Object -ComObject WScript.Shell
    $sc = $wsh.CreateShortcut($LinkPath)
    $sc.TargetPath = $target
    $sc.Arguments = $targetArgs
    $sc.WorkingDirectory = $ProjectRoot
    $sc.IconLocation = $iconLocation
    $sc.Description = $desc
    $sc.WindowStyle = 1
    $sc.Save()

    if (-not (Test-Path -LiteralPath $LinkPath -PathType Leaf)) { throw "Shortcut was not created: $LinkPath" }
    $back = $wsh.CreateShortcut($LinkPath)
    Write-Host ''
    Write-Host "[LabScope] Shortcut created: $LinkPath"
    Write-Host "  TargetPath      : $($back.TargetPath)"
    Write-Host "  Arguments       : $($back.Arguments)"
    Write-Host "  WorkingDirectory: $($back.WorkingDirectory)"
    Write-Host "  IconLocation    : $($back.IconLocation)"
    Write-Host "  Description     : $($back.Description)"
    Write-Host ''
    if ([string]::IsNullOrWhiteSpace($Destination)) {
        Write-Host "[LabScope] Remove it with: powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Remove"
    } else {
        Write-Host "[LabScope] Remove it with: powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Remove -Destination `"$LinkPath`""
    }
}
