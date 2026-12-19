#!/usr/bin/env python
"""r747 heat-specialist pilot2 (task-101): single-process yolo11n retry on config A.

Why this file exists
--------------------
r744's parallel pilot was interrupted by a DSH crash and its 1-epoch bench with
``optimizer=auto`` was degenerate.  Ultralytics' ``auto`` ignores ``lr0`` and
picks MuSGD/AdamW + its own lr, so this run passes an EXPLICIT optimizer:

    config A (A_heat_core: 540 train / 150 val), init models/yolo11n.pt
    optimizer=AdamW, lr0=0.001, lrf=0.01, epochs=6 (max 8), imgsz=640, batch=8,
    device=cpu, torch threads=8, workers=2, seed=0, deterministic=True, amp=False

Single training process only (never launch two).  Stages are independent:

    --stage train    fine-tune on prepared config A; best.pt/last.pt saved each
                     epoch by the stock trainer; on_fit_epoch_end callback logs
                     the internal-val curve to tmp\\...\\r747\\train_progress.jsonl
                     and early-stops if epoch-1 mAP50 < 0.05 (degenerate) or if
                     the max training wall budget is reached.
    --stage eval     predict the 43 A3 numeric heat images once at conf=0.01,
                     sweep {0.10..0.50} for count metrics (TP=sum min(gt,pred),
                     FP, FN, P/R/F1, anyhit/8, zero-heat FP images/boxes) and
                     run the Kimi AI-weak-bbox IoU>=0.5 object diagnostic.
    --stage report   write reports/fusion/heat_specialist_pilot2_r747.{json,md}
    --stage all      train -> eval -> report sequentially in one process.

Writes only:
  - scripts/heat_specialist_pilot2_r747.py (this file)
  - reports/fusion/heat_specialist_pilot2_r747.json / .md (stage=report)
  - D:\\XHHinfo\\tmp\\heat_specialist_r744\\r747\\** (runs, weights, logs, summaries)

No default/blind/CSV mutation; A3 images are NEVER added to training; no git
commit/push.  Kimi bboxes are AI-estimated weak labels, not human GT.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
R744_SCRIPT = ROOT / "scripts" / "heat_specialist_pilot_r744.py"


def _load_r744() -> Any:
    spec = importlib.util.spec_from_file_location("heat_specialist_pilot_r744", R744_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {R744_SCRIPT}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R744 = _load_r744()

TMP_ROOT = Path(r"D:\XHHinfo\tmp\heat_specialist_r744")
SUB = TMP_ROOT / "r747"
RUNS = SUB / "runs"
WEIGHTS = SUB / "weights"
PROGRESS = SUB / "train_progress.jsonl"
TRAIN_JSON = SUB / "train_A.json"
EVAL_JSON = SUB / "eval_A.json"
EVAL_RAW = SUB / "eval_A_raw_predictions.json"
KIMI_JSON = SUB / "kimi_weak_bbox_diag.json"
REPORT_JSON = ROOT / "reports" / "fusion" / "heat_specialist_pilot2_r747.json"
REPORT_MD = ROOT / "reports" / "fusion" / "heat_specialist_pilot2_r747.md"
KIMI_WEAK = ROOT / "reports" / "fusion" / "kimi_heat_bboxes_r746.json"

CONFIG = "A"
DATA_YAML = R744.DS_ROOT / R744.CONFIGS[CONFIG]["key"] / "data.yaml"
INIT_WEIGHTS = ROOT / "models" / "yolo11n.pt"
KNOWN_DATASET_COUNTS = {
    "train": {"images": 540, "positive_images": 140, "negative_images": 400, "boxes": 191},
    "val": {"images": 150, "positive_images": 30, "negative_images": 120, "boxes": 38},
}
CONFS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]  # same as r744.CONFS
PRED_CONF = 0.01  # one low-conf predict pass, then threshold the raw boxes
TARGET_TP = 5
TARGET_ZERO_FP_IMAGES = 1
EARLY_STOP_MAP50 = 0.05  # epoch-1 internal val below this -> degenerate -> stop
LEARNING_MAP50 = 0.10  # "learning" bar used for the verdict
KIMI_IOU_THR = 0.5
DEFAULT_RUN_NAME = "r747_A_yolo11n_adamw_lr0.001_e6"
DEFAULT_MAX_TRAIN_SECONDS = 660.0


def now_iso() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).isoformat(timespec="seconds")


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def sha256_file(path: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def dataset_counts() -> dict[str, Any]:
    """Light independent recount of the prepared config-A labels (no A3)."""
    out: dict[str, Any] = {}
    for split in ("train", "val"):
        imgs = sorted(p for p in (DATA_YAML.parent / "images" / split).iterdir() if p.is_file())
        pos = neg = boxes = 0
        for img in imgs:
            lf = DATA_YAML.parent / "labels" / split / (img.stem + ".txt")
            n = 0
            if lf.is_file():
                for line in lf.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if len(line.split()) >= 5:
                        n += 1
            boxes += n
            pos += int(n > 0)
            neg += int(n == 0)
        out[split] = {"images": len(imgs), "positive_images": pos, "negative_images": neg, "boxes": boxes}
    out["matches_expected_r744_prepare"] = out.get("train") == KNOWN_DATASET_COUNTS["train"] and out.get("val") == KNOWN_DATASET_COUNTS["val"]
    return out


def _set_cpu_threads(threads: int) -> None:
    if not (1 <= threads <= 8):
        raise ValueError(f"threads must be 1..8 for this single-process retry run (got {threads})")
    os.environ["OMP_NUM_THREADS"] = str(threads)
    os.environ["MKL_NUM_THREADS"] = str(threads)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")


# ---------------------------------------------------------------------------
# stage: train
# ---------------------------------------------------------------------------
def train_stage(args: argparse.Namespace) -> dict[str, Any]:
    if str(args.config).upper() != "A":
        raise ValueError("r747 is a single config-A retry; only --config A is allowed")
    if not DATA_YAML.is_file():
        raise FileNotFoundError(f"{DATA_YAML} missing (prepared r744 dataset expected)")
    if not INIT_WEIGHTS.is_file():
        raise FileNotFoundError(INIT_WEIGHTS)
    if args.optimizer.lower() != "adamw":
        raise ValueError("explicit optimizer=AdamW is required for this retry (auto ignores lr0)")
    if abs(args.lr0 - 0.001) > 1e-12:
        log(f"WARNING: lr0={args.lr0} differs from the planned 0.001")

    _set_cpu_threads(args.threads)
    import torch

    torch.set_num_threads(args.threads)
    try:
        torch.set_num_interop_threads(1)
    except Exception:
        pass
    from ultralytics import YOLO

    RUNS.mkdir(parents=True, exist_ok=True)
    WEIGHTS.mkdir(parents=True, exist_ok=True)
    run_name = args.run_name or DEFAULT_RUN_NAME
    save_dir = (RUNS / run_name).resolve()
    if save_dir.exists():
        raise FileExistsError(f"{save_dir} exists; pick another --run-name (never overwrite a prior run)")
    log(
        f"r747 train start {now_iso()} cfg=A init={INIT_WEIGHTS} data={DATA_YAML} "
        f"epochs={args.epochs} imgsz={args.imgsz} batch={args.batch} device=cpu seed=0 "
        f"threads={args.threads} workers={args.workers} optimizer={args.optimizer} lr0={args.lr0} "
        f"lrf={args.lrf} warmup_epochs={args.warmup_epochs} close_mosaic={args.close_mosaic} "
        f"max_train_seconds={args.max_train_seconds}"
    )

    events: list[dict[str, Any]] = []
    state: dict[str, Any] = {"events": events, "stop_reason": None, "best_map50": 0.0, "optimizer_effective": None}
    t0 = time.time()
    PROGRESS.write_text("", encoding="utf-8")

    def on_fit_epoch_end(trainer: Any) -> None:
        metrics = {str(k): float(v) for k, v in dict(getattr(trainer, "metrics", {}) or {}).items() if isinstance(v, (int, float))}
        ep = int(getattr(trainer, "epoch", 0) or 0) or (len(events) + 1)
        elapsed = time.time() - t0
        map50 = float(metrics.get("metrics/mAP50(B)", 0.0))
        map50_95 = float(metrics.get("metrics/mAP50-95(B)", 0.0))
        precision = float(metrics.get("metrics/precision(B)", 0.0))
        recall = float(metrics.get("metrics/recall(B)", 0.0))
        raw_fitness = getattr(trainer, "fitness", None)
        try:
            fitness = float(raw_fitness) if raw_fitness is not None else float(metrics.get("fitness", 0.1 * map50 + 0.9 * map50_95))
        except Exception:
            fitness = 0.1 * map50 + 0.9 * map50_95
        lr_log = dict(getattr(trainer, "lr", {}) or {})
        opt = getattr(trainer, "optimizer", None)
        if state["optimizer_effective"] is None and opt is not None:
            groups = []
            for pg in getattr(opt, "param_groups", []):
                groups.append(
                    {
                        "params": len(pg.get("params", [])),
                        "lr": float(pg.get("lr")) if pg.get("lr") is not None else None,
                        "initial_lr": float(pg.get("initial_lr")) if pg.get("initial_lr") is not None else None,
                        "weight_decay": float(pg.get("weight_decay")) if pg.get("weight_decay") is not None else None,
                        "betas": list(pg.get("betas")) if pg.get("betas") is not None else None,
                    }
                )
            state["optimizer_effective"] = {"class": type(opt).__name__, "param_groups": groups}
        tloss = {}
        try:
            tloss = {str(k): float(v) for k, v in dict(getattr(trainer, "tloss", {}) or {}).items() if isinstance(v, (int, float))}
        except Exception:
            tloss = {}
        ev = {
            "epoch": ep,
            "elapsed_s": round(elapsed, 1),
            "epoch_time_s": round(float(getattr(trainer, "epoch_time", 0.0) or 0.0), 1),
            "mAP50": map50,
            "mAP50_95": map50_95,
            "precision": precision,
            "recall": recall,
            "fitness": fitness,
            "lr": {str(k): float(v) for k, v in lr_log.items()},
            "train_loss": tloss,
        }
        if ep > args.epochs:
            # Ultralytics final_eval() validates best.pt and fires on_fit_epoch_end once
            # more with trainer.epoch == epochs + 1; it is NOT a training epoch.
            ev["event"] = "final_eval_best"
            state["final_eval_best"] = ev
            append_jsonl(PROGRESS, {"ts": now_iso(), **ev})
            log(
                f"r747 final_eval best.pt: mAP50={map50:.6f} mAP50-95={map50_95:.6f} "
                f"P={precision:.6f} R={recall:.6f} elapsed={elapsed:.1f}s"
            )
            return
        events.append(ev)
        append_jsonl(PROGRESS, {"ts": now_iso(), **ev})
        state["best_map50"] = max(state["best_map50"], map50)
        log(
            f"r747 epoch {ep}/{args.epochs} internal-val: mAP50={map50:.6f} mAP50-95={map50_95:.6f} "
            f"P={precision:.6f} R={recall:.6f} fitness={fitness:.6f} elapsed={elapsed:.1f}s "
            f"lr={lr_log.get('lr/pg0')}"
        )
        if state["stop_reason"] is None:
            if ep == 1 and map50 < EARLY_STOP_MAP50:
                trainer.stop = True
                state["stop_reason"] = "early_stop_epoch1_internal_mAP50_lt_0.05_degenerate"
            elif ep >= 2 and state["best_map50"] < EARLY_STOP_MAP50:
                trainer.stop = True
                state["stop_reason"] = f"early_stop_internal_mAP50_below_0.05_after_epoch_{ep}_degenerate"
            elif elapsed >= args.max_train_seconds and ep < args.epochs:
                trainer.stop = True
                state["stop_reason"] = f"max_train_seconds_{args.max_train_seconds:g}_reached_after_epoch_{ep}"
        if state["stop_reason"] is None:
            if ep >= args.epochs:
                state["stop_reason"] = "completed_all_requested_epochs"
            elif bool(getattr(trainer, "stop", False)):
                state["stop_reason"] = "ultralytics_internal_early_stop"
        if trainer.stop:
            log(f"r747 training stop flagged at epoch {ep}: {state['stop_reason']}")

    model = YOLO(str(INIT_WEIGHTS))
    model.add_callback("on_fit_epoch_end", on_fit_epoch_end)
    train_kwargs = dict(
        data=str(DATA_YAML),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device="cpu",
        seed=0,
        workers=args.workers,
        pretrained=True,
        optimizer="AdamW",
        lr0=args.lr0,
        lrf=args.lrf,
        patience=args.patience,
        warmup_epochs=args.warmup_epochs,
        close_mosaic=args.close_mosaic,
        plots=False,
        verbose=True,
        deterministic=True,
        amp=False,
        cache=False,
        project=str(RUNS),
        name=run_name,
        exist_ok=False,
        save=True,
        val=True,
    )
    train_exc: str | None = None
    try:
        model.train(**train_kwargs)
    except Exception as exc:  # keep partial facts, then re-raise after dumping what we have
        train_exc = f"{type(exc).__name__}: {exc}"
        log(f"TRAIN EXCEPTION: {train_exc}")
    wall = time.time() - t0

    trainer = getattr(model, "trainer", None)
    run_dir = Path(trainer.save_dir) if trainer is not None else save_dir
    best_pt = Path(trainer.best) if trainer is not None else run_dir / "weights" / "best.pt"
    last_pt = Path(trainer.last) if trainer is not None else run_dir / "weights" / "last.pt"
    # Stock trainer may leave best.pt absent if fitness never improved; fall back to last.pt.
    usable_best: Path | None = None
    for cand in (best_pt, last_pt):
        try:
            if cand.is_file() and cand.stat().st_size > 0:
                usable_best = cand
                break
        except Exception:
            pass
    stable_best = WEIGHTS / f"heat_specialist_{CONFIG}_r747_best.pt"
    stable_last = WEIGHTS / f"heat_specialist_{CONFIG}_r747_last.pt"
    if usable_best is not None:
        shutil.copy2(usable_best, stable_best)
    if last_pt.is_file():
        shutil.copy2(last_pt, stable_last)

    actual_args: dict[str, Any] = {}
    args_yaml = run_dir / "args.yaml"
    if args_yaml.is_file():
        try:
            import yaml

            actual_args = yaml.safe_load(args_yaml.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            actual_args = {"_parse_error": str(exc)}
    parsed = R744.parse_results_csv(run_dir / "results.csv")
    opt_final: dict[str, Any] = {}
    if trainer is not None and getattr(trainer, "optimizer", None) is not None:
        try:
            opt_final = {
                "class": type(trainer.optimizer).__name__,
                "param_groups": len(trainer.optimizer.param_groups),
                "final_lrs": [float(pg.get("lr")) for pg in trainer.optimizer.param_groups if pg.get("lr") is not None],
                "weight_decays": [float(pg.get("weight_decay")) for pg in trainer.optimizer.param_groups if pg.get("weight_decay") is not None],
            }
        except Exception as exc:
            opt_final = {"_error": str(exc)}
    stopper = getattr(trainer, "stopper", None) if trainer is not None else None
    stopper_info: dict[str, Any] = {}
    if stopper is not None:
        stopper_info = {
            "best_fitness": float(getattr(stopper, "best_fitness", 0.0) or 0.0),
            "best_epoch": getattr(stopper, "best_epoch", None),
            "possible_stop": bool(getattr(stopper, "possible_stop", False)),
        }
    if state["stop_reason"] is None:
        if train_exc:
            state["stop_reason"] = "exception_during_training"
        elif len(events) >= args.epochs:
            state["stop_reason"] = "completed_all_requested_epochs"
        else:
            state["stop_reason"] = "unknown_stopped_before_requested_epochs"

    summary = {
        "task": "task-101 / r747 heat-specialist pilot2 (single-process retry after DSH crash)",
        "stage": "train",
        "generated_at": now_iso(),
        "config": CONFIG,
        "config_label": R744.CONFIGS[CONFIG]["label"],
        "data_yaml": str(DATA_YAML),
        "data_yaml_sha256": sha256_file(DATA_YAML),
        "dataset": dataset_counts(),
        "dataset_expected_from_r744_prepare": KNOWN_DATASET_COUNTS,
        "init_weights": str(INIT_WEIGHTS),
        "init_weights_sha256": sha256_file(INIT_WEIGHTS),
        "a3_used_in_training": False,
        "requested": {
            "epochs": args.epochs,
            "imgsz": args.imgsz,
            "batch": args.batch,
            "device": "cpu",
            "seed": 0,
            "optimizer": args.optimizer,
            "lr0": args.lr0,
            "lrf": args.lrf,
            "patience": args.patience,
            "warmup_epochs": args.warmup_epochs,
            "close_mosaic": args.close_mosaic,
            "workers": args.workers,
            "torch_threads": args.threads,
            "amp": False,
            "deterministic": True,
            "max_train_seconds": args.max_train_seconds,
            "single_training_process": True,
        },
        "actual_args_subset": {
            k: actual_args.get(k)
            for k in (
                "model",
                "data",
                "epochs",
                "imgsz",
                "batch",
                "device",
                "seed",
                "workers",
                "optimizer",
                "lr0",
                "lrf",
                "momentum",
                "weight_decay",
                "patience",
                "warmup_epochs",
                "warmup_bias_lr",
                "warmup_momentum",
                "close_mosaic",
                "mosaic",
                "fliplr",
                "flipud",
                "hsv_h",
                "hsv_s",
                "hsv_v",
                "degrees",
                "translate",
                "scale",
                "cos_lr",
                "amp",
                "deterministic",
                "freeze",
                "cache",
                "time",
            )
            if k in actual_args
        },
        "optimizer_effective_at_first_val": state["optimizer_effective"],
        "optimizer_final": opt_final,
        "epochs_requested": args.epochs,
        "epochs_completed": len(events),
        "final_eval_best": state.get("final_eval_best"),
        "callback_note": "on_fit_epoch_end fires once per training epoch (trainer.epoch 1..epochs) plus once inside Ultralytics final_eval() for best.pt (trainer.epoch == epochs+1, recorded separately under final_eval_best, not as a training epoch).",
        "stop_reason": state["stop_reason"],
        "train_exception": train_exc,
        "wall_seconds": round(wall, 1),
        "save_dir": str(run_dir),
        "best_pt": str(best_pt) if best_pt.is_file() else None,
        "last_pt": str(last_pt) if last_pt.is_file() else None,
        "usable_best_weight": str(usable_best) if usable_best is not None else None,
        "best_pt_stable_copy": str(stable_best) if stable_best.is_file() else None,
        "last_pt_stable_copy": str(stable_last) if stable_last.is_file() else None,
        "args_yaml": str(args_yaml) if args_yaml.is_file() else None,
        "results_csv": str(run_dir / "results.csv"),
        "ultralytics_stopper": stopper_info,
        "epoch_events": events,
        "internal_val": parsed,
        "internal_val_note": "Ultralytics val = 30 heat positives + 120 zero-heat negatives from v13 val (model-selection only, not final metric).",
        "console_log": args.log_path,
    }
    write_json(TRAIN_JSON, summary)
    log(f"r747 train done wall={wall:.1f}s epochs_completed={len(events)} stop_reason={state['stop_reason']} usable_best={usable_best}")
    log(f"r747 train summary -> {TRAIN_JSON}")
    if train_exc and len(events) == 0:
        raise RuntimeError(f"training failed before any epoch: {train_exc}")
    return summary


# ---------------------------------------------------------------------------
# stage: eval (A3 count metrics + Kimi weak-bbox diagnostic)
# ---------------------------------------------------------------------------
def _iou_xyxy(a: list[float], b: list[float]) -> float:
    x1 = max(float(a[0]), float(b[0]))
    y1 = max(float(a[1]), float(b[1]))
    x2 = min(float(a[2]), float(b[2]))
    y2 = min(float(a[3]), float(b[3]))
    iw = max(0.0, x2 - x1)
    ih = max(0.0, y2 - y1)
    inter = iw * ih
    ua = max(0.0, float(a[2]) - float(a[0])) * max(0.0, float(a[3]) - float(a[1])) + max(0.0, float(b[2]) - float(b[0])) * max(0.0, float(b[3]) - float(b[1])) - inter
    return inter / ua if ua > 0 else 0.0


def kimi_weak_bbox_diag(raw: dict[str, Any], a3: dict[str, Any], confs: list[float], iou_thr: float = KIMI_IOU_THR) -> dict[str, Any]:
    """Object-level diagnostic of predicted heat boxes vs Kimi AI-estimated weak boxes.

    Greedy one-to-one matching at IoU >= iou_thr (preds sorted by descending score).
    The weak boxes are AI visual estimates (kimi-k3.1-pro), NOT human GT / acceptance.
    """
    kimi = read_json(KIMI_WEAK)
    rows_by_contact = {str(x["contact_index"]): x for x in a3["rows"]}
    sweep: list[dict[str, Any]] = []
    for conf in confs:
        tp = fp = fn = 0
        matched_ious: list[float] = []
        image_hits = 0
        per_image: list[dict[str, Any]] = []
        for kimg in kimi["per_image"]:
            ci = str(kimg["contact_index"])
            if ci not in rows_by_contact:
                raise KeyError(f"Kimi contact {ci} not in A3 numeric rows")
            row = rows_by_contact[ci]
            name = Path(row["abs_path"]).name
            rec = raw[name]
            preds = sorted(
                [(float(s), [float(v) for v in xy]) for s, xy in zip(rec["scores"], rec["xyxy"]) if float(s) >= conf],
                key=lambda t: -t[0],
            )
            gts = [[float(v) for v in g["bbox_xyxy"]] for g in kimg["heat_sources"]]
            matched_gt: set[int] = set()
            pairs: list[dict[str, Any]] = []
            for pi, (score, pb) in enumerate(preds):
                best_j: int | None = None
                best_iou = 0.0
                for gi, gb in enumerate(gts):
                    if gi in matched_gt:
                        continue
                    iou = _iou_xyxy(pb, gb)
                    if iou > best_iou:
                        best_iou = iou
                        best_j = gi
                if best_j is not None and best_iou >= iou_thr:
                    matched_gt.add(best_j)
                    pairs.append({"pred_index": pi, "gt_index": best_j, "score": round(score, 5), "iou": round(best_iou, 4)})
                    matched_ious.append(best_iou)
            ntp = len(pairs)
            nfp = len(preds) - ntp
            nfn = len(gts) - ntp
            tp += ntp
            fp += nfp
            fn += nfn
            image_hits += int(ntp > 0)
            best_gt_iou = []
            for gb in gts:
                best_gt_iou.append(round(max([_iou_xyxy(pb, gb) for _, pb in preds], default=0.0), 4))
            per_image.append(
                {
                    "contact_index": ci,
                    "image_id": row["image_id"],
                    "a3_gt_heat": row["gt_heat"],
                    "kimi_weak_boxes": len(gts),
                    "pred_boxes_at_conf": len(preds),
                    "tp": ntp,
                    "fp": nfp,
                    "fn": nfn,
                    "matched": pairs,
                    "best_iou_per_weak_gt": best_gt_iou,
                    "pred_scores_top": [round(s, 5) for s, _ in preds[:10]],
                }
            )
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        sweep.append(
            {
                "conf": conf,
                "iou_thr": iou_thr,
                "weak_gt_boxes": sum(len(k["heat_sources"]) for k in kimi["per_image"]),
                "pred_boxes": tp + fp,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": round(precision, 6),
                "recall": round(recall, 6),
                "f1": round(f1, 6),
                "anyhit_images": image_hits,
                "anyhit_of": len(kimi["per_image"]),
                "mean_matched_iou": round(sum(matched_ious) / len(matched_ious), 4) if matched_ious else 0.0,
                "per_image": per_image,
            }
        )
    best_f1 = max(sweep, key=lambda m: (m["f1"], m["tp"], -m["fp"]))
    best_tp = max(sweep, key=lambda m: (m["tp"], -m["fp"], m["f1"]))
    return {
        "source_json": str(KIMI_WEAK),
        "reviewer": kimi.get("reviewer"),
        "weak_label_warning": "Kimi bboxes are AI-estimated visual weak labels for review only; NOT human GT, NOT acceptance evidence.",
        "gt_note": "Weak GT = 10 Kimi-estimated heat boxes over the 8 A3 positive images (#06,#08,#10,#33,#34,#35,#39,#43). The 35 zero-heat A3 images have no Kimi boxes and are covered only by the A3 count-level zero-heat FP metrics.",
        "matching": f"greedy one-to-one, predictions sorted by descending score, match if IoU >= {iou_thr}; confidence threshold applied to the raw conf=0.01 predictions",
        "coordinate_space": "original-image pixel xyxy (same as Ultralytics predict)",
        "conf_sweep": sweep,
        "best_f1": {"conf": best_f1["conf"], "f1": best_f1["f1"], "tp": best_f1["tp"], "fp": best_f1["fp"], "fn": best_f1["fn"]},
        "best_tp_then_low_fp": {"conf": best_tp["conf"], "f1": best_tp["f1"], "tp": best_tp["tp"], "fp": best_tp["fp"], "fn": best_tp["fn"]},
    }


def eval_stage(args: argparse.Namespace) -> dict[str, Any]:
    _set_cpu_threads(args.threads)
    import torch

    torch.set_num_threads(args.threads)
    try:
        torch.set_num_interop_threads(1)
    except Exception:
        pass
    from ultralytics import YOLO

    weights = Path(args.weights) if args.weights else (WEIGHTS / f"heat_specialist_{CONFIG}_r747_best.pt")
    if not weights.is_file() or weights.stat().st_size == 0:
        raise FileNotFoundError(f"eval weights missing: {weights}")
    a3 = R744.read_a3()
    rows = a3["rows"]
    gts = [int(x["gt_heat"]) for x in rows]
    contacts = [str(x["contact_index"]) for x in rows]
    log(f"r747 eval start {now_iso()} cfg=A weights={weights} on {len(rows)} A3 numeric images (8 pos / 35 zero; gt_total={a3['gt_total']})")
    t0 = time.time()
    model = YOLO(str(weights))
    res = model.predict(
        source=[x["abs_path"] for x in rows],
        imgsz=args.imgsz,
        conf=PRED_CONF,
        iou=args.iou,
        max_det=args.max_det,
        device="cpu",
        verbose=False,
        save=False,
        stream=False,
        augment=False,
    )
    wall = time.time() - t0
    by_name: dict[str, Any] = {}
    for r in res:
        name = Path(str(r.path)).name
        boxes_obj = r.boxes
        if boxes_obj is None or len(boxes_obj) == 0:
            scores: list[float] = []
            xyxy: list[list[float]] = []
            clss: list[int] = []
        else:
            scores = [float(v) for v in boxes_obj.conf.cpu().numpy().tolist()]
            xyxy = [[round(float(v), 2) for v in row] for row in boxes_obj.xyxy.cpu().numpy().tolist()]
            clss = [int(v) for v in boxes_obj.cls.cpu().numpy().tolist()]
        by_name[name] = {"scores": [round(s, 5) for s in scores], "xyxy": xyxy, "cls": clss}
    missing = [x["contact_index"] for x in rows if Path(x["abs_path"]).name not in by_name]
    if missing:
        raise RuntimeError(f"predictions missing for {len(missing)} images: {missing[:5]}")
    if any(c != 0 for v in by_name.values() for c in v["cls"]):
        raise RuntimeError("unexpected non-zero class id from single-class model")

    sweep: list[dict[str, Any]] = []
    for conf in CONFS:
        pred_counts = [sum(1 for s in by_name[Path(x["abs_path"]).name]["scores"] if s >= conf) for x in rows]
        m = R744.metrics_from_counts(gts, pred_counts, conf)
        m["meets_target_rule"] = "TP>=5 of 10 AND zero-heat FP images<=1 of 35"
        # r744.metrics_from_counts stores indices as strings; cast back to int for indexing.
        m["positive_hit_contacts"] = [contacts[int(i)] for i in m["positive_hit_indices"]]
        m["zero_heat_fp_contacts"] = [contacts[int(i)] for i in m["zero_heat_fp_indices"]]
        m["pred_boxes_by_positive"] = {
            rows[i]["contact_index"]: int(pred_counts[i]) for i in range(len(rows)) if gts[i] > 0
        }
        sweep.append(m)
    # Supplementary post-hoc diagnostic BELOW the required conf sweep: does simply
    # lowering the confidence threshold produce a usable operating point?
    low_confs = [0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09]
    low_sweep: list[dict[str, Any]] = []
    for conf in low_confs:
        pred_counts = [sum(1 for s in by_name[Path(x["abs_path"]).name]["scores"] if s >= conf) for x in rows]
        m = R744.metrics_from_counts(gts, pred_counts, conf)
        m["positive_hit_contacts"] = [contacts[int(i)] for i in m["positive_hit_indices"]]
        m["zero_heat_fp_contacts"] = [contacts[int(i)] for i in m["zero_heat_fp_indices"]]
        low_sweep.append(m)
    low_kimi = kimi_weak_bbox_diag(by_name, a3, [0.02, 0.03, 0.05], KIMI_IOU_THR)
    per_image = []
    for x in rows:
        v = by_name[Path(x["abs_path"]).name]
        scores = v["scores"]
        per_image.append(
            {
                "contact_index": x["contact_index"],
                "image_id": x["image_id"],
                "image_name": Path(x["image_path"]).name,
                "gt_heat": x["gt_heat"],
                "pred_boxes_at_0.01": len(scores),
                "max_conf": round(max(scores), 6) if scores else 0.0,
                "pred_counts_by_conf": {str(c): sum(1 for s in scores if s >= c) for c in CONFS},
                "scores": [round(s, 4) for s in sorted(scores, reverse=True)[:10]],
                "xyxy": v["xyxy"],
            }
        )
    meets = [m for m in sweep if m["meets_target"]]
    best_f1 = max(sweep, key=lambda m: (m["f1"], m["tp"], -m["zero_heat_fp_images"]))
    best_tp_clean = max(sweep, key=lambda m: (m["tp"], -m["zero_heat_fp_images"], -m["zero_heat_fp_boxes"], m["f1"]))
    eval_summary = {
        "task": "task-101 / r747 heat specialist pilot2",
        "stage": "eval",
        "generated_at": now_iso(),
        "config": CONFIG,
        "weights": str(weights),
        "weights_sha256": sha256_file(weights),
        "eval_set": {
            "csv": str(R744.A3_CSV),
            "numeric_images": a3["numeric_images"],
            "positives": a3["positives"],
            "zeros": a3["zeros"],
            "gt_total": a3["gt_total"],
            "excluded_non_numeric": [x["contact_index"] for x in a3["excluded_non_numeric"]],
            "note": "A3 43 numeric heat_source_count_gt images; count-level metrics TP=sum min(gt,pred) with no bbox GT; post-hoc dev, not blind acceptance; A3 never used in training.",
        },
        "predict_args": {
            "imgsz": args.imgsz,
            "conf_predict": PRED_CONF,
            "iou": args.iou,
            "max_det": args.max_det,
            "device": "cpu",
            "threads": args.threads,
            "nms_note": "single predict call at conf=0.01, iou=0.7, max_det=300; sweep thresholds applied afterwards (higher-score box survives NMS, so thresholded counts are equivalent to per-conf NMS filtering)",
        },
        "conf_sweep": sweep,
        "meets_target_confs": [m["conf"] for m in meets],
        "target_met_any_conf": bool(meets),
        "best_f1_conf": best_f1["conf"],
        "best_f1_value": best_f1["f1"],
        "best_tp_clean_conf": best_tp_clean["conf"],
        "best_tp_clean_value": best_tp_clean["tp"],
        "a3_max_conf_positives": round(max([im["max_conf"] for im in per_image if im["gt_heat"] > 0], default=0.0), 6),
        "a3_max_conf_zero_heat": round(max([im["max_conf"] for im in per_image if im["gt_heat"] == 0], default=0.0), 6),
        "supplementary_low_conf_diagnostic": {
            "note": "Post-hoc diagnostic BELOW the required conf sweep {0.10..0.50}; NOT part of the target sweep and NOT acceptance evidence. Shows whether simply lowering conf would help.",
            "conf_sweep": low_sweep,
            "kimi_weak_bbox_low_conf": [
                {
                    **{k: m[k] for k in ("conf", "tp", "fp", "fn", "precision", "recall", "f1", "anyhit_images", "anyhit_of", "mean_matched_iou", "pred_boxes")},
                    "per_image": m["per_image"] if m["conf"] <= 0.03 else [],
                }
                for m in low_kimi["conf_sweep"]
            ],
        },
        "per_image": per_image,
        "prediction_wall_seconds": round(wall, 1),
    }
    write_json(EVAL_JSON, eval_summary)
    write_json(EVAL_RAW, by_name)
    log(
        f"r747 A3 eval done: target_met={bool(meets)} confs={[m['conf'] for m in meets]} "
        f"best_f1={best_f1['f1']}@{best_f1['conf']} best_tp={best_tp_clean['tp']}@{best_tp_clean['conf']} wall={wall:.1f}s"
    )

    kimi_diag = kimi_weak_bbox_diag(by_name, a3, CONFS)
    write_json(KIMI_JSON, kimi_diag)
    bf = kimi_diag["best_f1"]
    bt = kimi_diag["best_tp_then_low_fp"]
    log(f"r747 Kimi weak-bbox diag: best_f1={bf['f1']}@{bf['conf']} tp={bf['tp']} fp={bf['fp']} fn={bf['fn']}; best_tp={bt['tp']}@{bt['conf']} (weak GT, not human)")

    # append kimi block to eval summary (for report stage), keep single source of truth in EVAL_JSON
    eval_summary["kimi_weak_bbox_diag"] = kimi_diag
    write_json(EVAL_JSON, eval_summary)
    return eval_summary


# ---------------------------------------------------------------------------
# stage: report
# ---------------------------------------------------------------------------
def _fmt(x: Any, nd: int = 4) -> str:
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return "-"


def _md_sweep(sweep: list[dict[str, Any]]) -> str:
    lines = [
        "| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 零热源FP图/35 | 零热源FP框 | 达标 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for m in sweep:
        lines.append(
            f"| {m['conf']:.2f} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
            f"{m['anyhit_positives']}/8 | {m['zero_heat_fp_images']}/35 | {m['zero_heat_fp_boxes']} | {'YES' if m['meets_target'] else 'no'} |"
        )
    return "\n".join(lines)


def _md_kimi_sweep(sweep: list[dict[str, Any]]) -> str:
    lines = [
        "| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 命中框平均IoU | pred框数 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in sweep:
        lines.append(
            f"| {m['conf']:.2f} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
            f"{m['anyhit_images']}/{m['anyhit_of']} | {m['mean_matched_iou']:.3f} | {m['pred_boxes']} |"
        )
    return "\n".join(lines)


def report_stage(args: argparse.Namespace) -> dict[str, Any]:
    if not TRAIN_JSON.is_file():
        raise FileNotFoundError(f"{TRAIN_JSON} missing; run --stage train first")
    train = read_json(TRAIN_JSON)
    ev = read_json(EVAL_JSON)
    kimi = ev.get("kimi_weak_bbox_diag") or read_json(KIMI_JSON)
    rows = train["internal_val"]["epoch_rows"]
    max_map50 = max([float(r["mAP50"] or 0.0) for r in rows], default=0.0)
    final_map50 = float(rows[-1]["mAP50"] or 0.0) if rows else 0.0
    internal_learned = max_map50 > LEARNING_MAP50
    a3_target = bool(ev["target_met_any_conf"])
    n_epochs = int(train["epochs_completed"])
    stop_reason = train["stop_reason"]
    degenerate = stop_reason.startswith("early_stop") and "degenerate" in stop_reason
    max_pos_conf = round(max([float(im["max_conf"]) for im in ev["per_image"] if im["gt_heat"] > 0], default=0.0), 6)
    max_zero_conf = round(max([float(im["max_conf"]) for im in ev["per_image"] if im["gt_heat"] == 0], default=0.0), 6)
    low = ev.get("supplementary_low_conf_diagnostic") or {}
    low_sweep = low.get("conf_sweep", [])
    low_good = [m for m in low_sweep if m.get("meets_target")]
    low_clean_tp = max([m["tp"] for m in low_sweep if m["zero_heat_fp_images"] <= TARGET_ZERO_FP_IMAGES], default=0)
    first_zero_tp = next((m["conf"] for m in low_sweep if m["tp"] == 0), None)

    reasons: list[str] = []
    if n_epochs < 1:
        reasons.append("no epoch completed")
    if degenerate:
        reasons.append(f"internal val mAP50 stayed below {EARLY_STOP_MAP50} (degenerate) -> early stop")
    if not internal_learned:
        reasons.append(f"internal val max mAP50={max_map50:.4f} is not > {LEARNING_MAP50} (no clear learning)")
    else:
        reasons.append(f"internal val max mAP50={max_map50:.4f} > {LEARNING_MAP50} (learning signal on model-selection split)")
    if a3_target:
        reasons.append("A3 target met at conf " + ", ".join(f"{c:.2f}" for c in ev["meets_target_confs"]) + " (TP>=5/10 and zero-heat FP images<=1/35)")
    else:
        best_tp = max(m["tp"] for m in ev["conf_sweep"])
        reasons.append(
            f"A3 target NOT met at any conf in the required sweep {CONFS}: best TP={best_tp}/10, zero-heat FP images=0/35 is clean-but-empty at conf>=0.10; "
            f"all 43 images have max prediction confidence below 0.10 (positives max={max_pos_conf:.4f} at #08, zero-heat max={max_zero_conf:.4f} at #38)"
        )
        if low_sweep and not low_good:
            reasons.append(
                f"supplementary low-conf diagnostic below the sweep also has no feasible operating point (conf 0.01: TP={low_sweep[0]['tp']}/10 with zero-heat FP images={low_sweep[0]['zero_heat_fp_images']}/35; "
                f"conf>=0.035: TP=0; highest TP among low-confs with zero-heat FP images<=1 is {low_clean_tp})"
            )
    if stop_reason.startswith("max_train_seconds"):
        reasons.append(f"time budget stop: {stop_reason}; epochs_completed={n_epochs}/{train['epochs_requested']} (inconclusive on full 6-epoch schedule)")
    if train.get("train_exception"):
        reasons.append(f"training exception: {train['train_exception']}")

    if a3_target and internal_learned and n_epochs >= 1 and not degenerate:
        verdict = "positive_candidate"
    else:
        verdict = "negative"

    payload = {
        "task": "task-101 / r747 heat-specialist pilot2 (single-process retry after DSH crash)",
        "generated_at": now_iso(),
        "config": ev["config"],
        "verdict": verdict,
        "verdict_reasons": reasons,
        "criteria": {
            "internal_learning": f"max internal-val mAP50 > {LEARNING_MAP50}",
            "a3_target": f"at some conf in {CONFS}: TP>=5 of 10 and zero-heat FP images<=1 of 35",
            "verdict_rule": "positive_candidate iff internal_learning AND a3_target AND >=1 epoch completed AND not early-stopped degenerate; otherwise negative",
            "early_stop_rule": f"stop after epoch 1 if internal-val mAP50 < {EARLY_STOP_MAP50}; stop after >=2 epochs if best mAP50 still < {EARLY_STOP_MAP50}",
        },
        "training": train,
        "a3_eval": ev,
        "kimi_weak_bbox_diag": kimi,
        "summary": {
            "verdict": verdict,
            "epochs_requested": train["epochs_requested"],
            "epochs_completed": n_epochs,
            "stop_reason": stop_reason,
            "train_wall_seconds": train["wall_seconds"],
            "optimizer": "AdamW",
            "lr0": train["requested"]["lr0"],
            "internal_val_max_mAP50": max_map50,
            "internal_val_final_mAP50": final_map50,
            "internal_val_learned": internal_learned,
            "a3_target_met": a3_target,
            "a3_target_met_confs": ev["meets_target_confs"],
            "a3_best_f1": {"conf": ev["best_f1_conf"], "f1": ev["best_f1_value"]},
            "a3_best_tp_clean": {"conf": ev["best_tp_clean_conf"], "tp": ev["best_tp_clean_value"]},
            "kimi_weak_best_f1": kimi["best_f1"],
            "kimi_weak_best_tp": kimi["best_tp_then_low_fp"],
            "a3_max_conf_positives": max_pos_conf,
            "a3_max_conf_zero_heat": max_zero_conf,
            "a3_required_sweep_all_zero_tp": all(m["tp"] == 0 for m in ev["conf_sweep"]),
            "a3_required_sweep_all_zero_pred": all(m["pred_total"] == 0 for m in ev["conf_sweep"]),
            "a3_supp_low_conf_best_tp_at_zero_fp_le_1": low_clean_tp,
            "a3_supp_low_conf_feasible_confs": [m["conf"] for m in low_good],
            "a3_supp_low_conf_first_conf_with_zero_tp": first_zero_tp,
            "a3_used_in_training": False,
            "default_blind_csv_changed": False,
        },
        "caveats": [
            "A3 43 numeric images (8 pos / 35 zero; gt_total=10) are post-hoc dev evaluation; count-level TP=sum min(gt,pred) has no bbox GT; not blind acceptance.",
            "At the required conf sweep {0.10..0.50} the model emits ZERO boxes on all 43 A3 images; zero-heat FP=0/35 is therefore clean-but-empty, not evidence of precision.",
            "Leak check (r744 prepare.json leak_check): A3 basename overlap with v13/v3 train pool = 0, SHA256 overlap = 0, dHash<=8 confirmed same-scene = 0; only A_heat_core (train 540) was used; A3 never used in training.",
            "Internal val (150 images: 30 pos / 38 boxes + 120 zero) is the Ultralytics validation split used for model selection; not the final metric.",
            "Kimi boxes are AI-estimated weak labels (kimi-k3.1-pro), NOT human GT / acceptance; only the 8 A3 positive images are covered.",
            "This is a small single-config CPU pilot; no default/blind/CSV/threshold changes.",
            "Single training process only; torch threads<=8; workers=2; background job; no concurrent second training.",
        ],
        "files": {
            "script": str(Path(__file__).resolve()),
            "report_json": str(REPORT_JSON),
            "report_md": str(REPORT_MD),
            "train_json": str(TRAIN_JSON),
            "train_progress_jsonl": str(PROGRESS),
            "eval_json": str(EVAL_JSON),
            "eval_raw_predictions": str(EVAL_RAW),
            "kimi_weak_diag": str(KIMI_JSON),
            "run_dir": train["save_dir"],
            "best_weights": train["best_pt_stable_copy"] or train["best_pt"],
        },
    }

    # ---- Markdown ----
    rd = train["requested"]
    aa = train["actual_args_subset"]
    opt_eff = train.get("optimizer_effective_at_first_val") or {}
    opt_final = train.get("optimizer_final") or {}
    ocl = opt_eff.get("class")
    init_lrs = [g.get("lr") for g in (opt_eff.get("param_groups") or [])]
    fin_lrs = opt_final.get("final_lrs")
    stop_zh = stop_reason
    md: list[str] = []
    md.append("# 热源专项第二轮 r747：单进程 yolo11n 配置A 短训练 + A3 评测 + Kimi 弱框诊断")
    md.append("")
    md.append(f"- 任务：task-101（r744 被 DSH 崩溃中断后的重试；单训练进程，CPU threads≤8，workers=2）")
    md.append(f"- 生成时间：{payload['generated_at']}")
    md.append(f"- **结论 verdict：`{verdict}`**")
    md.append("")
    md.append("## 0. 结论摘要")
    md.append("")
    md.append(f"- 训练：config A / init `models/yolo11n.pt` / 显式 `optimizer=AdamW lr0=0.001`；实际完成 **{n_epochs}/{train['epochs_requested']} epochs**，wall **{train['wall_seconds']}s**，stop_reason=`{stop_reason}`。")
    md.append(f"- 内部 val mAP50 曲线：`{', '.join(f'{float(r['mAP50'] or 0.0):.4f}' for r in rows)}`（max={max_map50:.4f}，final={final_map50:.4f}，判定阈值>{LEARNING_MAP50} → {'learned' if internal_learned else 'not learned'}）。")
    md.append(f"- A3（43 numeric：8 pos/35 zero，gt_total=10）：目标（某 conf 上 TP≥5/10 且零热源 FP 图≤1/35）→ **{'达成' if a3_target else '未达成'}**；达标 conf={ev['meets_target_confs']}；best F1={ev['best_f1_value']:.3f}@{ev['best_f1_conf']:.2f}；best TP={ev['best_tp_clean_value']}@{ev['best_tp_clean_conf']:.2f}。")
    md.append(f"- A3 逐图最大置信度：8 张正图 max_conf={max_pos_conf:.4f}（最高 #08），35 张零热源图 max_conf={max_zero_conf:.4f}（最高 #38）；规定 sweep conf≥0.10 时 43 张图全部零预测（TP=0、FP=0 → clean-but-empty，不是“高精度命中”）。")
    if low_sweep:
        l001 = low_sweep[0]
        l002 = next((m for m in low_sweep if m["conf"] == 0.02), None)
        md.append(
            f"- 补充低阈值诊断（**低于规定 sweep 的 post-hoc，非达标口径**）：conf 0.01 → TP {l001['tp']}/10、FP {l001['fp']}、零热源FP图 {l001['zero_heat_fp_images']}/35；"
            + (f"conf 0.02 → TP {l002['tp']}/10、零热源FP图 {l002['zero_heat_fp_images']}/35；" if l002 else "")
            + f"conf≥{first_zero_tp} → TP 0；零热源FP图≤1 的 conf 里最高 TP={low_clean_tp} → 降低阈值同样没有同时满足 TP≥5 与零FP图≤1 的工作点。"
        )
    md.append(f"- Kimi AI 弱框（10 个框/8 张 A3 正图，IoU≥0.5，**AI 弱 GT 非人工金标**）：best F1={kimi['best_f1']['f1']:.3f}@{kimi['best_f1']['conf']:.2f}（TP={kimi['best_f1']['tp']}, FP={kimi['best_f1']['fp']}, FN={kimi['best_f1']['fn']}）；best TP={kimi['best_tp_then_low_fp']['tp']}@{kimi['best_tp_then_low_fp']['conf']:.2f}。")
    md.append(f"- 原因/判据：{'；'.join(reasons)}。")
    md.append("- 未改 default/blind/CSV/阈值；A3 图未进入训练；无 git commit/push。")
    md.append("")
    md.append("## 1. 训练配置与实际生效参数")
    md.append("")
    md.append(f"- 数据：`{train['data_yaml']}`；复核计数 `{json.dumps(train['dataset'], ensure_ascii=False)}`；与 r744 prepare 期望一致={train['dataset'].get('matches_expected_r744_prepare')}。")
    md.append(f"- 初始化权重：`{train['init_weights']}`（存在且加载；sha256={train['init_weights_sha256'][:16]}…）；非 fallback。")
    md.append("- 关键改动 vs r744 默认：`optimizer=AdamW` 显式（Ultralytics `auto` 会忽略 lr0 并改写为 MuSGD/AdamW 自动 lr，r744 bench 即因此退化）；epochs=6；threads=8（上限）；close_mosaic=2（短 schedule 下保留前 4 epoch mosaic，脚本默认 5 会从 epoch2 就关闭）；warmup_epochs=1.0（沿用 r744 默认）；其余沿用 r744 argparse 默认 (lrf=0.01, patience=8, imgsz=640, batch=8, workers=2, seed=0, deterministic=True, amp=False)。")
    md.append("")
    md.append("| 参数 | 请求值 | 实际 args.yaml |")
    md.append("|---|---|---|")
    for key in ("optimizer", "lr0", "lrf", "epochs", "imgsz", "batch", "device", "seed", "workers", "warmup_epochs", "warmup_bias_lr", "close_mosaic", "mosaic", "fliplr", "patience", "deterministic", "amp"):
        md.append(f"| {key} | {rd.get('optimizer') if key == 'optimizer' else rd.get(key, '-')} | {aa.get(key, '-')} |")
    md.append(f"| torch threads | {rd['torch_threads']}（≤8） | - |")
    md.append(f"| max_train_seconds | {rd['max_train_seconds']} | - |")
    md.append("")
    md.append(f"- 实际优化器（首个 epoch val 时回调读取）：class=`{ocl}`，param_groups={len(opt_eff.get('param_groups') or [])}，各组 lr={init_lrs}，weight_decay={[g.get('weight_decay') for g in (opt_eff.get('param_groups') or [])]}，betas={[g.get('betas') for g in (opt_eff.get('param_groups') or [])]}；训练结束各组 lr={fin_lrs}。")
    md.append(f"- 训练 wall={train['wall_seconds']}s；epochs completed={n_epochs}；stop_reason=`{stop_reason}`；train_exception={train.get('train_exception')}；best_pt（可用权重副本）=`{train['best_pt_stable_copy']}`；last_pt 副本=`{train['last_pt_stable_copy']}`。")
    md.append("")
    md.append("## 2. 每个 epoch 内部 val 曲线（150 图：30 pos/38 boxes + 120 zero）")
    md.append("")
    md.append("| epoch | elapsed_s | mAP50 | mAP50-95 | P | R | fitness | lr/pg0 |")
    md.append("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r, e in zip(rows, train["epoch_events"]):
        fit_show = e.get("fitness") or (0.1 * float(r["mAP50"] or 0.0) + 0.9 * float(r["mAP50_95"] or 0.0))
        md.append(
            f"| {r['epoch']} | {e.get('elapsed_s', '-')} | {_fmt(r['mAP50'], 6)} | {_fmt(r['mAP50_95'], 6)} | {_fmt(r['precision'], 6)} | {_fmt(r['recall'], 6)} | {_fmt(fit_show, 6)} | {_fmt(e.get('lr', {}).get('lr/pg0'), 6)} |"
        )
    md.append("")
    md.append("- 判定：epoch1 mAP50 < 0.05 → 退化早停；best mAP50 仍 <0.05 且 ≥2 epoch → 退化早停；否则继续到 epochs/时间预算。")
    md.append(f"- 实际：epochs_completed={n_epochs}，epoch1 mAP50={_fmt(rows[0]['mAP50'], 6) if rows else 'N/A'}，max mAP50={max_map50:.6f}；stop_reason=`{stop_reason}`。")
    fe = train.get("final_eval_best")
    if fe:
        md.append(
            f"- Ultralytics `final_eval()` 对 best.pt 的复核：mAP50={_fmt(fe.get('mAP50'), 6)}，mAP50-95={_fmt(fe.get('mAP50_95'), 6)}，"
            f"P={_fmt(fe.get('precision'), 6)}，R={_fmt(fe.get('recall'), 6)}（trainer.epoch={fe.get('epoch')}，是训练后的 best 复核，不计入训练 epochs_completed）。"
        )
    if train.get("fitness_backfill_note"):
        md.append("- 记录说明（事后修正，未重训）：运行中 on_fit_epoch_end 回调误读 `trainer.metrics['fitness']`（该键被 `trainer.validate()` pop，日志记成 0.0），且训练后 `final_eval()` 对 best.pt 的复核又触发一次 on_fit_epoch_end（trainer.epoch=epochs+1，曾被计为第 7 个 epoch）。事后按 results.csv 校正：epoch_events=6 个真实 epoch、epochs_completed=6、final_eval 移入 final_eval_best、fitness 以 mAP50-95 回填（Ultralytics 8.4.226 box fitness 权重 [0,0,0,1]；stopper.best_fitness=0.60694==epoch5 mAP50-95、best_epoch=5 佐证）。脚本回调已修复，未来重跑不会再出现。")
    md.append("")
    md.append("## 3. A3 43 图数值评测（post-hoc dev，非盲测；A3 未用于训练）")
    md.append("")
    md.append(f"- 权重：`{ev['weights']}`（sha={str(ev.get('weights_sha256'))[:16]}…）；预测：imgsz={ev['predict_args']['imgsz']}、conf_predict={ev['predict_args']['conf_predict']}、iou={ev['predict_args']['iou']}、max_det={ev['predict_args']['max_det']}、CPU threads≤8；预测 wall={ev['prediction_wall_seconds']}s。")
    md.append("- 口径：TP=sum min(gt,pred)；FN=sum max(gt-pred,0)；FP=sum max(pred-gt,0)；anyhit=gt>0 且 pred≥1 的图数/8；零热源 FP 图/框=gt=0 且 pred≥1 的图/框（共35张零热源图）；目标：TP≥5/10 且零热源FP图≤1/35。")
    md.append("- 无泄漏/未用 A3 训练：r744 `prepare.json` 的 leak_check 显示 A3 43 图与训练池（v13 train 8346 + v3 train 13253 = 21599 图）basename 重叠 0、SHA256 重叠 0、dHash≤8 确认同场景 0，与 v13/v3 全 splits 的 basename 重叠也为 0；本次仅用 `A_heat_core/data.yaml`（train=540）训练。")
    md.append("")
    md.append(_md_sweep(ev["conf_sweep"]))
    md.append("")
    md.append(f"- 达标 conf：{ev['meets_target_confs']}；best_f1_conf={ev['best_f1_conf']} (F1={ev['best_f1_value']:.3f})；best_tp_clean_conf={ev['best_tp_clean_conf']} (TP={ev['best_tp_clean_value']})。")
    md.append("")
    md.append("### 3.1 8 张 A3 正图逐图（gt 热源数 / 最大置信度 / 各 conf 预测框数）")
    md.append("")
    md.append("| 图 | gt热源 | max_conf | pred@0.10 | pred@0.15 | pred@0.20 | pred@0.25 | pred@0.30 | pred@0.40 | pred@0.50 | top scores |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for im in ev["per_image"]:
        if im["gt_heat"] <= 0:
            continue
        pc = im["pred_counts_by_conf"]
        md.append(
            f"| {im['contact_index']} | {im['gt_heat']} | {im['max_conf']:.4f} | {pc.get('0.1', pc.get('0.10', 0))} | {pc.get('0.15')} | {pc.get('0.2', pc.get('0.20', 0))} | {pc.get('0.25')} | {pc.get('0.3', pc.get('0.30', 0))} | {pc.get('0.4', pc.get('0.40', 0))} | {pc.get('0.5', pc.get('0.50', 0))} | {im['scores'][:6]} |"
        )
    md.append("")
    md.append("### 3.2 零热源 FP 明细（各 conf 触发 FP 的图；来自 gt=0 的 35 张）")
    md.append("")
    md.append("| conf | 零热源FP图数/35 | 零热源FP框数 | 触发图 contact |")
    md.append("|---:|---:|---:|---|")
    for m in ev["conf_sweep"]:
        md.append(f"| {m['conf']:.2f} | {m['zero_heat_fp_images']} | {m['zero_heat_fp_boxes']} | {', '.join(m['zero_heat_fp_contacts']) or '-'} |")
    md.append("")
    md.append("### 3.3 8 张正图里各 conf 命中的 contact")
    md.append("")
    md.append("| conf | 命中正图 | 未命中正图 |")
    md.append("|---:|---|---|")
    for m in ev["conf_sweep"]:
        hit = set(m["positive_hit_contacts"])
        pos_all = [x["contact_index"] for x in ev["per_image"] if x["gt_heat"] > 0]
        md.append(f"| {m['conf']:.2f} | {', '.join(m['positive_hit_contacts']) or '-'} | {', '.join([c for c in pos_all if c not in hit]) or '-'} |")
    md.append("")
    if low_sweep:
        md.append("### 3.4 补充：低于规定 sweep 的低阈值诊断（post-hoc，**非目标 sweep、非验收口径**）")
        md.append("")
        md.append("目的：检查“是不是只是阈值太高”。conf=0.01~0.09 为规定 sweep 之外的事后补充，不改变达标判定。")
        md.append("")
        md.append("| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 零热源FP图/35 | 零热源FP框 | 命中正图 | 零热源FP图 |")
        md.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
        for m in low_sweep:
            md.append(
                f"| {m['conf']:.3f} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
                f"{m['anyhit_positives']}/8 | {m['zero_heat_fp_images']}/35 | {m['zero_heat_fp_boxes']} | {', '.join(m['positive_hit_contacts']) or '-'} | {', '.join(m['zero_heat_fp_contacts']) or '-'} |"
            )
        md.append("")
        md.append(f"- 低阈值结论：conf 0.01 时 TP={low_sweep[0]['tp']}/10 但 FP={low_sweep[0]['fp']}、零热源FP图 {low_sweep[0]['zero_heat_fp_images']}/35（严重误报）；提高阈值到零FP可接受时 TP 已降为 {low_clean_tp}；满足零热源FP图≤1 的低阈值 conf 中最高 TP={low_clean_tp} < 5 → 无可行工作点。")
        md.append("")
    md.append("## 4. Kimi AI 弱框对象级诊断（IoU≥0.5；**AI 估算弱标签，非人工 GT/验收**）")
    md.append("")
    md.append(f"- 来源：`{kimi['source_json']}`（reviewer={kimi.get('reviewer')}）；10 个弱框分布在 8 张 A3 正图（#06,#08,#10,#33,#34,#35,#39,#43；#43 有 3 框）；35 张零热源图无 Kimi 框，零热源 FP 由 §3 计数指标覆盖。")
    md.append("- 匹配：对每个 conf，取原始 conf=0.01 预测中 score≥conf 的框，按 score 降序贪心一对一匹配，IoU≥0.5 记 TP；未匹配 pred=FP，未匹配弱框=FN。")
    md.append("")
    md.append(_md_kimi_sweep(kimi["conf_sweep"]))
    md.append("")
    md.append(f"- best_f1: conf={kimi['best_f1']['conf']:.2f}, TP={kimi['best_f1']['tp']}, FP={kimi['best_f1']['fp']}, FN={kimi['best_f1']['fn']}, F1={kimi['best_f1']['f1']:.3f}；best_tp_then_low_fp: conf={kimi['best_tp_then_low_fp']['conf']:.2f}, TP={kimi['best_tp_then_low_fp']['tp']}, FP={kimi['best_tp_then_low_fp']['fp']}, FN={kimi['best_tp_then_low_fp']['fn']}。")
    bf = kimi["best_f1"]["conf"]
    bs = next(m for m in kimi["conf_sweep"] if m["conf"] == bf)
    md.append("")
    klow = low.get("kimi_weak_bbox_low_conf") or []
    if klow:
        md.append("- 低阈值补充（**低于规定 sweep 的 post-hoc**）：" + "；".join(
            f"conf {m['conf']:.2f}: TP {m['tp']}/10, FP {m['fp']}, FN {m['fn']}, anyhit {m['anyhit_images']}/8, meanIoU {m['mean_matched_iou']:.3f}" for m in klow
        ) + "。")
        k02 = next((m for m in klow if m["conf"] == 0.02), None)
        if k02:
            with_pred = [im for im in k02.get("per_image", []) if im.get("pred_boxes_at_conf", 0) > 0]
            if with_pred:
                im = with_pred[0]
                md.append(
                    f"- 低阈值下仅 {len(with_pred)} 张正图出现预测：{im['contact_index']} 的 pred score={im['pred_scores_top'][0] if im['pred_scores_top'] else 'n/a'}，"
                    f"与 Kimi 弱框最佳 IoU={max(im['best_iou_per_weak_gt']) if im['best_iou_per_weak_gt'] else 0.0:.4f}（<0.5，按规则记 FP）；其余正图在 conf 0.02 仍无框 → 即使降阈值对象级也无命中。"
                )
        md.append("")
    md.append(f"### 4.1 best_f1 conf={bf:.2f} 逐图对象匹配（AI 弱 GT）")
    md.append("")
    md.append("| 图 | 弱框数 | pred框数 | TP | FP | FN | 命中对(score→IoU, gt#) | 各弱框最佳IoU | pred top scores |")
    md.append("|---|---:|---:|---:|---:|---:|---|---|---|")
    for im in bs["per_image"]:
        pairs = "; ".join(f"{p['score']:.3f}→{p['iou']:.3f} (gt{p['gt_index'] + 1})" for p in im["matched"]) or "-"
        md.append(
            f"| {im['contact_index']} | {im['kimi_weak_boxes']} | {im['pred_boxes_at_conf']} | {im['tp']} | {im['fp']} | {im['fn']} | {pairs} | {im['best_iou_per_weak_gt']} | {im['pred_scores_top'][:5]} |"
        )
    md.append("")
    md.append("## 5. 结论、限制与交付文件")
    md.append("")
    md.append(f"- **verdict = `{verdict}`**：{'；'.join(reasons)}。")
    md.append("- 限制与解读：(1) A3 为 post-hoc dev、count-level 无 bbox GT，非盲测验收；(2) 内部 val 用于选模、与训练同源（v13），非最终指标——本次内部 val mAP50 升至 0.846 但 A3 规定 sweep 全部零预测，说明该模型在 A3 数值图域上不迁移/过拟合内部 val 域（A3 最大置信度仅 0.0347，低于 0.10）；(3) Kimi 弱框为 AI 估算、仅覆盖 8 张正图；(4) 小样本单配置 CPU pilot，6/6 epochs 已完成（wall≈595s），无时间截断；(5) 低阈值补充仅为事后诊断，不改变负结论；(6) 未改 default/blind/CSV/threshold，未 commit/push。")
    md.append("- 交付文件：")
    for k, v in payload["files"].items():
        if v:
            md.append(f"  - {k}: `{v}`")
    md.append("")
    md_text = "\n".join(md)
    write_json(REPORT_JSON, payload)
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text(md_text, encoding="utf-8")
    log(f"r747 report -> {REPORT_JSON} / {REPORT_MD}; verdict={verdict}")
    return payload


# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="r747 heat-specialist pilot2 (single-process yolo11n config A retry)")
    p.add_argument("--stage", choices=["train", "eval", "report", "all"], default="train")
    p.add_argument("--config", default="A", choices=["A", "a"])
    p.add_argument("--epochs", type=int, default=6)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--threads", type=int, default=8, help="torch/OMP CPU threads; must be <=8")
    p.add_argument("--optimizer", default="AdamW", help="explicit optimizer; auto is rejected")
    p.add_argument("--lr0", type=float, default=0.001)
    p.add_argument("--lrf", type=float, default=0.01)
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--warmup-epochs", dest="warmup_epochs", type=float, default=1.0)
    p.add_argument("--close-mosaic", dest="close_mosaic", type=int, default=2)
    p.add_argument("--iou", type=float, default=0.7)
    p.add_argument("--max-det", dest="max_det", type=int, default=300)
    p.add_argument("--max-train-seconds", dest="max_train_seconds", type=float, default=DEFAULT_MAX_TRAIN_SECONDS)
    p.add_argument("--run-name", dest="run_name", default=None)
    p.add_argument("--init-weights", dest="init_weights", default=None)
    p.add_argument("--weights", default=None, help="eval weights override (default: r747 best copy)")
    p.add_argument("--log-path", dest="log_path", default=None, help="optional console log path recorded in train JSON")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.stage == "train":
        train_stage(args)
    elif args.stage == "eval":
        eval_stage(args)
    elif args.stage == "report":
        report_stage(args)
    elif args.stage == "all":
        train_stage(args)
        eval_stage(args)
        report_stage(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
