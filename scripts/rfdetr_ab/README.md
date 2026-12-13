# RF-DETR vs YOLO26m — strict_v2 A/B harness

Scope: answer one question — can RF-DETR (Nano/Small, COCO-pretrained) beat the current strict
YOLO baseline `runs/lab_yolo26m_v4_strict_v2/weights/best.pt` on `unified_v4_clean_strict_v2`?

Hard rules this harness enforces:

- **val only.** The COCO export contains `train/` and `valid/` and nothing else. There is no
  `test/` directory, so no script here can evaluate on test even by accident; `run_test` is
  forced `False` in the training config as a second guard.
- **one evaluator for both models.** `coco_metrics.py` runs pycocotools `COCOeval` on the same
  GT json for YOLO and RF-DETR. Ultralytics' own val numbers are *not* comparable (different PR
  integration): the same YOLO checkpoint reads mAP50 0.5916 in ultralytics and 0.5394 in COCO.
- no core code is touched; everything lives in `scripts/rfdetr_ab/` + `reports/rfdetr_ab/`.

## Files

| file | role |
| --- | --- |
| `convert_strict_v2_to_coco.py` | strict_v2 YOLO txt → RF-DETR/Roboflow COCO layout (`train/`, `valid/` only). Hardlinks images. |
| `coco_metrics.py` | shared pycocotools evaluation, per-class AP, size buckets, P/R/F1 at a confidence. |
| `zeroshot_val.py` | COCO-pretrained RF-DETR on val: class-agnostic localisation probe + what COCO classes it predicts. |
| `train_rfdetr_ab.py` | short-horizon fine-tune wrapper (≤10 epochs, bs1, workers0, res ≤704). |
| `eval_rfdetr_val.py` | score a fine-tuned checkpoint on val (same protocol) + latency + VRAM. |
| `eval_yolo_baseline_val.py` | re-score the YOLO baseline with the same protocol (the apples-to-apples number). |
| `make_report.py` | assemble `reports/rfdetr_ab/REPORT.md` from the result JSONs (tolerates missing stages). |
| `run_all.ps1` | end-to-end runner. |

## Run

```powershell
$py = 'D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe'
$env:RF_HOME = 'D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\weights'   # keep checkpoints off C:

# 1) data
& $py scripts\rfdetr_ab\convert_strict_v2_to_coco.py --report reports\rfdetr_ab\dataset_conversion.json
# 2) zero-shot
& $py scripts\rfdetr_ab\zeroshot_val.py --batch 8
# 3) fine-tune (nano, 640, 10 epochs, bs1, workers0)
& $py scripts\rfdetr_ab\train_rfdetr_ab.py --resolution 640 --epochs 10 --tag rfdetr_nano_640_e10
# 4) score it
& $py scripts\rfdetr_ab\eval_rfdetr_val.py --weights <run>\checkpoint_best_regular.pth `
      --resolution 640 --tag rfdetr_nano_640_e10
# 5) score the baseline the same way
& $py scripts\rfdetr_ab\eval_yolo_baseline_val.py
# 6) report
& $py scripts\rfdetr_ab\make_report.py
```

or `pwsh -File scripts\rfdetr_ab\run_all.ps1`.

## Environment (as installed for this A/B)

- interpreter: `D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe` (py3.12, `--system-site-packages`
  from `D:\ComfyUI\.venv`, so torch is shared)
- `rfdetr==1.13.2`, `faster-coco-eval==1.8.1`, `pycocotools==2.0.11`,
  `pytorch-lightning==2.6.6`, `torchmetrics==1.9.0`, `supervision==0.33.3`, `defusedxml`, `pyDeprecate`
- torch 2.11.0+cu128, torchvision 0.26.0+cu128, RTX 5070 Laptop (8 GB)
- pretrained weights: `https://repo.roboflow.com/rfdetr/nano_coco/checkpoint_best_regular.pth`
  (349 MB, reachable directly, no proxy needed) → cached under `$env:RF_HOME`
- `eval_backend="faster_coco_eval"`: rfdetr 1.13 defaults to `vernier`, which is not installed

## Notes / gotchas found while building this

- `model.model` on rfdetr ≥1.12 is a `ModelContext`; the `nn.Module` is `model.model.model`.
- `RFDETR.predict()` returns **one `Detections` per input image** (a list when given a list).
- Non-native resolutions work: DINOv2 positional embeddings are bicubic-interpolated when
  `resolution != variant default` (nano 384 / small 512), so 640 is a supported fine-tune size.
- `num_workers=0` is the stability requirement on this Windows box, but it makes the dataloader
  the bottleneck (GPU sits at 23–40 % utilisation) — see the throughput note in the report.
- A single batched `YOLO.predict(list_of_2161_paths)` OOMs on this 8 GB card; the baseline scorer
  loops one image at a time instead.
