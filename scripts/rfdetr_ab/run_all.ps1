<#
Reproduce the whole RF-DETR vs YOLO strict_v2 A/B.

  pwsh -File scripts\rfdetr_ab\run_all.ps1                 # full pipeline
  pwsh -File scripts\rfdetr_ab\run_all.ps1 -SkipConvert -SkipZeroshot
  pwsh -File scripts\rfdetr_ab\run_all.ps1 -Epochs 4 -Resolution 512 -Tag rfdetr_nano_512_e4

Everything is val-only. The COCO export never contains the test split.
#>
param(
  [string]$Python  = 'D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe',
  [string]$Src     = 'D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2',
  [string]$Coco    = 'D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco',
  [string]$Reports = 'D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\rfdetr_ab',
  [string]$Runs    = 'D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab',
  [int]$Resolution = 640,
  [int]$Epochs     = 10,
  [string]$Model   = 'nano',
  [string]$Tag     = 'rfdetr_nano_640_e10',
  [switch]$SkipConvert,
  [switch]$SkipZeroshot,
  [switch]$SkipTrain
)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
# keep the pretrained checkpoints on D: instead of ~/.cache/roboflow
$env:RF_HOME = 'D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\weights'
New-Item -ItemType Directory -Force -Path $Reports, $Runs, $env:RF_HOME | Out-Null

if (-not $SkipConvert) {
  Write-Host '=== 1/5 strict_v2 -> COCO (train/valid only, no test) ==='
  & $Python "$here\convert_strict_v2_to_coco.py" --src $Src --out $Coco --report "$Reports\dataset_conversion.json"
}

if (-not $SkipZeroshot) {
  Write-Host '=== 2/5 zero-shot COCO-pretrained probe on val ==='
  & $Python "$here\zeroshot_val.py" --coco $Coco --model $Model --out-dir $Reports --batch 8
}

if (-not $SkipTrain) {
  Write-Host "=== 3/5 fine-tune $Model @${Resolution} for $Epochs epochs (bs1, workers0) ==="
  & $Python "$here\train_rfdetr_ab.py" --coco $Coco --model $Model --resolution $Resolution `
      --epochs $Epochs --batch 1 --workers 0 --out $Runs --tag $Tag
}

Write-Host '=== 4/5 score the fine-tuned checkpoint on val (pycocotools) ==='
$ckpt = Join-Path $Runs "$Tag\checkpoint_best_regular.pth"
if (Test-Path $ckpt) {
  & $Python "$here\eval_rfdetr_val.py" --weights $ckpt --model $Model --resolution $Resolution `
      --coco $Coco --out-dir $Reports --tag $Tag
} else {
  Write-Warning "checkpoint not found: $ckpt (train step skipped or failed)"
}

Write-Host '=== 5/5 score the YOLO baseline with the same protocol ==='
& $Python "$here\eval_yolo_baseline_val.py" --coco $Coco --out-dir $Reports --imgsz 640

Write-Host '=== 6/6 assemble the markdown report ==='
& $Python "$here\make_report.py" --reports $Reports
Write-Host 'done.'
