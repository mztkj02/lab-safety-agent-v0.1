# 下载 YOLOv8n ONNX 模型（12.8 MB）
# 优先用 HuggingFace 镜像（国内直连可用），失败再试官方源

$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot 'models'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$dst = Join-Path $dir 'yolov8n.onnx'

if (Test-Path $dst) {
    $size = (Get-Item $dst).Length
    if ($size -gt 10MB) {
        Write-Host "已存在: $dst ($([math]::Round($size/1MB,1)) MB)"
        exit 0
    }
    Remove-Item $dst -Force
}

$sources = @(
    'https://hf-mirror.com/kshitijjjjjjjjjjjjjjjj/yolov8n-coco-onnx/resolve/main/yolov8n.onnx',
    'https://huggingface.co/kshitijjjjjjjjjjjjjjjj/yolov8n-coco-onnx/resolve/main/yolov8n.onnx'
)

foreach ($url in $sources) {
    Write-Host "尝试: $url"
    try {
        curl.exe -s -L --max-time 180 -o $dst $url
        if ((Test-Path $dst) -and (Get-Item $dst).Length -gt 10MB) {
            Write-Host "成功: $dst ($([math]::Round((Get-Item $dst).Length/1MB,1)) MB)"
            exit 0
        }
    } catch {
        Write-Host "失败: $_"
    }
}

Write-Host "全部源都失败。请手动下载 yolov8n.onnx 放到 $dir"
exit 1
