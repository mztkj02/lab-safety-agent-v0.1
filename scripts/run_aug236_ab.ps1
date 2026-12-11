$ErrorActionPreference = "Stop"

$Py = "D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe"
$Train = "D:\XHHinfo\datasets\lab-yolo\scripts\train_lab_yolo.py"
$Weights = "D:\XHHinfo\relate-sandbox\weights\yolo26m.pt"
$Data = "D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_aug236\data.yaml"
$Name = "lab_yolo26m_v4_strict_v2_aug236"

if (-not (Test-Path -LiteralPath $Py)) { throw "Python not found: $Py" }
if (-not (Test-Path -LiteralPath $Data)) { throw "Augmented data not found: $Data" }
if (Test-Path -LiteralPath "D:\XHHinfo\datasets\lab-yolo\runs\$Name\weights\best.pt") {
    throw "Run already exists: $Name. Use a new name or archive the old run first."
}

& $Py $Train `
  --data $Data `
  --weights $Weights `
  --epochs 60 `
  --batch 8 `
  --imgsz 640 `
  --device 0 `
  --workers 2 `
  --name $Name `
  --skip-test `
  --no-export

if ($LASTEXITCODE -ne 0) { throw "Training failed with exit code $LASTEXITCODE" }
Write-Host "Training complete. Test was not run and project model was not overwritten."
