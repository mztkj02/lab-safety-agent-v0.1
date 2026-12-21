#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fusion_eval_r816.py -- pilot15 container AP50 evaluation for the local
multi-source fusion runtime (``src/bbox_fusion.py``).

The script

1. loads the existing pilot15 prediction files into the canonical
   ``source -> sample -> [{"xyxy", "conf", "label"}]`` shape.  The source list
   is driven by ``configs/fusion_sources.json``: every enabled, non-excluded
   source with a ``preds_path`` is loaded (r836: deepseek_vlm, owlv2, vlm_v3,
   kimi_vlm), plus the legacy r816 ``SOURCE_FILES`` so the no-Kimi anchors and
   the disabled exploration sources (coco_yolo_ens, grounding_dino,
   yolo_world) stay reproducible;
2. reproduces the r813 anchors (single sources + the .7229 / .7246 / .7411
   VLM+YOLO recipes) with the runtime to prove the implementation matches the
   earlier reference code;
3. optionally searches for the best self-trained-excluded recipe on pilot15
   (base pair grid -> greedy auxiliary addition -> coordinate descent over
   weights, per-source conf_thr, iou_thr, conf_type, count_norm).  The search
   is the historic r816 no-Kimi search (base pair = VLM+YOLO); the r836
   Kimi-inclusive search lives in
   ``reports/fusion/resident_optimizer/fusion/results_kimi_r836/``;
4. evaluates the *config default* through ``fuse_sources`` and checks that it
   reproduces the number recorded in ``configs/fusion_sources.json``
   (r836: .8451, TP 63/71, 252 boxes, in-sample exploratory).

Run:  python scripts/fusion_eval_r816.py
      python scripts/fusion_eval_r816.py --out <path> --top 40

The GT is the user-confirmed pilot15 bbox GT (71 container boxes / 15 images).
All numbers are exploratory: the search runs in-sample on the same 15 images.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import bbox_fusion as bf  # noqa: E402


GT_PATH = ROOT / "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json"
OUT_DEFAULT = ROOT / "reports/fusion/resident_optimizer/fusion/runtime_r816_results.json"
OPENVOCAB = ROOT / "reports/fusion/resident_optimizer/openvocab/preds"
VISION_ZOO = ROOT / "reports/fusion/resident_optimizer/vision_zoo/openvocab/preds"
YOLO_RESCUE = ROOT / "reports/fusion/resident_optimizer/yolo_rescue/preds"
VLM_PILOT = ROOT / "reports/fusion/vlm_bbox_pilot15_r798"
SPECIAL = ROOT / "reports/fusion/resident_optimizer/special_model/preds"

V = "deepseek_vlm"
Y = "coco_yolo_ens"
G = "grounding_dino"
O = "owlv2"
W = "yolo_world"
C = "ctg2_yolo11s"

# Legacy r816 name -> cached pilot15 predictions.  ``any_label`` maps
# open-vocabulary classes (bottle/cup/...) to the class-agnostic ``container``
# label.  Kept as a fallback for anchors + disabled exploration sources; the
# authoritative, live list is :func:`load_source_files`, which reads
# ``configs/fusion_sources.json`` (enabled sources + their ``preds_path``).
SOURCE_FILES: dict[str, dict[str, Any]] = {
    V: {"path": VLM_PILOT / "ensemble_boxes_pilot15.json", "any_label": False},
    Y: {"path": YOLO_RESCUE / "ens_top5_WBF_max_iou50.json", "any_label": False},
    G: {"path": OPENVOCAB / "gdino_tiny_short_800.json", "any_label": False},
    O: {"path": OPENVOCAB / "owlv2_base_default.json", "any_label": False},
    W: {"path": VISION_ZOO / "world_l__P_coco__full640.json", "any_label": True},
    C: {"path": SPECIAL / "ft_ep5_640.json", "any_label": False},
}

