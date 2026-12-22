#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local multi-source bounding-box fusion runtime (standard library only).

This module is deliberately free of torch / ultralytics / numpy so that the
fusion layer can run in a minimal CPU environment (tests, GUI sidecar, the
streaming loop).  Model inference is somebody else's job: callers pass
already-decoded boxes in the canonical shape::

    predictions = {
        "deepseek_vlm": {
            "sample_001": [
                {"xyxy": [x1, y1, x2, y2], "conf": 0.91, "label": "container"},
                ...
            ],
            ...
        },
        "coco_yolo_ens": {...},
    }

Two fusion methods are implemented:

* :func:`fuse_union_nms` -- pool every source's boxes, score each box as
  ``conf * source_weight``, then greedy class-agnostic NMS.
* :func:`fuse_wbf` -- Weighted Boxes Fusion.  Boxes are visited in descending
  raw-confidence order and merged into the best cluster whose current fused
  box has IoU >= that source's ``iou_thr``; cluster boxes are the source-weight
  weighted average.  Cluster confidence can be the maximum raw confidence
  (``conf_type="max"``) or the source-weight weighted average
  (``conf_type="avg"``); ``count_norm=True`` multiplies it by
  ``min(n_boxes_in_cluster, n_sources) / n_sources`` so cross-source agreement
  is rewarded.

Each source can override ``weight`` / ``iou_thr`` / ``conf_thr`` via
``source_params={name: {...}}``.  Every output box records its provenance:
``source`` (display string), ``sources`` (list), ``source_counts`` and an
``attribution`` list with per-source raw-confidence statistics.

``source_params[name]["label"]`` overrides the global label filter for that
source: ``None`` accepts any label (needed for open-vocabulary sources whose
raw labels are ``cup`` / ``bottle`` / ...).  In config a source can declare
``"accept_any_label": true``; :func:`fuse_sources` then passes ``label=None``
for it and normalises the output label to the global ``label`` ("container").

Source registry / configuration
-------------------------------
``configs/fusion_sources.json`` holds the built-in small vision models, the
default recipe and a ``user_models`` list.  User-added models are discovered
automatically from two places:

1. ``user_models`` in ``configs/fusion_sources.json``; and
2. ``configs/model_registry.json`` -- entries with ``enabled``,
   ``fusion_source`` and ``"bbox"`` in ``capabilities``.

:func:`add_user_model` writes a model into ``user_models`` with the safe
defaults ``weight=0.3, enabled=True, tested=False``; from then on every
enabled, non-excluded source in :func:`load_sources` joins the multi-source
funnel (see :func:`fuse_sources`).

Optional geometry post-processing
---------------------------------
``expand_px`` (default ``0`` = off, config ``defaults.post_expand_px``) grows
every output box by that many pixels on all four sides after fusion, clipped
to ``image_sizes`` when supplied (see :func:`expand_boxes`).  r844 measured it
on three protocols: not consistently beneficial, so the default stays 0 and
existing behaviour is unchanged.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import math
import os
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, MutableMapping, Sequence


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = ROOT / "configs" / "fusion_sources.json"
DEFAULT_REGISTRY_PATH = ROOT / "configs" / "model_registry.json"

DEFAULT_USER_WEIGHT = 0.3
DEFAULT_IOU_THR = 0.55
DEFAULT_CONF_THR = 0.0
DEFAULT_MAX_DET = 300
DEFAULT_LABEL = "container"
DEFAULT_POST_EXPAND_PX = 0.0

DEFAULT_DEFAULTS: dict[str, Any] = {
    "method": "wbf",
    "iou_thr": DEFAULT_IOU_THR,
    "conf_thr": DEFAULT_CONF_THR,
    "conf_type": "avg",
    "count_norm": True,
    "max_det": DEFAULT_MAX_DET,
    "user_model_weight": DEFAULT_USER_WEIGHT,
    "post_expand_px": DEFAULT_POST_EXPAND_PX,
}

_UNSET = object()


# --------------------------------------------------------------------------- utils
def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _resolve(path: str | os.PathLike[str]) -> Path:
    """Resolve an absolute path or a repo-relative path."""
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = ROOT / p
    return p


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _as_path_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, os.PathLike)):
        value = [value]
    out: list[str] = []
    for item in value:
        if item is None:
            continue
        s = str(item).strip()
        if s:
            out.append(s)
    return out


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _arg(value: Any, default: Any) -> Any:
    return default if value is None else value