# Exploratory single-source pilot15 container AP50 (all boxes, no conf cut).
EXPECTED_SINGLES = {
    V: {"ap50": 0.6923, "tp": 53, "preds": 94},
    Y: {"ap50": 0.5665, "tp": 58, "preds": 981},
    G: {"ap50": 0.5334, "tp": 60},
    O: {"ap50": 0.4761, "tp": 58},
    W: {"ap50": 0.5340, "tp": 55, "preds": 1110},
    C: {"ap50": 0.1531, "tp": 46},
    # r836 Kimi-inclusive config sources (pilot15 singles, exploratory).
    "vlm_v3": {"ap50": 0.6480, "tp": 48, "preds": 69},
    "kimi_vlm": {"ap50": 0.6497, "tp": 57, "preds": 164},
}

# r813 reference anchors (results_r813_test/rows_pilot15_r813.json).
ANCHORS: list[dict[str, Any]] = [
    {
        "id": "union_vlm_yolo_w03",
        "recipe": {"names": [V, Y], "weights": {V: 1.0, Y: 0.3}, "method": "union_nms", "iou_thr": 0.5},
        "expected": {"ap50": 0.7229, "tp": 61, "preds": 942},
    },
    {
        "id": "wbf_avg_vlm_yolo_w05",
        "recipe": {
            "names": [V, Y], "weights": {V: 1.0, Y: 0.5}, "method": "wbf",
            "iou_thr": 0.55, "conf_type": "avg", "count_norm": True,
        },
        "expected": {"ap50": 0.7411, "tp": 61, "preds": 980},
    },
    {
        "id": "wbf_max_vlm_yolo_w07_iou60",
        "recipe": {
            "names": [V, Y], "weights": {V: 1.0, Y: 0.7}, "method": "wbf",
            "iou_thr": 0.6, "conf_type": "max", "count_norm": True,
        },
        "expected": {"ap50": 0.7229, "tp": 60, "preds": 995},
    },
    {
        "id": "wbf_max_vlm_yolo_w07_iou55",
        "recipe": {
            "names": [V, Y], "weights": {V: 1.0, Y: 0.7}, "method": "wbf",
            "iou_thr": 0.55, "conf_type": "max", "count_norm": True,
        },
        "expected": {"ap50": 0.7272, "tp": 60, "preds": 980},
    },
    {
        "id": "union_vlm_yolo_w07_iou55",
        "recipe": {"names": [V, Y], "weights": {V: 1.0, Y: 0.7}, "method": "union_nms", "iou_thr": 0.55},
        "expected": {"ap50": 0.7246, "tp": 61},
    },
]

AUX_NAMES = [G, O, W]
SELF_TRAINED = [C]


# --------------------------------------------------------------------- data I/O
def load_gt() -> tuple[dict[str, list[list[float]]], list[str]]:
    raw = json.loads(GT_PATH.read_text(encoding="utf-8-sig"))
    order = [str(it["sample_id"]) for it in raw["items"]]
    gt: dict[str, list[list[float]]] = {}
    for it in raw["items"]:
        gt[str(it["sample_id"])] = [
            [float(v) for v in b["xyxy"]] for b in it.get("boxes", []) if b.get("label") == "container"
        ]
    return gt, order


def load_pred_file(path: Path, any_label: bool = False) -> dict[str, list[dict[str, Any]]]:
    """Adapt one cached prediction JSON to runtime canonical shape."""
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    items = raw.get("items") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        items = raw.get("images", []) if isinstance(raw, dict) else []
    out: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        sid = str(it.get("sample_id") or it.get("id") or "")
        boxes: list[dict[str, Any]] = []
        for b in it.get("boxes", []) or []:
            if isinstance(b, (list, tuple)):
                if len(b) < 5:
                    continue
                label = str(b[5]) if len(b) > 5 else "container"
                if (not any_label) and label != "container":
                    continue
                box = {"xyxy": [float(v) for v in b[:4]], "conf": float(b[4]), "label": "container"}
            elif isinstance(b, Mapping):
                label = str(b.get("label", "container"))
                if (not any_label) and label != "container":
                    continue
                xy = b.get("xyxy", b.get("bbox"))
                if not isinstance(xy, (list, tuple)) or len(xy) < 4:
                    continue
                conf = b.get("conf", b.get("confidence", b.get("score", 0.0)))
                box = {"xyxy": [float(v) for v in xy[:4]], "conf": float(conf), "label": "container"}
            else:
                continue
            boxes.append(box)
        out[sid] = boxes
    return out


def load_source_files() -> dict[str, dict[str, Any]]:
    """``name -> {path, any_label}`` for the enabled config sources.

    Reads ``configs/fusion_sources.json`` (``bf.load_config``) and returns
    every source with ``enabled=true``, ``excluded=false`` and an existing
    ``preds_path`` (relative paths are resolved against the repo root), in
    config order.  The legacy r816 ``SOURCE_FILES`` are kept as a fallback so
    the historic VLM+YOLO anchors and the disabled exploration sources remain
    loadable.  A config entry overrides the legacy entry of the same name.
    """
    out: dict[str, dict[str, Any]] = dict(SOURCE_FILES)
    cfg = bf.load_config()
    for src in cfg.get("sources", []):
        if not isinstance(src, Mapping):
            continue
        if src.get("enabled") is False or src.get("excluded"):
            continue
        name = str(src.get("name") or "").strip()
        raw_path = src.get("preds_path")
        if not name or not raw_path:
            continue
        path = Path(str(raw_path))
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            continue
        label_filter = src.get("label_filter")
        out[name] = {
            "path": path,
            "any_label": bool(src.get("accept_any_label") is True or label_filter in ("any", "*")),
        }
    return out


def load_predictions(names: Iterable[str] | None = None) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Load cached predictions, driven by the live config (r836 included).

    With ``names=None`` every source from :func:`load_source_files` is loaded
    (legacy r816 sources + every enabled config source with a ``preds_path``,
    i.e. r836 adds ``vlm_v3`` and ``kimi_vlm``).  Disabled/excluded config
    sources are not loaded for the default call; pass explicit ``names`` to
    force-load a legacy source for exploration.
    """
    files = load_source_files()
    names = list(names) if names is not None else list(files)
    out: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for name in names:
        spec = files[name]
        out[name] = load_pred_file(Path(spec["path"]), any_label=bool(spec.get("any_label")))
    return out


def recount(preds: Mapping[str, Sequence[Mapping[str, Any]]]) -> int:
    return sum(len(v) for v in preds.values())


# ------------------------------------------------------------------- evaluation
def eval_recipe(preds: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]], gt, order, recipe, stage: str = "search"):
    names = [str(n) for n in recipe["names"]]
    weights = {n: float(recipe.get("weights", {}).get(n, 1.0)) for n in names}
    conf_thrs = {n: float((recipe.get("conf_thrs") or {}).get(n, 0.0)) for n in names}
    source_params = {n: {"weight": weights[n], "conf_thr": conf_thrs[n]} for n in names}
    srcs = {n: preds[n] for n in names}
    t0 = time.perf_counter()
    method = str(recipe.get("method", "wbf"))
    if method == "union_nms":
        fused = bf.fuse_union_nms(
            srcs, iou_thr=float(recipe["iou_thr"]), source_params=source_params,
            label="container", sample_order=order,
        )
    else:
        fused = bf.fuse_wbf(
            srcs, iou_thr=float(recipe["iou_thr"]),
            conf_type=str(recipe.get("conf_type", "avg")),
            count_norm=bool(recipe.get("count_norm", True)),
            source_params=source_params, label="container", sample_order=order,
        )
    metrics = bf.compute_ap50(fused, gt, order)
    row = {
        "stage": stage,
        "combo": "+".join(names),
        "sources": names,
        "method": method,
        "iou_thr": float(recipe["iou_thr"]),
        "conf_type": recipe.get("conf_type") if method == "wbf" else None,
        "count_norm": bool(recipe.get("count_norm", True)) if method == "wbf" else None,
        "weights": weights,
        "conf_thrs": {n: c for n, c in conf_thrs.items() if c > 0.0},
        **metrics,
    }
    row["_eval_s"] = round(time.perf_counter() - t0, 4)
    row["_recipe"] = {
        "names": names,
        "weights": weights,
        "conf_thrs": conf_thrs,
        "method": method,
        "iou_thr": float(recipe["iou_thr"]),
        "conf_type": recipe.get("conf_type", "avg"),
        "count_norm": bool(recipe.get("count_norm", True)),
    }
    return row


def row_recipe(row: Mapping[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(row["_recipe"])


def strip_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if not str(k).startswith("_")}


# ----------------------------------------------------------------------- search
def base_grid(preds, gt, order, log=print) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Pair grid: VLM (fixed 1.0) + YOLO ensemble, both methods, weight/iou/conf_type/count_norm."""
    rows: list[dict[str, Any]] = []
    for wy in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2):
        for iou in (0.45, 0.5, 0.55, 0.6, 0.65):
            rows.append(
                eval_recipe(
                    preds, gt, order,
                    {"names": [V, Y], "weights": {V: 1.0, Y: wy}, "method": "union_nms", "iou_thr": iou},
                    stage="base_union",
                )
            )
            for ct in ("max", "avg"):
                for cn in (True, False):
                    rows.append(
                        eval_recipe(
                            preds, gt, order,
                            {
                                "names": [V, Y], "weights": {V: 1.0, Y: wy}, "method": "wbf",
                                "iou_thr": iou, "conf_type": ct, "count_norm": cn,
                            },
                            stage="base_wbf",
                        )
                    )
    rows.sort(key=lambda r: (-r["ap50"], r["preds"]))
    best = rows[0]
    log(
        f"[base] {len(rows)} recipes; best AP50={best['ap50']:.4f} TP={best['tp']} "
        f"({best['method']} iou={best['iou_thr']} conf_type={best.get('conf_type')} "
        f"count_norm={best.get('count_norm')} weights={best['weights']})"
    )
    return rows, best