# --------------------------------------------------------------------- IoU / boxes
def iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Intersection over union of two ``[x1, y1, x2, y2]`` boxes."""
    x1 = a[0] if a[0] > b[0] else b[0]
    y1 = a[1] if a[1] > b[1] else b[1]
    x2 = a[2] if a[2] < b[2] else b[2]
    y2 = a[3] if a[3] < b[3] else b[3]
    w = x2 - x1
    h = y2 - y1
    if w <= 0.0 or h <= 0.0:
        return 0.0
    inter = w * h
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0.0 else 0.0


def _clean_box(raw: Any) -> dict[str, Any] | None:
    """Normalise one input box; return None for malformed / non-finite boxes."""
    if not isinstance(raw, Mapping):
        return None
    xy = raw.get("xyxy", raw.get("bbox"))
    if not isinstance(xy, (list, tuple)) or len(xy) < 4:
        return None
    try:
        x1, y1, x2, y2 = (float(xy[0]), float(xy[1]), float(xy[2]), float(xy[3]))
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(x1) and math.isfinite(y1) and math.isfinite(x2) and math.isfinite(y2)):
        return None
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    if x2 - x1 <= 0.0 or y2 - y1 <= 0.0:
        return None
    conf_raw = raw.get("conf", raw.get("confidence", raw.get("score", 1.0)))
    try:
        conf = float(conf_raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(conf):
        return None
    label = raw.get("label", DEFAULT_LABEL)
    label = DEFAULT_LABEL if label is None or label == "" else str(label)
    return {"xyxy": [x1, y1, x2, y2], "conf": conf, "label": label}


def expand_boxes(
    predictions: Mapping[str, Sequence[Mapping[str, Any]]],
    expand_px: float = 0.0,
    image_sizes: Mapping[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Grow every box by ``expand_px`` on each side (optional post-process).

    Off by default (``expand_px=0`` returns an equivalent cleaned copy).  The
    box centre is kept: ``x1/y1`` move left/up and ``x2/y2`` right/down.  When
    ``image_sizes`` contains the sample, the grown box is clipped to
    ``[0, width] x [0, height]``; values may be ``(width, height)`` sequences
    or ``{"width": .., "height": ..}`` mappings.  Missing sizes mean no
    clipping.  Box metadata (conf / label / attribution / ...) and sample
    order are preserved and the inputs are not mutated.

    r844 finding: expansion helped the looser-reference protocols (56 dense
    images, DS-vs-Kimi) but hurt Kimi-vs-DS and pilot15, so this is opt-in
    only -- never enabled by default.
    """
    try:
        px = float(expand_px)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"expand_px must be a number >= 0, got {expand_px!r}") from exc
    if not math.isfinite(px) or px < 0.0:
        raise ValueError(f"expand_px must be a finite number >= 0, got {expand_px!r}")
    sizes = image_sizes or {}
    out: dict[str, list[dict[str, Any]]] = {}
    for sid, boxes in predictions.items():
        wh = sizes.get(sid)
        width: float | None = None
        height: float | None = None
        if wh is not None:
            try:
                if isinstance(wh, Mapping):
                    width = float(wh["width"])
                    height = float(wh["height"])
                else:
                    width, height = float(wh[0]), float(wh[1])
            except (TypeError, ValueError, IndexError, KeyError):
                width = height = None
            if width is not None and (not math.isfinite(width) or width <= 0.0):
                width = None
            if height is not None and (not math.isfinite(height) or height <= 0.0):
                height = None
        grown: list[dict[str, Any]] = []
        for raw in boxes or ():
            box = _clean_box(raw)
            if box is None:
                continue
            x1, y1, x2, y2 = box["xyxy"]
            nx1, ny1, nx2, ny2 = x1 - px, y1 - px, x2 + px, y2 + px
            if width is not None:
                nx1 = max(0.0, nx1)
                nx2 = min(width, nx2)
            if height is not None:
                ny1 = max(0.0, ny1)
                ny2 = min(height, ny2)
            if nx2 <= nx1 or ny2 <= ny1:
                # The whole box was outside the image (or clipped to zero area).
                # Keeping it would produce an invalid x2<x1 / y2<y1 rectangle.
                continue
            nb = dict(raw)
            nb["xyxy"] = [nx1, ny1, nx2, ny2]
            if "bbox" in nb:
                nb["bbox"] = list(nb["xyxy"])
            grown.append(nb)
        out[sid] = grown
    return out


def _iter_clean_boxes(
    boxes: Iterable[Any],
    label: str | None,
) -> Iterable[tuple[list[float], float, str]]:
    for raw in boxes or ():
        box = _clean_box(raw)
        if box is None:
            continue
        if label is not None and box["label"] != label:
            continue
        yield box["xyxy"], box["conf"], box["label"]


def _ordered_sample_ids(
    sources: Mapping[str, Mapping[str, Sequence[Any]]],
    sample_order: Iterable[str] | None = None,
) -> list[str]:
    if sample_order is not None:
        seen: set[str] = set()
        out: list[str] = []
        for sid in sample_order:
            sid = str(sid)
            if sid not in seen:
                seen.add(sid)
                out.append(sid)
        return out
    seen = set()
    out = []
    for name in sources:
        for sid in (sources.get(name) or {}):
            sid = str(sid)
            if sid not in seen:
                seen.add(sid)
                out.append(sid)
    return out


def _resolve_params(
    names: Sequence[str],
    weights: Mapping[str, float] | None,
    iou_thr: float,
    conf_thr: float,
    source_params: Mapping[str, Mapping[str, Any]] | None,
    max_det: int,
    default_label: str | None = DEFAULT_LABEL,
) -> dict[str, dict[str, Any]]:
    """Merge global settings with per-source overrides.

    Precedence: explicit ``weights`` mapping > ``source_params[name]["weight"]``
    > 1.0.  ``iou_thr`` / ``conf_thr`` come from ``source_params`` when present.
    """
    params: dict[str, dict[str, Any]] = {}
    explicit_weights = weights or {}
    for name in names:
        sp = (source_params or {}).get(name, {}) or {}
        weight = explicit_weights.get(name, sp.get("weight", 1.0))
        try:
            weight = float(weight)
        except (TypeError, ValueError):
            weight = 1.0
        s_iou = sp.get("iou_thr")
        s_conf = sp.get("conf_thr")
        params[name] = {
            "weight": weight if math.isfinite(weight) else 1.0,
            "iou_thr": float(iou_thr) if s_iou is None else float(s_iou),
            "conf_thr": float(conf_thr) if s_conf is None else float(s_conf),
            # ``label`` per source: None means "accept any label" (e.g. raw
            # open-vocabulary COCO labels such as cup/bottle for yolo_world).
            "label": sp["label"] if "label" in sp else default_label,
        }
    return params


def _public_attribution(
    names: Sequence[str],
    src_counts: Mapping[int, int],
    src_scores: Mapping[int, list[float]],
    params: Mapping[str, Mapping[str, float]],
) -> tuple[list[str], list[dict[str, Any]]]:
    present = [si for si in src_counts if src_counts[si] > 0]
    present.sort(key=lambda si: (names[si], si))
    sources = [names[si] for si in present]
    attribution: list[dict[str, Any]] = []
    for si in present:
        name = names[si]
        scores = src_scores.get(si, [])
        attribution.append(
            {
                "source": name,
                "count": int(src_counts[si]),
                "raw_conf_max": max(scores) if scores else None,
                "raw_conf_mean": (sum(scores) / len(scores)) if scores else None,
                "weight": float(params[name]["weight"]),
            }
        )
    return sources, attribution