GREEDY_WEIGHTS = (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0)
GREEDY_CONF = (0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5)


def greedy_add(preds, gt, order, base: Mapping[str, Any], log=print) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Forward-add one auxiliary source at a time (weight x conf_thr grid)."""
    cur_recipe = row_recipe(base)
    cur = eval_recipe(preds, gt, order, cur_recipe, stage="greedy_start")
    stages: list[dict[str, Any]] = []
    for stage in range(len(AUX_NAMES)):
        remaining = [a for a in AUX_NAMES if a not in cur_recipe["names"]]
        if not remaining:
            break
        cands: list[dict[str, Any]] = []
        for aux in remaining:
            for w in GREEDY_WEIGHTS:
                for ct in GREEDY_CONF:
                    r = copy.deepcopy(cur_recipe)
                    r["names"] = list(cur_recipe["names"]) + [aux]
                    r["weights"][aux] = w
                    r.setdefault("conf_thrs", {})[aux] = ct
                    cands.append(eval_recipe(preds, gt, order, r, stage=f"greedy_add_{aux}"))
        cands.sort(key=lambda r: (-r["ap50"], r["preds"]))
        top = cands[0]
        accepted = top["ap50"] > cur["ap50"] + 1e-4
        top_names = top["_recipe"]["names"]
        top_aux = top_names[-1]
        log(
            f"[greedy {stage}] best add {top_aux} w={top['_recipe']['weights'][top_aux]} "
            f"conf_thr={top['_recipe']['conf_thrs'].get(top_aux, 0.0)} -> AP50={top['ap50']:.4f} "
            f"TP={top['tp']} preds={top['preds']} accepted={accepted}"
        )
        stages.append(
            {
                "stage": stage,
                "evaluated": len(cands),
                "best": strip_row(top),
                "accepted": accepted,
                "kept_before": strip_row(cur),
            }
        )
        if accepted:
            cur_recipe = row_recipe(top)
            cur = top
        else:
            break
    return cur, stages


COORD_WEIGHTS = (0.1, 0.2, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5)
COORD_IOUS = (0.4, 0.42, 0.43, 0.44, 0.45, 0.46, 0.47, 0.48, 0.5)
COORD_CONF = (
    0.1, 0.12, 0.14, 0.15, 0.16, 0.17, 0.18, 0.19, 0.2, 0.21, 0.22, 0.24, 0.26, 0.28,
    0.3, 0.32, 0.33, 0.34, 0.35, 0.36, 0.37, 0.38, 0.4, 0.42, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7,
)


def coordinate_descent(preds, gt, order, start: Mapping[str, Any], max_passes: int = 8, log=print):
    """Deterministic coordinate descent: weights -> iou -> conf_type/count_norm
    -> per-aux conf_thr -> try adding YOLO-World."""
    cur = eval_recipe(preds, gt, order, row_recipe(start), stage="coord_start")
    history: list[dict[str, Any]] = []
    evals = 0
    for it in range(max_passes):
        changed = False
        # 1) weights for every source except the anchored VLM (weight fixed 1.0)
        for s in [n for n in cur["_recipe"]["names"] if n != V]:
            for w in COORD_WEIGHTS:
                r = row_recipe(cur)
                r["weights"][s] = w
                cand = eval_recipe(preds, gt, order, r, stage="coord_weight")
                evals += 1
                if cand["ap50"] > cur["ap50"] + 1e-9:
                    cur = cand
                    changed = True
        # 2) global iou
        for iou in COORD_IOUS:
            r = row_recipe(cur)
            r["iou_thr"] = iou
            cand = eval_recipe(preds, gt, order, r, stage="coord_iou")
            evals += 1
            if cand["ap50"] > cur["ap50"] + 1e-9:
                cur = cand
                changed = True
        # 3) confidence aggregation + count normalisation
        for ct in ("avg", "max"):
            for cn in (True, False):
                r = row_recipe(cur)
                r["conf_type"] = ct
                r["count_norm"] = cn
                cand = eval_recipe(preds, gt, order, r, stage="coord_conf_type")
                evals += 1
                if cand["ap50"] > cur["ap50"] + 1e-9:
                    cur = cand
                    changed = True
        # 4) per-source confidence thresholds for auxiliary sources
        for s in [n for n in cur["_recipe"]["names"] if n not in (V, Y)]:
            for c in COORD_CONF:
                r = row_recipe(cur)
                r["conf_thrs"][s] = c
                cand = eval_recipe(preds, gt, order, r, stage="coord_conf_thr")
                evals += 1
                if cand["ap50"] > cur["ap50"] + 1e-9:
                    cur = cand
                    changed = True
        # 5) optionally add YOLO-World at the tail
        if W not in cur["_recipe"]["names"]:
            for ww in (0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5):
                for cw in (0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7):
                    r = row_recipe(cur)
                    r["names"] = list(r["names"]) + [W]
                    r["weights"][W] = ww
                    r["conf_thrs"][W] = cw
                    cand = eval_recipe(preds, gt, order, r, stage="coord_add_yolo_world")
                    evals += 1
                    if cand["ap50"] > cur["ap50"] + 1e-9:
                        cur = cand
                        changed = True
        history.append(
            {
                "pass": it,
                "changed": changed,
                "evals_so_far": evals,
                "ap50": cur["ap50"],
                "tp": cur["tp"],
                "preds": cur["preds"],
                "best": strip_row(cur),
            }
        )
        log(
            f"[coord {it}] ap50={cur['ap50']:.4f} tp={cur['tp']} preds={cur['preds']} "
            f"weights={cur['weights']} conf_thrs={cur['conf_thrs']} iou={cur['iou_thr']} "
            f"ct={cur.get('conf_type')} cn={cur.get('count_norm')} changed={changed}"
        )
        if not changed:
            break
    return cur, history, evals


# ------------------------------------------------------------------------- main
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="pilot15 no-Kimi fusion runtime evaluation (r816)")
    ap.add_argument("--out", default=str(OUT_DEFAULT), help="results JSON output path")
    ap.add_argument("--top", type=int, default=40, help="how many top rows to retain")
    ap.add_argument("--skip-search", action="store_true", help="only verify singles/anchors/config default")
    ap.add_argument("--no-search", action="store_true", help="alias of --skip-search")
    args = ap.parse_args(argv)
    skip_search = bool(args.skip_search or args.no_search)

    t_start = time.time()
    gt, order = load_gt()
    source_files = load_source_files()
    preds = load_predictions()
    print(f"[data] pilot15: {len(order)} images / {sum(len(v) for v in gt.values())} container GT boxes")
    for name in source_files:
        print(f"       {name:<16} boxes={recount(preds[name]):>5}  ({source_files[name]['path'].relative_to(ROOT)})")
    print("       enabled config sources loaded (r836: includes vlm_v3 + kimi_vlm); "
          "self-trained ctg2_yolo11s excluded from search & default")

    # ---- 1) singles -------------------------------------------------------
    singles: list[dict[str, Any]] = []
    singles_ok = True
    for name in source_files:
        m = bf.compute_ap50(preds[name], gt, order)
        exp = EXPECTED_SINGLES.get(name, {})
        ok = abs(m["ap50"] - exp.get("ap50", m["ap50"])) <= 0.00011
        if "tp" in exp:
            ok = ok and m["tp"] == exp["tp"]
        if "preds" in exp:
            ok = ok and m["preds"] == exp["preds"]
        singles_ok = singles_ok and ok
        singles.append({"source": name, "expected": exp, "ok": ok, **m})
        print(f"[single] {name:<16} AP50={m['ap50']:.4f} TP={m['tp']}/{m['gt']} preds={m['preds']} ok={ok}")

    # ---- 2) anchors -------------------------------------------------------
    anchors_out: list[dict[str, Any]] = []
    anchors_ok = True
    for anc in ANCHORS:
        row = eval_recipe(preds, gt, order, dict(anc["recipe"]), stage="anchor")
        exp = anc["expected"]
        ok = abs(row["ap50"] - exp["ap50"]) <= 0.00011
        if "tp" in exp:
            ok = ok and row["tp"] == exp["tp"]
        if "preds" in exp:
            ok = ok and row["preds"] == exp["preds"]
        anchors_ok = anchors_ok and ok
        anchors_out.append(
            {
                "id": anc["id"],
                "expected": exp,
                "measured": {"ap50": row["ap50"], "tp": row["tp"], "preds": row["preds"]},
                "ok": ok,
                "recipe": anc["recipe"],
            }
        )
        print(
            f"[anchor] {anc['id']:<28} AP50={row['ap50']:.4f} (exp {exp['ap50']:.4f}) "
            f"TP={row['tp']} preds={row['preds']} ok={ok}"
        )

    result: dict[str, Any] = {
        "schema": "fusion-runtime-r816-results-v1",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "suite": "pilot15",
        "gt_path": str(GT_PATH.relative_to(ROOT)).replace("\\", "/"),
        "n_images": len(order),
        "n_gt": sum(len(v) for v in gt.values()),
        "kimi_excluded": True,
        "self_trained_excluded": True,
        "env": {
            "python": sys.version.split()[0],
            "runtime": "src/bbox_fusion.py",
            "runtime_third_party_deps": [],
        },
        "sources": {
            n: {
                "predictions": str(Path(source_files[n]["path"]).relative_to(ROOT)).replace("\\", "/"),
                "n_boxes": recount(preds[n]),
                "any_label": bool(source_files[n].get("any_label")),
                "used_in_search": n not in SELF_TRAINED,
            }
            for n in source_files
        },
        "singles": singles,
        "anchors": anchors_out,
        "verification": {
            "singles_ok": singles_ok,
            "anchors_ok": anchors_ok,
            "all_ok": bool(singles_ok and anchors_ok),
        },
    }

    # ---- 3) config default through fuse_sources ---------------------------
    cfg = bf.load_config()
    specs = bf.load_sources()
    enabled = [s["name"] for s in bf.active_sources() if s["name"] in preds]
    t0 = time.perf_counter()
    cfg_pred = bf.fuse_sources(
        preds,
        specs=specs,
        config_path=bf.DEFAULT_CONFIG_PATH,
        sample_order=order,
    )
    cfg_metrics = bf.compute_ap50(cfg_pred, gt, order)
    expected_cfg = (cfg.get("exploratory_pilot15") or {}).get("config_default") or {}
    cfg_default = {
        "sources": enabled,
        "method": cfg["defaults"].get("method"),
        "iou_thr": cfg["defaults"].get("iou_thr"),
        "conf_type": cfg["defaults"].get("conf_type"),
        "count_norm": cfg["defaults"].get("count_norm"),
        "weights": {s["name"]: s.get("weight") for s in specs if s["name"] in enabled},
        "conf_thrs": {s["name"]: s.get("conf_thr") for s in specs if s["name"] in enabled and (s.get("conf_thr") or 0) > 0},
        "expected_ap50": (cfg.get("exploratory_pilot15") or {}).get("config_default_ap50"),
        "expected_tp": expected_cfg.get("tp"),
        "expected_preds": expected_cfg.get("preds"),
        **cfg_metrics,
        "eval_s": round(time.perf_counter() - t0, 4),
    }
    cfg_default["ok"] = (
        (
            cfg_default["expected_ap50"] is None
            or abs(cfg_metrics["ap50"] - float(cfg_default["expected_ap50"])) <= 0.00011
        )
        and (cfg_default["expected_tp"] is None or cfg_metrics["tp"] == int(cfg_default["expected_tp"]))
        and (cfg_default["expected_preds"] is None or cfg_metrics["preds"] == int(cfg_default["expected_preds"]))
    )
    result["config_default"] = cfg_default
    print(
        f"[config] enabled={enabled} AP50={cfg_metrics['ap50']:.4f} TP={cfg_metrics['tp']} "
        f"preds={cfg_metrics['preds']} (expected AP50={cfg_default['expected_ap50']} "
        f"TP={cfg_default['expected_tp']} preds={cfg_default['expected_preds']}) ok={cfg_default['ok']}"
    )

    # ---- 4) search --------------------------------------------------------
    if not skip_search:
        base_rows, best_base = base_grid(preds, gt, order)
        cur, greedy_stages = greedy_add(preds, gt, order, best_base)
        cur, coord_history, coord_evals = coordinate_descent(preds, gt, order, cur)
        best = cur
        # Top rows: base grid + coordinate best.
        top_rows = sorted(base_rows, key=lambda r: (-r["ap50"], r["preds"]))[: args.top]
        if all(r["ap50"] < best["ap50"] or r["combo"] != best["combo"] for r in top_rows):
            top_rows = [best] + top_rows[: max(0, args.top - 1)]
        result["search"] = {
            "base_grid": {
                "n": len(base_rows),
                "best": strip_row(best_base),
                "top": [strip_row(r) for r in top_rows[: args.top]],
            },
            "greedy_stages": greedy_stages,
            "coordinate_descent": {"passes": coord_history, "evaluated": coord_evals},
            "best": strip_row(best),
            "best_recipe": row_recipe(best),
            "total_evals": len(base_rows) + sum(s["evaluated"] for s in greedy_stages) + coord_evals,
        }
        print(
            f"[BEST] AP50={best['ap50']:.4f} TP={best['tp']}/{best['gt']} preds={best['preds']} "
            f"FP={best['fp']} recall={best['recall']} precision={best['precision_at_full']}"
        )
        print(f"[BEST] recipe: {json.dumps(row_recipe(best), ensure_ascii=False)}")
        # verify the best recipe is expressible through fuse_sources with explicit specs
    else:
        print("[search] skipped")

    result["elapsed_s"] = round(time.time() - t_start, 1)

    # ---- 5) write results --------------------------------------------------
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[out] {out_path}")

    verify_ok = bool(singles_ok and anchors_ok and cfg_default["ok"])
    print(f"[verify] singles_ok={singles_ok} anchors_ok={anchors_ok} config_default_ok={cfg_default['ok']} total_ok={verify_ok}")
    return 0 if verify_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