# ------------------------------------------------------------------ union-NMS
def fuse_union_nms(
    sources: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    weights: Mapping[str, float] | None = None,
    iou_thr: float = DEFAULT_IOU_THR,
    conf_thr: float = DEFAULT_CONF_THR,
    max_det: int = DEFAULT_MAX_DET,
    source_params: Mapping[str, Mapping[str, Any]] | None = None,
    label: str | None = DEFAULT_LABEL,
    sample_order: Iterable[str] | None = None,
    expand_px: float = 0.0,
    image_sizes: Mapping[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Union-NMS: pool all boxes, score = raw_conf * source_weight, greedy NMS.

    A box from source ``s`` is suppressed when its IoU with any already-kept
    box is >= ``s``'s effective ``iou_thr`` (per-source override allowed).
    Returned ``conf`` is the weighted score used for ranking; ``raw_conf_max``
    keeps the original confidence.
    """
    names = [str(n) for n in sources.keys()]
    if not names:
        return {}
    params = _resolve_params(
        names, weights, iou_thr, conf_thr, source_params, max_det, default_label=label
    )
    out: dict[str, list[dict[str, Any]]] = {}
    for sid in _ordered_sample_ids(sources, sample_order):
        entries: list[dict[str, Any]] = []
        for si, name in enumerate(names):
            p = params[name]
            w = p["weight"]
            if w <= 0.0:
                continue
            for idx, (xy, conf, lab) in enumerate(
                _iter_clean_boxes((sources.get(name) or {}).get(sid, ()) or (), p["label"])
            ):
                if conf < p["conf_thr"]:
                    continue
                entries.append(
                    {
                        "xyxy": xy,
                        "raw_conf": conf,
                        "label": lab if label is None else label,
                        "score": conf * w,
                        "weight": w,
                        "iou_thr": p["iou_thr"],
                        "si": si,
                        "ord": idx,
                    }
                )
        # Highest weighted score first; ties keep source order / input order.
        entries.sort(key=lambda e: (-e["score"], e["si"], e["ord"]))
        kept: list[dict[str, Any]] = []
        for e in entries:
            xy = e["xyxy"]
            threshold = e["iou_thr"]
            suppressed = False
            for k in kept:
                if iou(xy, k["xyxy"]) >= threshold:
                    suppressed = True
                    break
            if suppressed:
                continue
            name = names[e["si"]]
            kept.append(
                {
                    "xyxy": [float(v) for v in xy],
                    "conf": float(e["score"]),
                    "label": e["label"],
                    "source": name,
                    "sources": [name],
                    "n_sources": 1,
                    "source_counts": {name: 1},
                    "attribution": [
                        {
                            "source": name,
                            "count": 1,
                            "raw_conf_max": float(e["raw_conf"]),
                            "raw_conf_mean": float(e["raw_conf"]),
                            "weight": float(e["weight"]),
                        }
                    ],
                    "raw_conf_max": float(e["raw_conf"]),
                    "raw_conf_mean": float(e["raw_conf"]),
                    "count_norm_factor": 1.0,
                }
            )
            if max_det and max_det > 0 and len(kept) >= max_det:
                break
        out[sid] = kept
    if expand_px:
        out = expand_boxes(out, expand_px, image_sizes)
    return out


# ------------------------------------------------------------------------- WBF
def fuse_wbf(
    sources: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    weights: Mapping[str, float] | None = None,
    iou_thr: float = 0.5,
    conf_thr: float = DEFAULT_CONF_THR,
    conf_type: str = "avg",
    count_norm: bool = True,
    max_det: int = DEFAULT_MAX_DET,
    source_params: Mapping[str, Mapping[str, Any]] | None = None,
    label: str | None = DEFAULT_LABEL,
    sample_order: Iterable[str] | None = None,
    expand_px: float = 0.0,
    image_sizes: Mapping[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Weighted Boxes Fusion with per-source weight / iou_thr / conf_thr.

    ``conf_type``
        ``"max"``  cluster confidence = max raw confidence in the cluster.
        ``"avg"``  cluster confidence = source-weight weighted mean of raw
                   confidences (alias: ``"weighted"``); ``"mean"`` is the plain
                   unweighted mean.
    ``count_norm``
        multiply cluster confidence by ``min(n_boxes, n_sources) / n_sources``.
        ``n_boxes`` counts every member box (same convention as r813).

    Cluster box coordinates are the source-weight weighted mean.  A source with
    ``weight <= 0`` or ``enabled`` in config is skipped by :func:`fuse_sources`;
    passing weight 0 here also removes its boxes from the pool.
    """
    ct = str(conf_type or "avg").lower()
    if ct == "weighted":
        ct = "avg"
    if ct not in ("max", "avg", "mean"):
        raise ValueError(f"unsupported conf_type: {conf_type!r} (use 'max', 'avg' or 'mean')")
    names = [str(n) for n in sources.keys()]
    if not names:
        return {}
    params = _resolve_params(
        names, weights, iou_thr, conf_thr, source_params, max_det, default_label=label
    )
    # Only sources with a positive weight participate in count normalisation.
    K = sum(1 for n in names if params[n]["weight"] > 0.0)
    out: dict[str, list[dict[str, Any]]] = {}
    for sid in _ordered_sample_ids(sources, sample_order):
        entries: list[tuple[float, int, int, list[float], str]] = []
        for si, name in enumerate(names):
            p = params[name]
            w = p["weight"]
            if w <= 0.0:
                continue
            for idx, (xy, conf, lab) in enumerate(
                _iter_clean_boxes((sources.get(name) or {}).get(sid, ()) or (), p["label"])
            ):
                if conf < p["conf_thr"]:
                    continue
                entries.append((conf, si, idx, xy, lab))
        entries.sort(key=lambda e: (-e[0], e[1], e[2]))
        # cluster: [fused_xy, wsum, wbsum, scores, weights, src_counts, src_scores, label]
        clusters: list[list[Any]] = []
        for conf, si, _idx, xy, lab in entries:
            name = names[si]
            p = params[name]
            w = p["weight"]
            threshold = p["iou_thr"]
            best_j = -1
            best_v = -1.0
            for j, c in enumerate(clusters):
                v = iou(xy, c[0])
                if v >= threshold and v > best_v:
                    best_v = v
                    best_j = j
            if best_j >= 0:
                c = clusters[best_j]
                c[1] += w
                wb = c[2]
                wb[0] += w * xy[0]
                wb[1] += w * xy[1]
                wb[2] += w * xy[2]
                wb[3] += w * xy[3]
                inv = 1.0 / c[1]
                c[0] = [wb[0] * inv, wb[1] * inv, wb[2] * inv, wb[3] * inv]
                c[3].append(conf)
                c[4].append(w)
                c[5][si] = c[5].get(si, 0) + 1
                c[6].setdefault(si, []).append(conf)
            else:
                clusters.append(
                    [
                        [float(v) for v in xy],
                        w,
                        [w * xy[0], w * xy[1], w * xy[2], w * xy[3]],
                        [conf],
                        [w],
                        {si: 1},
                        {si: [conf]},
                        lab,
                    ]
                )
        res: list[dict[str, Any]] = []
        for c in clusters:
            scores: list[float] = c[3]
            ws: list[float] = c[4]
            if ct == "max":
                base_conf = max(scores)
            elif ct == "mean":
                base_conf = sum(scores) / len(scores)
            else:  # weighted mean
                sw = sum(ws)
                base_conf = (sum(a * b for a, b in zip(scores, ws)) / sw) if sw > 0 else 0.0
            n_boxes = len(scores)
            # r813 convention (documented): n_boxes counts every member box.
            factor = (min(n_boxes, K) / K) if (count_norm and K > 0) else 1.0
            final_conf = base_conf * factor
            sources_list, attribution = _public_attribution(names, c[5], c[6], params)
            res.append(
                {
                    "xyxy": [float(v) for v in c[0]],
                    "conf": float(final_conf),
                    "label": c[7] if label is None else label,
                    "source": "+".join(sources_list),
                    "sources": sources_list,
                    "n_sources": len(sources_list),
                    "source_counts": {names[si]: int(n) for si, n in sorted(c[5].items())},
                    "attribution": attribution,
                    "raw_conf_max": float(max(scores)),
                    "raw_conf_mean": float(sum(scores) / n_boxes),
                    "conf_before_count_norm": float(base_conf),
                    "count_norm_factor": float(factor),
                }
            )
        res.sort(key=lambda b: -b["conf"])
        if max_det and max_det > 0:
            res = res[:max_det]
        out[sid] = res
    if expand_px:
        out = expand_boxes(out, expand_px, image_sizes)
    return out


def fuse(
    sources: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    method: str = "wbf",
    **kwargs: Any,
) -> dict[str, list[dict[str, Any]]]:
    """Dispatch to :func:`fuse_wbf` (default) or :func:`fuse_union_nms`."""
    m = str(method or "wbf").lower().replace("-", "_")
    if m in ("wbf", "weighted_boxes_fusion", "weighted"):
        return fuse_wbf(sources, **kwargs)
    if m in ("union_nms", "unionnms", "nms"):
        return fuse_union_nms(sources, **kwargs)
    raise ValueError(f"unsupported fusion method: {method!r} (use 'wbf' or 'union_nms')")


# ------------------------------------------------------------------- metric (AP50)
def compute_ap50(
    predictions: Mapping[str, Sequence[Mapping[str, Any]]],
    ground_truth: Mapping[str, Sequence[Sequence[float]]],
    sample_order: Iterable[str] | None = None,
    match_iou: float = 0.5,
) -> dict[str, Any]:
    """All-point interpolated AP50 + TP/FP counts (class-agnostic container GT).

    ``ground_truth`` is ``{sample_id: [[x1, y1, x2, y2], ...]}``.
    Predictions are evaluated without any confidence cut, exactly like the
    r785/r805/r813 pilot15 protocol: sort all predictions by descending conf,
    greedily match to an unused GT box with IoU >= ``match_iou``.
    """
    order = list(sample_order) if sample_order is not None else list(ground_truth.keys())
    for sid in predictions:
        if sid not in order:
            order.append(sid)
    total_gt = sum(len(ground_truth.get(s, ()) or ()) for s in order)
    allp: list[tuple[float, int, str, list[float]]] = []
    seq = 0
    for sid in order:
        for p in predictions.get(sid, ()) or ():
            box = _clean_box(p)
            if box is None:
                continue
            allp.append((box["conf"], seq, sid, box["xyxy"]))
            seq += 1
    allp.sort(key=lambda t: (-t[0], t[1]))
    used: dict[str, set[int]] = {s: set() for s in order}
    flags: list[bool] = []
    for _conf, _seq, sid, xy in allp:
        gts = ground_truth.get(sid, ()) or ()
        best = 0.0
        best_i = -1
        for gi, gb in enumerate(gts):
            if gi in used[sid]:
                continue
            v = iou(xy, gb)
            if v > best:
                best = v
                best_i = gi
        if best_i >= 0 and best >= match_iou:
            used[sid].add(best_i)
            flags.append(True)
        else:
            flags.append(False)
    tp = 0
    fp = 0
    pr: list[tuple[float, float]] = []
    for f in flags:
        if f:
            tp += 1
        else:
            fp += 1
        pr.append((tp / total_gt if total_gt else 0.0, tp / (tp + fp) if (tp + fp) else 0.0))
    env = [0.0] * len(pr)
    mx = 0.0
    for i in range(len(pr) - 1, -1, -1):
        if pr[i][1] > mx:
            mx = pr[i][1]
        env[i] = mx
    ap = 0.0
    prev = 0.0
    for (recall, _), precision in zip(pr, env):
        ap += (recall - prev) * precision
        prev = recall
    n_pred = len(flags)
    return {
        "ap50": round(ap, 4),
        "tp": tp,
        "gt": total_gt,
        "preds": n_pred,
        "fp": n_pred - tp,
        "recall": round(tp / total_gt, 4) if total_gt else None,
        "precision_at_full": round(tp / n_pred, 4) if n_pred else None,
    }


# --------------------------------------------------------------- source registry
def _load_raw_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    p = _resolve(path if path is not None else DEFAULT_CONFIG_PATH)
    if p.exists():
        data = _read_json(p)
        if not isinstance(data, dict):
            raise ValueError(f"fusion config must be a JSON object: {p}")
    else:
        data = {}
    out = copy.deepcopy(data)
    out.setdefault("schema_version", 1)
    if not isinstance(out.get("sources"), list):
        out["sources"] = []
    if not isinstance(out.get("user_models"), list):
        out["user_models"] = []
    return out


def load_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Read ``configs/fusion_sources.json`` and fill in defaults (never raises
    when the file is missing; returns an empty skeleton instead)."""
    raw = _load_raw_config(path)
    defaults = dict(DEFAULT_DEFAULTS)
    if isinstance(raw.get("defaults"), dict):
        defaults.update(raw["defaults"])
    raw["defaults"] = defaults
    return raw


_TRUE_STRINGS = frozenset({"1", "true", "yes", "on", "y"})
_FALSE_STRINGS = frozenset({"0", "false", "no", "off", "n"})


def _as_bool(value: Any, name: str) -> bool:
    """Coerce an explicit boolean-like config value without bool("false")==True."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().casefold()
        if text in _TRUE_STRINGS:
            return True
        if text in _FALSE_STRINGS:
            return False
    raise ValueError(f"{name} must be a boolean (true/false/1/0), got {value!r}")


def _normalise_entry(
    entry: Mapping[str, Any],
    *,
    origin: str,
    default_weight: float,
    user_added: bool,
) -> dict[str, Any] | None:
    name = str(entry.get("name") or entry.get("id") or "").strip()
    if not name:
        return None
    out: dict[str, Any] = dict(entry)
    out["name"] = name
    out.setdefault("label", entry.get("display_name") or name)
    out.setdefault("family", entry.get("family") or "unknown")
    out.setdefault("kind", entry.get("kind") or "local_weights")
    raw_weight = entry.get("weight", entry.get("weight_for_fusion", default_weight))
    try:
        weight = float(raw_weight)
    except (TypeError, ValueError):
        weight = float(default_weight)
    out["weight"] = weight if math.isfinite(weight) else float(default_weight)
    out["enabled"] = _as_bool(entry.get("enabled", True), "enabled")
    out["tested"] = _as_bool(entry.get("tested", False), "tested")
    ap = entry.get("tested_on_pilot15_ap50")
    out["tested_on_pilot15_ap50"] = float(ap) if _is_number(ap) else None
    out["notes"] = entry.get("notes") or ""
    wpaths = entry.get("weights_paths")
    if wpaths is None:
        wpaths = entry.get("weights_path")
    out["weights_paths"] = _as_path_list(wpaths)
    out.setdefault("conf_thr", None)
    out.setdefault("iou_thr", None)
    out["excluded"] = _as_bool(out.get("excluded", False), "excluded")
    out["local"] = _as_bool(entry.get("local", out["kind"] != "api"), "local")
    if not out.get("status"):
        out["status"] = "pending" if out.get("excluded") else ("untested" if user_added else "ready")
    out["origin"] = origin
    out["user_added"] = bool(user_added) or _as_bool(out.get("user_added", False), "user_added")
    return out


def _registry_entries(
    registry_path: str | os.PathLike[str] | None,
    default_weight: float,
) -> list[tuple[dict[str, Any], bool]]:
    """Return ``[(normalised_entry, is_user_added), ...]`` from model registry."""
    p = _resolve(registry_path if registry_path is not None else DEFAULT_REGISTRY_PATH)
    if not p.exists():
        return []
    try:
        data = _read_json(p)
    except (OSError, ValueError):
        return []
    if isinstance(data, dict) and isinstance(data.get("models"), list):
        models = data["models"]
    elif isinstance(data, list):
        models = data
    elif isinstance(data, dict):
        models = []
        for key, val in data.items():
            if isinstance(val, dict):
                item = dict(val)
                item.setdefault("id", key)
                models.append(item)
    else:
        return []
    out: list[tuple[dict[str, Any], bool]] = []
    for raw in models:
        if not isinstance(raw, dict):
            continue
        caps = raw.get("capabilities") or []
        if isinstance(caps, str):
            caps = [caps]
        caps_l = [str(c).lower() for c in caps]
        # G1 (r840): model_gateway promotes a registry model to a fusion source
        # when its capabilities contain "vision" OR "bbox" (see
        # model_gateway.fusion_sources_from_registry).  Accept the same set
        # here so a vision-only user model (e.g. a discovered local VLM) is
        # not listed by the gateway yet rejected by the bbox fusion runtime.
        if not ({"bbox", "vision"} & set(caps_l)):
            continue
        # G2 (r840): do NOT drop disabled registry entries here.  Keeping them
        # in load_sources lets fuse_sources look them up by name and skip
        # their prediction keys because enabled=false; dropping them made
        # fuse_sources treat those keys as unknown sources and re-add them at
        # the default user weight.  active_sources() still filters disabled
        # entries out of the active list.
        # Match model_gateway.fusion_sources_from_registry: only an explicit
        # fusion_source=false opts a visual registry model out; a missing flag
        # is treated as eligible (user-added registry models set it to true).
        fusion_source = raw.get("fusion_source")
        if fusion_source is not None and not _as_bool(fusion_source, "fusion_source"):
            continue
        src_kind = str(raw.get("source", "")).lower()
        if raw.get("user_added") is True or src_kind == "user":
            is_user = True
        elif raw.get("user_added") is False or src_kind == "builtin":
            is_user = False
        else:
            is_user = True
        entry = dict(raw)
        entry.setdefault("source", "registry")
        if "tested" not in entry:
            ref = entry.get("tested_accuracy_ref")
            entry["tested"] = isinstance(ref, dict) and any(
                _is_number(v) for v in ref.values()
            )
        if "tested_on_pilot15_ap50" not in entry and isinstance(entry.get("tested_accuracy_ref"), dict):
            ref = entry["tested_accuracy_ref"]
            for key in ("pilot15_ap50", "pilot15_container_ap50", "ap50"):
                if _is_number(ref.get(key)):
                    entry["tested_on_pilot15_ap50"] = ref[key]
                    break
        norm = _normalise_entry(
            entry,
            origin="registry",
            default_weight=default_weight,
            user_added=is_user,
        )
        if norm is not None:
            out.append((norm, is_user))
    return out


def load_sources(
    path: str | os.PathLike[str] | None = None,
    registry_path: str | os.PathLike[str] | None = None,
    include_user: bool = True,
) -> list[dict[str, Any]]:
    """Effective source list: built-ins + config ``user_models`` + registry.

    Deduplicated by ``name``; built-in config definitions win over user config
    and registry definitions, so a registry copy of a built-in model can never
    silently change its weight.
    """
    cfg = load_config(path)
    defaults = cfg["defaults"]
    default_weight = float(defaults.get("user_model_weight", DEFAULT_USER_WEIGHT))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in cfg.get("sources", []):
        if not isinstance(raw, dict):
            continue
        is_user = bool(raw.get("user_added")) or str(raw.get("kind", "")).lower() == "user"
        entry = _normalise_entry(
            raw, origin="config", default_weight=default_weight, user_added=is_user
        )
        if entry is not None and entry["name"] not in seen:
            seen.add(entry["name"])
            out.append(entry)
    if include_user:
        for raw in cfg.get("user_models", []):
            if not isinstance(raw, dict):
                continue
            entry = _normalise_entry(
                raw, origin="config_user_models", default_weight=default_weight, user_added=True
            )
            if entry is not None and entry["name"] not in seen:
                seen.add(entry["name"])
                out.append(entry)
        for entry, _is_user in _registry_entries(registry_path, default_weight):
            if entry["name"] not in seen:
                seen.add(entry["name"])
                out.append(entry)
    return out


def user_added_sources(
    path: str | os.PathLike[str] | None = None,
    registry_path: str | os.PathLike[str] | None = None,
) -> list[dict[str, Any]]:
    """User-added visual models that will auto-join fusion when enabled.

    Sources: ``configs/fusion_sources.json:user_models`` and registry entries
    that are not marked built-in.  Built-in sources are excluded.
    """
    return [s for s in load_sources(path, registry_path, include_user=True) if s.get("user_added")]


def _is_available(src: Mapping[str, Any]) -> bool:
    """Whether the fusion runtime can use this source right now.

    r864:

    * an ``api`` source with a declared ``preds_path`` is only usable when that
      cached-prediction file exists -- a configured API key alone is not enough
      (a clean client has no cached predictions shipped);
    * a local source is usable when at least one declared weight path exists
      **or** its cached ``preds_path`` exists.  The old code only checked
      ``preds_path`` when ``weights_paths`` was empty, which marked a disabled
      source with weights kept outside the repo as unavailable even though its
      cached predictions were present.
    """
    kind = str(src.get("kind") or "local_weights").lower()
    preds = src.get("preds_path")
    preds_ok = None
    if isinstance(preds, str) and preds.strip():
        preds_ok = _resolve(preds).exists()
    if kind == "api":
        env = src.get("api_key_env") or src.get("requires_env")
        if isinstance(env, str) and env.strip():
            if not os.environ.get(env.strip()):
                return False
        # A declared cached-prediction file is required when the source is
        # prediction-backed; without a declaration the legacy "key configured"
        # semantics stay unchanged.
        return True if preds_ok is None else preds_ok
    if kind == "local_endpoint":
        return True
    paths = src.get("weights_paths") or []
    if any(_resolve(p).exists() for p in paths):
        return True
    # Cached-prediction-only sources (weights not shipped, or kept outside the
    # package) are usable when their prediction path exists on disk.
    return bool(preds_ok)


def available_sources(
    path: str | os.PathLike[str] | None = None,
    registry_path: str | os.PathLike[str] | None = None,
) -> dict[str, bool]:
    """``{source_name: bool}`` -- do the declared weights / paths exist?

    * ``kind == "api"`` needs its configured ``api_key_env`` (when declared)
      and, when it declares ``preds_path``, that cached-prediction file must
      exist -- a missing cache means ``False`` ("缓存缺失·需先跑预测").
    * local sources need at least one existing entry in ``weights_paths``
      (absolute paths and repo-relative paths both work; directories count)
      or an existing ``preds_path`` (cached predictions).
    * sources with no declared paths keep the legacy status-only semantics.
    """
    return {s["name"]: _is_available(s) for s in load_sources(path, registry_path)}


def active_sources(
    path: str | os.PathLike[str] | None = None,
    registry_path: str | os.PathLike[str] | None = None,
    require_available: bool = False,
) -> list[dict[str, Any]]:
    """Enabled, non-excluded sources (optionally requiring available paths)."""
    out: list[dict[str, Any]] = []
    for s in load_sources(path, registry_path):
        if not s.get("enabled", True) or s.get("excluded"):
            continue
        if require_available and not _is_available(s):
            continue
        out.append(s)
    return out


_CONFIG_WRITE_MUTEXES: dict[str, threading.RLock] = {}
_CONFIG_WRITE_MUTEXES_GUARD = threading.Lock()
_CONFIG_LOCK_TIMEOUT_S = 15.0


def _config_write_mutex(key: str) -> threading.RLock:
    with _CONFIG_WRITE_MUTEXES_GUARD:
        lock = _CONFIG_WRITE_MUTEXES.get(key)
        if lock is None:
            lock = threading.RLock()
            _CONFIG_WRITE_MUTEXES[key] = lock
        return lock


def _config_process_lock_path(target: Path) -> Path:
    digest = hashlib.sha256(str(target.resolve()).encode("utf-8")).hexdigest()[:24]
    return Path(tempfile.gettempdir()) / ("labscope-fusion-%s.lock" % digest)


@contextmanager
def _config_mutation_lock(path: str | os.PathLike[str] | None = None):
    """Serialize a config read-modify-write across threads and processes."""
    target = _resolve(path if path is not None else DEFAULT_CONFIG_PATH)
    key = str(target.resolve())
    with _config_write_mutex(key):
        fd = os.open(str(_config_process_lock_path(target)), os.O_CREAT | os.O_RDWR, 0o600)
        locked = False
        try:
            if os.name == "nt":
                import msvcrt  # noqa: PLC0415 - Windows-only

                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"\0")
                deadline = time.monotonic() + _CONFIG_LOCK_TIMEOUT_S
                while True:
                    try:
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        locked = True
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise RuntimeError("fusion config is being modified by another process")
                        time.sleep(0.02)
            else:
                import fcntl  # noqa: PLC0415 - POSIX-only

                fcntl.flock(fd, fcntl.LOCK_EX)
                locked = True
            yield
        finally:
            if locked:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    if os.name == "nt":
                        import msvcrt  # noqa: PLC0415

                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl  # noqa: PLC0415

                        fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


def _serialized_config_write(func):
    """Lock add_user_model's load-modify-save without changing its signature."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        config_path = kwargs.get("config_path")
        with _config_mutation_lock(config_path):
            return func(*args, **kwargs)
    return wrapper


@_serialized_config_write
def add_user_model(
    name: str,
    weights_paths: str | Sequence[str] | None = None,
    *,
    weight: float | None = None,
    enabled: bool | None = None,
    tested: bool | None = None,
    label: str | None = None,
    family: str | None = None,
    kind: str | None = None,
    notes: str | None = None,
    config_path: str | os.PathLike[str] | None = None,
    weights_path: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Register a user-added visual model in ``configs/fusion_sources.json``.

    Defaults are intentionally conservative: ``weight=0.3``, ``enabled=True``,
    ``tested=False``.  The model is written to the ``user_models`` array (not
    ``sources``) and immediately joins the enabled source list used by
    :func:`fuse_sources`; callers just need to pass its predictions.

    A name that collides with a built-in source is rejected.  Calling again
    with an existing user model name updates that entry in place.
    """
    nm = str(name or "").strip()
    if not nm:
        raise ValueError("name must be a non-empty string")
    p = _resolve(config_path if config_path is not None else DEFAULT_CONFIG_PATH)
    raw = _load_raw_config(p)
    builtin_names = {str(e.get("name")) for e in raw.get("sources", []) if isinstance(e, dict)}
    if nm in builtin_names:
        raise ValueError(f"{nm!r} is a built-in source; choose another name or edit the built-in entry")
    paths = _as_path_list(weights_paths if weights_paths is not None else weights_path)
    user_models: list[dict[str, Any]] = [e for e in raw.get("user_models", []) if isinstance(e, dict)]
    existing = None
    for _e in user_models:
        if str(_e.get("name") or _e.get("id") or "") == nm:
            existing = _e
            break
    if existing is not None:
        # R3-FUS-05：原地更新是合并，不是整条替换；未传参数保留旧值。
        if weight is None:
            weight = existing.get("weight", DEFAULT_USER_WEIGHT)
        if enabled is None:
            enabled = existing.get("enabled", True)
        if tested is None:
            tested = existing.get("tested", False)
        if family is None:
            family = existing.get("family") or "user"
        if kind is None:
            kind = existing.get("kind") or "local_weights"
        if label is None:
            label = existing.get("label") or nm
        if notes is None:
            notes = existing.get("notes")
        if weights_paths is None and weights_path is None:
            paths = list(existing.get("weights_paths") or [])  # 显式 [] 可以清空
    if weight is None:
        weight = DEFAULT_USER_WEIGHT
    if enabled is None:
        enabled = True
    if tested is None:
        tested = False
    if family is None:
        family = "user"
    if kind is None:
        kind = "local_weights"
    entry: dict[str, Any] = {
        k: v
        for k, v in extra.items()
        if k
        not in {
            "name",
            "user_added",
            "weight",
            "enabled",
            "tested",
            "weights_paths",
            "status",
            "created_at",
        }
    }
    now = _now_iso()
    entry.update(
        {
            "name": nm,
            "label": label or nm,
            "family": family,
            "kind": kind,
            "weight": float(weight),
            "enabled": bool(enabled),
            "tested": bool(tested),
            "tested_on_pilot15_ap50": (existing or {}).get("tested_on_pilot15_ap50"),
            "notes": notes
            if notes is not None
            else "用户新增视觉模型；自动加入多路融合（尚未评测，默认权重 0.3）",
            "weights_paths": paths,
            "status": (existing or {}).get("status") or "untested",
            "local": kind != "api",
            "excluded": bool((existing or {}).get("excluded", False)),
            "user_added": True,
            # G4 (r840): the GUI/API decides "is this a user model" from
            # source_type == "user" (or kind == "user").  Persist it with the
            # config user model so it is not mislabelled as built-in.
            "source_type": "user",
            "created_at": now,
            "updated_at": now,
        }
    )
    for i, existing in enumerate(user_models):
        if str(existing.get("name") or existing.get("id") or "") == nm:
            if existing.get("created_at"):
                entry["created_at"] = existing["created_at"]
            user_models[i] = {**existing, **entry}  # R3-FUS-05：保留未传字段
            break
    else:
        user_models.append(entry)
    raw["user_models"] = user_models
    raw["updated_at"] = now
    raw.setdefault("schema_version", 1)
    raw.setdefault("defaults", dict(DEFAULT_DEFAULTS))
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + "." + str(os.getpid()) + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return copy.deepcopy(entry)


register_user_model = add_user_model


# ------------------------------------------------------- config-driven convenience
def fuse_sources(
    predictions: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    specs: Sequence[Mapping[str, Any]] | None = None,
    *,
    config_path: str | os.PathLike[str] | None = None,
    registry_path: str | os.PathLike[str] | None = None,
    method: str | None = None,
    iou_thr: float | None = None,
    conf_thr: float | None = None,
    conf_type: str | None = None,
    count_norm: bool | None = None,
    max_det: int | None = None,
    weights: Mapping[str, float] | None = None,
    label: str | None = DEFAULT_LABEL,
    sample_order: Iterable[str] | None = None,
    expand_px: float | None = None,
    image_sizes: Mapping[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Fuse predictions using the enabled sources declared in the config.

    * disabled / ``excluded`` sources are skipped;
    * each enabled source's ``weight`` / ``conf_thr`` / ``iou_thr`` is applied;
    * unknown prediction keys (a model that has not been registered yet) still
      join with the config's ``user_model_weight`` (0.3) -- new models are
      never silently dropped;
    * explicit keyword arguments override the config defaults; an explicit
      ``conf_thr`` / ``iou_thr`` / ``weights`` value also overrides the
      per-source setting for every source (``None`` keeps the per-source
      value from the config).
    * ``expand_px`` (default ``None`` -> config ``defaults.post_expand_px``,
      which is 0 = off) optionally grows every fused box on all sides after
      fusion; pass ``image_sizes`` to clip the grown box to the image.
    """
    cfg = load_config(config_path)
    defaults = dict(DEFAULT_DEFAULTS)
    defaults.update(cfg.get("defaults") or {})
    specs = list(specs) if specs is not None else load_sources(config_path, registry_path)
    by_name = {str(s["name"]): s for s in specs if s.get("name")}

    included: list[str] = []
    for name in predictions:
        nm = str(name)
        spec = by_name.get(nm)
        if spec is not None:
            if not _as_bool(spec.get("enabled", True), "enabled") or _as_bool(spec.get("excluded", False), "excluded"):
                continue
            w = (weights or {}).get(nm, spec.get("weight", defaults["user_model_weight"]))
        else:
            w = (weights or {}).get(nm, defaults["user_model_weight"])
        try:
            w = float(w)
        except (TypeError, ValueError):
            w = 0.0
        if w <= 0.0:
            continue
        included.append(nm)
    if not included:
        return {}
    srcs = {nm: predictions[nm] for nm in included}
    source_params: dict[str, dict[str, Any]] = {}
    for nm in included:
        spec = by_name.get(nm, {})
        source_params[nm] = {
            "weight": (weights or {}).get(nm, spec.get("weight", defaults["user_model_weight"])),
            "iou_thr": iou_thr if iou_thr is not None else spec.get("iou_thr"),
            "conf_thr": conf_thr if conf_thr is not None else spec.get("conf_thr"),
        }
        # Open-vocabulary sources (e.g. yolo_world) may emit native class names
        # (cup/bottle/bowl/...).  A spec with ``accept_any_label: true`` lets
        # those boxes through the global container filter; output labels are
        # normalised to the global ``label`` (default "container").
        if spec.get("accept_any_label") is True or spec.get("label_filter") in ("any", "*"):
            source_params[nm]["label"] = None
        elif isinstance(spec.get("label_filter"), str) and spec.get("label_filter"):
            source_params[nm]["label"] = spec["label_filter"]
    m = method if method is not None else defaults.get("method", "wbf")
    iou_thr = float(iou_thr if iou_thr is not None else defaults.get("iou_thr", DEFAULT_IOU_THR))
    conf_thr = float(conf_thr if conf_thr is not None else defaults.get("conf_thr", DEFAULT_CONF_THR))
    max_det = int(max_det if max_det is not None else defaults.get("max_det", DEFAULT_MAX_DET))
    exp_px = expand_px if expand_px is not None else defaults.get("post_expand_px", DEFAULT_POST_EXPAND_PX)
    ml = str(m).lower().replace("-", "_")
    if ml not in {"wbf", "weighted_boxes_fusion", "weighted", "union_nms", "unionnms", "nms"}:
        raise ValueError(f"unsupported fusion method: {m!r} (use 'wbf' or 'union_nms')")
    if ml in ("union_nms", "unionnms", "nms"):
        return fuse_union_nms(
            srcs,
            iou_thr=iou_thr,
            conf_thr=conf_thr,
            max_det=max_det,
            source_params=source_params,
            label=label,
            sample_order=sample_order,
            expand_px=exp_px,
            image_sizes=image_sizes,
        )
    return fuse_wbf(
        srcs,
        iou_thr=iou_thr,
        conf_thr=conf_thr,
        conf_type=str(conf_type if conf_type is not None else defaults.get("conf_type", "avg")),
        count_norm=_as_bool(
            count_norm if count_norm is not None else defaults.get("count_norm", True),
            "count_norm",
        ),
        max_det=max_det,
        source_params=source_params,
        label=label,
        sample_order=sample_order,
        expand_px=exp_px,
        image_sizes=image_sizes,
    )


__all__ = [
    "ROOT",
    "DEFAULT_CONFIG_PATH",
    "DEFAULT_REGISTRY_PATH",
    "DEFAULT_USER_WEIGHT",
    "DEFAULT_IOU_THR",
    "DEFAULT_CONF_THR",
    "DEFAULT_MAX_DET",
    "DEFAULT_POST_EXPAND_PX",
    "iou",
    "expand_boxes",
    "compute_ap50",
    "fuse_union_nms",
    "fuse_wbf",
    "fuse",
    "fuse_sources",
    "load_config",
    "load_sources",
    "available_sources",
    "user_added_sources",
    "add_user_model",
    "register_user_model",
    "active_sources",
]
