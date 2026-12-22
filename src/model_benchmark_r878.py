"""r878 模型评测引擎（lib）：用户自己的模型 → 准确率 + 反应时间 + 1FPS 并发建议。

用途（用户需求原话）：
  1. 测模型「反应时间 + 准确率」，题目固定用一直在用的 56 张图（container bbox）。
  2. 测前必须先告知会消耗 token / 钱。
  3. 用户给的模型必须先跑一遍测试，再实际接入应用。
  4. 跑完用「56 张的平均处理速度」算：做视频 1 秒 1 帧需要多少并发会话 / 进程。

设计要点
  - 纯函数 + 可注入 `llm_call`：`llm_call(image_path, prompt) -> {"text", "usage", "latency_s", ...}`。
    单测用 fake llm，完全不联网。
  - `n_images=k` 取 56 张里的前 k 张（子集；k 越大越准，统计随样本量波动）。
  - 并发只影响吞吐，不影响 AP50；workers 由用户自选（1..16），推荐值仅供参考。
  - 坐标尺度自动判定：模型常回 0–1000 归一化或 0–1，按图宽高还原像素。
  - 结果里给「实际看到的预警是几秒前的画面」：lag ≈ latency + 排队等待（Erlang-C 近似）。

不做：不改 app/server.py、ui/index.html；不 commit。全部输出由调用方决定落盘位置。
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]

# 56 张题目的历史 GT（AI 预标，非人工确认；r786）。bench-pack 建好后仍以这份为坐标真值。
GT56_PATH = ROOT / "reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json"
HOLDOUT_IMG_DIR = ROOT / "data/real_ehs_independent_holdout_r785/images"
BENCH56_DIR = ROOT / "data/benchmark56"
BENCH56_IMAGES = BENCH56_DIR / "images"

N_TOTAL = 56
DEFAULT_N = 16          # 默认建议张数（成本可控，又比 8 张稳）
MAX_WORKERS_UI = 16     # UI/CLI 允许的最大并发
IOU_THRESHOLD = 0.5


class _SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """r896 MB-03：拒绝跨 scheme/host 的重定向，绝不让 Authorization 跟着 302 走。

    Python 默认 HTTPRedirectHandler 会在 cross-host redirect 后保留
    Authorization/Bearer 头（r883 P2-11 已实测）。benchmark 的 API key 不该被
    代理 / 网关 / SSO 的 302 带到另一个 host。
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if (old.scheme.lower(), old.netloc.lower()) != (new.scheme.lower(), new.netloc.lower()):
            raise urllib.error.HTTPError(
                req.full_url, code, "blocked cross-origin redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _build_benchmark_opener(*, use_proxy: bool):
    handlers = [_SameOriginRedirectHandler()]
    if not use_proxy:
        # 默认不走系统代理（国内端点直连更稳；要走代理传 use_proxy=True）
        handlers.insert(0, urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)

# 逐字沿用 r865 PROTOCOL.md §1 的统一 prompt（container-only tight），只换图。
BBOX_PROMPT = """你是实验室图像容器标注员。只输出 JSON，不要解释。
规则（container-only tight）：
- 只框独立容器——试剂瓶/烧杯/锥形瓶/烧瓶/试管/量筒/容量瓶/广口瓶/试剂罐/样品瓶等；
- 整瓶全形（瓶口/盖顶到瓶底，含盖颈）；
- 密集架/成排逐瓶一框（遮挡只露部分也给可见部分紧框）；
- 细小试管逐支细框；
- 不框：仪器（显微镜/离心机/天平/移液枪/漏斗/冷凝管/培养皿/管架/水槽）、食品/饮料容器、纸箱、手套、耗材、标签/内容物；
- 不确定的也框（confidence 低）。
输出 JSON：{"boxes":[{"xyxy":[x1,y1,x2,y2],"type":"...","confidence":0.9}]}
xyxy 用图像像素坐标（左上原点）。
"""

# 价格表（USD / 百万 token）。仅用于「测前告知」，一律以实际账单为准：
#   None = 价格未知/需用户自填 → estimate_cost 只报 token，不瞎报钱。
PRICE_TABLE: Dict[str, Dict[str, Any]] = {
    "glm-4v-flash": {"in": 0.0, "out": 0.0, "note": "智谱免费模型，钞票成本 0；仍占 token 配额"},
    "zhipu:glm-4v-flash": {"in": 0.0, "out": 0.0, "note": "智谱免费模型，钞票成本 0"},
    "qwen2.5vl:3b": {"in": 0.0, "out": 0.0, "note": "本地 ollama，免 API 费；吃本机 GPU/电"},
    "qwen3-vl:8b": {"in": 0.0, "out": 0.0, "note": "本地 ollama，免 API 费；吃本机 GPU/电"},
    # CommandCode 走自家额度，单价未公开；按实测「56 张 ≈ $0.02–0.03」给经验值。
    "deepseek/deepseek-v4.1-flash": {
        "in": None, "out": None,
        "usd_per_image": 0.00045,
        "note": "CommandCode 额度计费，单价未公开；经验值 56 张 ≈ $0.02–0.03",
    },
    "deepseek/deepseek-v4.1-flash-fast": {
        "in": None, "out": None, "usd_per_image": 0.00045,
        "note": "同上（fast 档）",
    },
}

# 常用并发档位；recommend_concurrency 会把需求向上取整到这些档位
STANDARD_WORKERS = (1, 2, 4, 6, 8, 12, 16)


# --------------------------------------------------------------------------
# 小工具
# --------------------------------------------------------------------------
def _round(v: Optional[float], nd: int = 3) -> Optional[float]:
    return None if v is None else round(float(v), nd)


def _pct(values: Sequence[float], q: float) -> Optional[float]:
    """线性插值分位数（q in [0,1]），空输入返回 None。"""
    if not values:
        return None
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return xs[0]
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    frac = pos - lo
    return xs[lo] * (1.0 - frac) + xs[hi] * frac


def _balanced_objects(text: str) -> List[str]:
    """从自由文本里抠出所有顶层 {...}，允许模型夹带解释。"""
    out: List[str] = []
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, ch in enumerate(text or ""):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    out.append(text[start:i + 1])
                    start = -1
    return out


def extract_json(text: str) -> Optional[dict]:
    """容错解析：整体 json 不行时，从后往前试顶层 {...}（最后出现的才像最终答案）。"""
    if not text:
        return None
    raw = text.strip()
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
        if isinstance(obj, list):
            return {"boxes": obj}
    except Exception:  # noqa: BLE001 - 整段带解释文本，改试顶层对象
        pass
    for candidate in reversed(_balanced_objects(raw)):
        try:
            obj = json.loads(candidate)
        except Exception:  # noqa: BLE001 - 任意解析失败都往下试
            continue
        if isinstance(obj, dict):
            return obj
        if isinstance(obj, list):
            return {"boxes": obj}
    return None


# --------------------------------------------------------------------------
# 坐标尺度：模型常回 0–1000 归一化 / 0–1 / 像素
# --------------------------------------------------------------------------
def detect_coordinate_scale(coords: Sequence[float], width: int, height: int) -> str:
    """判定一批坐标属于哪种尺度。

    返回 'pixel' | 'norm_0_1000' | 'norm_0_1' | 'out_of_range' | 'empty' | 'ambiguous'
    """
    vals = [float(v) for v in coords if v is not None]
    if not vals:
        return "empty"
    mx = max(vals)
    xmax = max(vals[0::2], default=0.0)
    ymax = max(vals[1::2], default=0.0)
    longest = max(int(width), int(height), 1)
    if mx <= 1.5:
        return "norm_0_1"
    if mx > longest:
        # 坐标超出图片边长 → 不可能是像素坐标。落在 900–1000（贴满整图）或明显按比例放大
        # （如 300px 宽的图出现 700）都判成 0–1000 归一化。
        if 900.0 <= mx <= 1000.0:
            return "norm_0_1000"
        if mx <= 1000.0 and mx / longest >= 1.15:
            return "norm_0_1000"
        return "out_of_range"
    # r896 MB-01：仅凭 mx 在 900–1000 不能判 0–1000（1920×1080 图里的像素框
    # [950,100,990,200] 最大 x=990 但 y=200）。必须两个轴的框都铺到 900+ 才当作
    # 归一化满版框；否则保持 pixel（prompt 协议要的是像素坐标）。
    if 900.0 <= mx <= 1000.0 and longest > 1000 and xmax >= 900.0 and ymax >= 900.0:
        # R11-EVAL-10 / R12-EVAL-03：逐框判「右下角像素框（四边都 ≥900）」→ 与 0–1000 归一化
        # 无法区分 → 整批 ambiguous（按 pixel 原样保留，绝不放大成整图）。混合批里只要有一个
        # 这样的框就整批不猜（之前只看整批 min(vals)，混合批仍会误判）。其余按 0–1000。
        for i in range(0, len(coords) - 3, 4):
            try:
                chunk = [float(v) for v in coords[i:i + 4] if v is not None]
            except (TypeError, ValueError):
                continue
            if len(chunk) == 4 and min(chunk) >= 900.0:
                return "ambiguous"
        return "norm_0_1000"
    return "pixel"


def to_pixel_box(xyxy: Sequence[float], width: int, height: int, scale: str) -> List[float]:
    """按判定出的尺度把框还原成像素坐标，并夹到图内。"""
    x1, y1, x2, y2 = (float(v) for v in xyxy[:4])
    if scale == "norm_0_1000":
        x1, x2 = x1 * width / 1000.0, x2 * width / 1000.0
        y1, y2 = y1 * height / 1000.0, y2 * height / 1000.0
    elif scale == "norm_0_1":
        x1, x2 = x1 * width, x2 * width
        y1, y2 = y1 * height, y2 * height
    x1 = min(max(x1, 0.0), float(width))
    x2 = min(max(x2, 0.0), float(width))
    y1 = min(max(y1, 0.0), float(height))
    y2 = min(max(y2, 0.0), float(height))
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    return [round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)]


def parse_boxes(text: str, width: int, height: int,
                scale_mode: str = "auto") -> Dict[str, Any]:
    """把模型文本解析成像素框。

    返回 {"boxes":[{xyxy,confidence,type}], "scale", "ok", "raw_error"}
    scale_mode: 'auto' | 'pixel' | 'norm_0_1000' | 'norm_0_1'
    """
    obj = extract_json(text)
    if obj is None:
        return {"boxes": [], "scale": "unknown", "ok": False,
                "raw_error": "json_parse_failed"}
    raw = obj.get("boxes")
    if raw is None:
        for key in ("box", "detections", "objects", "result"):
            if isinstance(obj.get(key), list):
                raw = obj[key]
                break
    if not isinstance(raw, list):
        return {"boxes": [], "scale": "unknown", "ok": False,
                "raw_error": "no_boxes_field"}
    coords: List[float] = []
    for item in raw:
        if isinstance(item, dict):
            for key in ("xyxy", "bbox", "box", "coords"):
                v = item.get(key)
                if isinstance(v, (list, tuple)) and len(v) >= 4:
                    try:
                        coords.extend(float(x) for x in v[:4])
                    except Exception:  # noqa: BLE001
                        pass
                    break
    scale = scale_mode if scale_mode != "auto" else detect_coordinate_scale(
        coords, width, height)
    boxes: List[Dict[str, Any]] = []
    for item in raw:
        xy = None
        if isinstance(item, dict):
            for key in ("xyxy", "bbox", "box", "coords"):
                v = item.get(key)
                if isinstance(v, (list, tuple)) and len(v) >= 4:
                    try:
                        xy = [float(x) for x in v[:4]]
                    except Exception:  # noqa: BLE001
                        xy = None
                    break
            conf = item.get("confidence", item.get("score", 0.5))
            label = item.get("type", item.get("label", "container"))
        elif isinstance(item, (list, tuple)) and len(item) >= 4:
            try:
                xy = [float(x) for x in item[:4]]
            except Exception:  # noqa: BLE001
                xy = None
            conf, label = (item[4] if len(item) > 4 else 0.5), "container"
        if xy is None:
            continue
        try:
            conf = float(conf)
        except Exception:  # noqa: BLE001
            conf = 0.5
        if conf > 1.0:          # 少数模型给 0–100
            conf = conf / 100.0 if conf <= 100.0 else 1.0
        conf = min(max(conf, 0.0), 1.0)
        px = to_pixel_box(xy, width, height, scale if scale != "out_of_range" else "pixel")
        if px[2] - px[0] < 1.0 or px[3] - px[1] < 1.0:
            continue
        boxes.append({"xyxy": px, "confidence": round(conf, 4),
                      "type": str(label)[:60] if label else "container"})
    return {"boxes": boxes, "scale": scale, "ok": True, "raw_error": None}


# --------------------------------------------------------------------------
# IoU / AP50（与 expand56_fusion_r817 / r800 同协议：conf 降序贪心 IoU>=.5，all-point 插值）
# --------------------------------------------------------------------------
def iou(a: Sequence[float], b: Sequence[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def ap50(records: Sequence[Dict[str, Any]], cls: Any = 0,
         iou_thr: float = IOU_THRESHOLD) -> Dict[str, Any]:
    """records: [{"gt": [[x1,y1,x2,y2],...], "preds": [{"xyxy":..,"conf":..,"cls":..}]}]

    返回 {"ap50","tp","gt","preds","recall","precision"}
    """
    total = sum(len(r.get("gt", [])) for r in records)
    allp: List[Dict[str, Any]] = []
    for ri, r in enumerate(records):
        for p in r.get("preds", []):
            if p.get("cls", 0) != cls:
                continue
            allp.append({"xyxy": p["xyxy"], "conf": float(p.get("conf", 0.5)), "img": ri})
    allp.sort(key=lambda p: -p["conf"])
    used = {ri: set() for ri in range(len(records))}
    flags: List[bool] = []
    tp_count = 0
    for p in allp:
        rec = records[p["img"]]
        best, best_i = 0.0, -1
        for gi, g in enumerate(rec.get("gt", [])):
            if gi in used[p["img"]]:
                continue
            v = iou(p["xyxy"], g)
            if v > best:
                best, best_i = v, gi
        if best_i >= 0 and best >= iou_thr:
            used[p["img"]].add(best_i)
            flags.append(True)
            tp_count += 1
        else:
            flags.append(False)
    tp = fp = 0
    pr: List[Tuple[float, float]] = []
    for f in flags:
        tp += 1 if f else 0
        fp += 0 if f else 1
        pr.append((tp / total if total else 0.0,
                   tp / (tp + fp) if (tp + fp) else 0.0))
    env = [0.0] * len(pr)
    mx = 0.0
    for i in range(len(pr) - 1, -1, -1):
        mx = max(mx, pr[i][1])
        env[i] = mx
    ap_val = 0.0
    prev = 0.0
    for (rec_v, _), p_v in zip(pr, env):
        ap_val += (rec_v - prev) * p_v
        prev = rec_v
    return {
        "ap50": round(ap_val, 4),
        "tp": tp_count,
        "gt": total,
        "preds": len(allp),
        "recall": round(tp_count / total, 4) if total else None,
        "precision": round(tp_count / len(allp), 4) if allp else None,
    }


# --------------------------------------------------------------------------
# 延迟 / 并发建议
# --------------------------------------------------------------------------
def latency_stats(latencies: Sequence[float]) -> Dict[str, Any]:
    xs = [float(x) for x in latencies if x is not None and float(x) >= 0]
    if not xs:
        return {"n": 0, "mean_s": None, "p50_s": None, "p95_s": None,
                "max_s": None, "min_s": None, "total_s": 0.0}
    return {
        "n": len(xs),
        "mean_s": _round(statistics.fmean(xs)),
        "p50_s": _round(_pct(xs, 0.50)),
        "p95_s": _round(_pct(xs, 0.95)),
        "max_s": _round(max(xs)),
        "min_s": _round(min(xs)),
        "total_s": _round(sum(xs)),
    }


def _erlang_c_waits(workers: int, arrival_per_s: float, service_s: float) -> Optional[float]:
    """M/M/N 排队等待（秒）。返回 None 表示系统不稳定（需求超过容量，队列无界）。

    A = 到达率 × 服务时间（爱尔兰）；C = Erlang-C 概率；Wq = C * L / (N - A)
    """
    if workers <= 0 or service_s <= 0 or arrival_per_s <= 0:
        return 0.0
    a = arrival_per_s * service_s          # 需要的等效并发（爱尔兰）
    if a >= workers:                        # ρ>=1，排队不收敛
        return None
    # Erlang-C
    term = 1.0
    total = 1.0
    for k in range(1, workers):
        term *= a / k
        total += term
    term_n = term * a / workers             # a^N / N!
    c = (term_n * workers / (workers - a)) / (
        total + term_n * workers / (workers - a))
    return c * service_s / (workers - a)


def recommend_concurrency(latencies: Sequence[float], target_fps: float = 1.0,
                          safety: float = 1.5,
                          standard: Sequence[int] = STANDARD_WORKERS,
                          max_workers: int = MAX_WORKERS_UI) -> Dict[str, Any]:
    """按平均延迟算「1 秒 1 帧」要多少并发。

    例：avg 6s、safety 1.5 → 需求 9 → 向上取整到常用档位 12。
    返回的 recommended_workers 只是建议，用户可自行改（1..16）。
    """
    stats = latency_stats(latencies)
    avg = stats["mean_s"]
    if not avg:
        return {
            "avg_latency_s": avg or 0.0,
            "p50_latency_s": stats["p50_s"],
            "p95_latency_s": stats["p95_s"],
            "target_fps": target_fps,
            "safety": safety,
            "required_workers": 0,
            "recommended_workers": 1,
            "min_workers_for_1fps": 1,
            "expected_fps_at_workers": None,
            "note": "没有可用延迟样本（全失败或未跑），给最小值 1，需重测",
        }
    required_raw = avg * target_fps * safety
    required = max(1, int(math.ceil(required_raw - 1e-9)))
    recommended = max(1, min(int(max_workers), next(
        (w for w in standard if w >= required), max(standard))))
    min_workers = max(1, int(math.ceil(avg * target_fps - 1e-9)))
    capped = required > max_workers
    return {
        "avg_latency_s": avg,
        "p50_latency_s": stats["p50_s"],
        "p95_latency_s": stats["p95_s"],
        "target_fps": target_fps,
        "safety": safety,
        "required_workers": required,
        "required_workers_uncapped": required,
        "recommended_workers": recommended,
        "min_workers_for_1fps": min_workers,
        "expected_fps_at_workers": _round(recommended / avg, 6),
        "capped_by_max_workers": capped,
        "note": (
            f"平均 {avg}s/次 × {target_fps}FPS × 安全系数 {safety} ≈ 需 {required_raw:.1f} 个并发 → "
            f"取整到 {recommended}" + ("（已触到上限 %d，实际达不到 1FPS）" % max_workers if capped else "")
        ),
    }


def alert_lag(latencies: Sequence[float], workers: int,
              target_fps: float = 1.0) -> Dict[str, Any]:
    """用户实际看到的预警是几秒前的画面：lag ≈ latency + 排队等待。

    1FPS 到达、workers 个并发槽位；队列等待用 M/M/N（Erlang-C）近似。
    返回 p50 / p95 两种视角（p50 用中位延迟，p95 用 p95 延迟），并给饱和标记。
    """
    stats = latency_stats(latencies)
    if not stats["n"]:
        return {"p50_s": None, "p95_s": None, "workers": workers,
                "method": "erlang_c_mmN", "saturated": True,
                "note": "无延迟样本"}
    w = max(1, int(workers))
    out = {"workers": w, "method": "erlang_c_mmN（1FPS 到达，排队等待用 Erlang-C 近似）",
           "saturated": False, "target_fps": target_fps}
    for label, key in (("p50", "p50_s"), ("p95", "p95_s")):
        lat = stats[key]
        wq = _erlang_c_waits(w, target_fps, lat) if lat else 0.0
        if wq is None:
            out[f"{label}_s"] = None
            out[f"{label}_saturated"] = True
            out["saturated"] = True
        else:
            out[f"{label}_s"] = _round(lat + wq)
            out[f"{label}_saturated"] = False
            out[f"{label}_queue_wait_s"] = _round(wq)
    out["note"] = ("当前 workers 不够：按中位/最差延迟算都会持续排队，lag 收敛不了；请加大 workers 或降帧率"
                   if out["saturated"] else "lag = 单次延迟 + 排队等待")
    return out


def per_frame_seconds(latencies: Sequence[float], workers: int) -> Dict[str, Optional[float]]:
    """把总延迟按并发摊到「每帧」：per_frame = latency / workers（=1/吞吐）。"""
    stats = latency_stats(latencies)
    w = max(1, int(workers))
    return {
        "mean": _round((stats["mean_s"] or 0.0) / w) if stats["n"] else None,
        "p50": _round((stats["p50_s"] or 0.0) / w) if stats["n"] else None,
        "p95": _round((stats["p95_s"] or 0.0) / w) if stats["n"] else None,
    }


def processing_fps(latencies: Sequence[float], workers: int) -> Optional[float]:
    stats = latency_stats(latencies)
    if not stats["n"] or not stats["mean_s"]:
        return None
    return _round(max(1, int(workers)) / stats["mean_s"], 3)


# --------------------------------------------------------------------------
# 费用 / 耗时预估（测前必须先告知用户）
# --------------------------------------------------------------------------
def _model_price(model: Optional[str]) -> Dict[str, Any]:
    if not model:
        return {"known": False, "in": None, "out": None, "usd_per_image": None,
                "note": "未指定模型，价格未知 → 只报 token，不报钱"}
    key = str(model).strip()
    if key in PRICE_TABLE:
        row = dict(PRICE_TABLE[key])
        known = row.get("in") is not None or row.get("usd_per_image") is not None
        return {"known": known, "name": key, **row}
    low = key.lower()
    for k, v in PRICE_TABLE.items():
        if low == k.lower() or low.startswith(k.lower()):
            return {"known": v.get("in") is not None or v.get("usd_per_image") is not None,
                    "name": k, **v}
    return {"known": False, "name": key, "in": None, "out": None,
            "usd_per_image": None,
            "note": "价格表里没有这个模型 → 请用 --price-in/--price-out（USD/百万 token）自填，或只看 token"}


def estimate_cost(n_images: int = N_TOTAL, model: Optional[str] = None,
                  workers: int = 1, avg_latency_s: Optional[float] = None,
                  in_tokens_per_image: int = 1000,
                  out_tokens_range: Tuple[int, int] = (500, 1000),
                  usd_per_mtok_in: Optional[float] = None,
                  usd_per_mtok_out: Optional[float] = None,
                  safety: float = 1.5,
                  target_fps: float = 1.0,
                  tokens_measured: bool = False) -> Dict[str, Any]:
    """静态估算：token + 费用区间 + 耗时（按 workers）。价格一律「以实际计费为准」。

    avg_latency_s 为空时用经验值（VLM 单图 4–8s）给耗时区间。
    """
    n = max(0, int(n_images))
    w = max(1, int(workers))
    price = _model_price(model)
    p_in = usd_per_mtok_in if usd_per_mtok_in is not None else price.get("in")
    p_out = usd_per_mtok_out if usd_per_mtok_out is not None else price.get("out")
    # r896 MB-07：跑完拿到实测 token 时，钱必须和 cost_tracker 台账用同一份
    # configs/model_prices_r885.json 的 token 单价（deepseek PRICE_TABLE 只有每图经验价）。
    if tokens_measured and p_in is None and p_out is None and model:
        try:
            _ct = _load_cost_tracker()
            if _ct is None:
                raise ImportError("cost_tracker_r885 unavailable")
            _row = _ct._resolve_price(str(model), _ct.load_price_table())
            _ti, _to = _row.get("input_usd_per_1m"), _row.get("output_usd_per_1m")
            if (isinstance(_ti, (int, float)) and not isinstance(_ti, bool)
                    and isinstance(_to, (int, float)) and not isinstance(_to, bool)):
                p_in, p_out = float(_ti), float(_to)
        except Exception:  # noqa: BLE001 - 取不到台账价时保留原经验估算
            pass
    out_lo, out_hi = (int(out_tokens_range[0]), int(out_tokens_range[1]))
    in_total = n * int(in_tokens_per_image)
    tokens = {
        "n_images": n,
        "in_per_image": int(in_tokens_per_image),
        "out_per_image_range": [out_lo, out_hi],
        "in_total": in_total,
        "out_total_range": [n * out_lo, n * out_hi],
        "total_range": [in_total + n * out_lo, in_total + n * out_hi],
        # R5-B-02：显式标记 token 是否为实测（价格未知时 basis 不含"按实测 token"，CLI 不能据此判断）
        "tokens_measured": bool(tokens_measured),
        "note": "token 估算按 prompt+图 ≈1000 in、JSON 输出 ≈500–1000 out/张；实际以 provider 账单为准",
    }
    cost: Dict[str, Any] = {"price_known": bool(price.get("known") or p_in is not None),
                            "currency": "USD"}
    if p_in is not None and p_out is not None:
        lo = in_total / 1e6 * p_in + n * out_lo / 1e6 * p_out
        hi = in_total / 1e6 * p_in + n * out_hi / 1e6 * p_out
        cost.update({"usd_low": round(lo, 5), "usd_high": round(hi, 5),
                     "usd_mid": round((lo + hi) / 2, 5),
                     "usd_per_image_range": [round(lo / n, 6) if n else 0.0,
                                             round(hi / n, 6) if n else 0.0],
                     "basis": (f"in ${p_in}/Mtok, out ${p_out}/Mtok"
                               + ("（按实测 token）" if tokens_measured else "")
                               + ("（免费模型，钞票成本 0，只占配额）" if p_in == 0 and p_out == 0 else "")),
                     "note": price.get("note", "以实际计费为准")})
    elif price.get("usd_per_image") is not None:
        cpu = float(price["usd_per_image"])
        cost.update({"usd_low": round(n * cpu * 0.8, 5), "usd_high": round(n * cpu * 1.2, 5),
                     "usd_mid": round(n * cpu, 5),
                     "usd_per_image_range": [round(cpu * 0.8, 6), round(cpu * 1.2, 6)],
                     "basis": f"经验单价 ${cpu}/张 ±20%",
                     "note": price.get("note", "以实际计费为准")})
    else:
        cost.update({"usd_low": None, "usd_high": None, "usd_mid": None,
                     "usd_per_image_range": None,
                     "basis": "价格未知 → 不估钱",
                     "note": price.get("note", "以实际计费为准；可用 --price-in/--price-out 指定")})
    cost["disclaimer"] = "估算仅供参考，最终以 provider 实际账单为准；测前请先告知用户会消耗 token/费用"
    # 耗时
    if avg_latency_s is not None:
        lat_lo = lat_hi = float(avg_latency_s)
        lat_basis = "实测单次延迟"
    else:
        lat_lo, lat_hi = 4.0, 8.0
        lat_basis = "经验区间 4–8s/张（未实测，跑 pilot 可校准）"
    wall_lo = math.ceil(n * lat_lo / w)
    wall_hi = math.ceil(n * lat_hi / w)
    timing = {
        "workers": w,
        "avg_latency_s_range": [lat_lo, lat_hi],
        "latency_basis": lat_basis,
        "wall_seconds_range": [wall_lo, wall_hi],
        "wall_human_range": [_human_s(wall_lo), _human_s(wall_hi)],
        "worst_case_seconds": math.ceil(n * lat_hi / w * safety),
        "worst_case_human": _human_s(math.ceil(n * lat_hi / w * safety)),
        "worst_case_note": f"最坏情况 = 全部按 {lat_hi}s/张 × 安全系数 {safety}（超时/重试未计）",
        "sequential_seconds": math.ceil(n * lat_hi),
    }
    fps_needed = target_fps
    return {"tokens": tokens, "cost": cost, "time": timing,
            "target_fps": fps_needed,
            "model": price.get("name", model),
            "note": "测前告知价：token 是硬成本，钱以账单为准，耗时按 workers 摊"}


def _human_s(sec: Optional[float]) -> str:
    if sec is None:
        return "-"
    sec = float(sec)
    if sec < 60:
        return f"{sec:.0f} 秒"
    if sec < 3600:
        return f"{sec / 60:.1f} 分钟"
    return f"{sec / 3600:.1f} 小时"


# --------------------------------------------------------------------------
# 题目加载：56 张（前 k 张）
# --------------------------------------------------------------------------
def load_bench(n_images: int = N_TOTAL, root: Path = ROOT,
               prefer_bench56: bool = True) -> Dict[str, Any]:
    """加载 56 张题目（image + container GT）。返回 {"items": [...], "source": str, ...}

    items[i] = {"sample_id", "image", "width", "height",
                "gt_container": [[x1,y1,x2,y2]...], "gt_heat": [...]}
    n_images 取前 k 张（k <= 56）。前 k 张是 56 张的子集，k 越大统计越稳。
    """
    n = max(1, min(int(n_images), N_TOTAL))
    gt_path = path_join_safe(GT56_PATH, Path(root)) or GT56_PATH
    items: List[Dict[str, Any]] = []
    source = ""
    # 优先用 bench-pack 建好的 data/benchmark56（若存在且有 GT），否则用 r786 原始 GT。
    bench_gt = None
    if prefer_bench56:
        for name in ("benchmark.json", "gt.json", "boxes.json", "gt_boxes.json"):
            cand = Path(root) / "data/benchmark56" / name
            if cand.exists():
                bench_gt = cand
                break
    raw = None
    if bench_gt is not None:
        try:
            raw = json.loads(bench_gt.read_text(encoding="utf-8-sig"))
            source = str(bench_gt)
        except Exception:  # noqa: BLE001
            raw = None
    if raw is None:
        raw = json.loads(gt_path.read_text(encoding="utf-8-sig"))
        source = str(gt_path)
    # R2-SEVAL-03：顶层 list 的 bench JSON 不能先调 .get（旧代码对 list 直接 AttributeError）。
    raw_items = raw.get("items", []) if isinstance(raw, Mapping) else (raw if isinstance(raw, list) else [])
    for it in raw_items:
        if not isinstance(it, Mapping):
            continue
        sid = it.get("sample_id") or it.get("sid") or it.get("id")
        img = it.get("image") or it.get("image_path") or it.get("path") or ""
        if not sid or not img:
            continue
        if not os.path.isabs(img):
            img = str((Path(root) / img).resolve())
        boxes = it.get("boxes") or it.get("gt_boxes") or []
        gt_c, gt_h = [], []
        for b in boxes:
            xy = b.get("xyxy") if isinstance(b, dict) else b
            if not xy or len(xy) < 4:
                continue
            label = (b.get("label") if isinstance(b, dict) else None) or "container"
            (gt_c if str(label) == "container" else gt_h).append([float(v) for v in xy[:4]])
        items.append({
            "sample_id": sid,
            "image": img,
            "width": int(it.get("width") or 0),
            "height": int(it.get("height") or 0),
            "gt_container": gt_c,
            "gt_heat": gt_h,
        })
        if len(items) >= n:
            break
    if not items:
        raise RuntimeError(f"题目加载失败：{source} 没有可用 item")
    return {
        "items": items,
        "source": source,
        "n_requested": n,
        "n_loaded": len(items),
        "n_total_available": N_TOTAL,
        "is_subset": len(items) < N_TOTAL,
        "subset_note": (
            f"只用了前 {len(items)} 张（56 张的子集）；k 越大越准，"
            f"小样本的 AP50 与延迟统计会波动，推荐用 56 张全测拿稳定的并发建议"
            if len(items) < N_TOTAL else "56 张全量"),
    }


def path_join_safe(p: Path, root: Path) -> Optional[Path]:
    try:
        return Path(root) / p.relative_to(ROOT)
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------
# 真实模型调用（OpenAI 兼容 / 智谱 / ollama），可注入替换
# --------------------------------------------------------------------------
def _load_dotenv(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:  # noqa: BLE001
        return {}
    return out


def image_to_b64_jpeg(image_path, max_side: int = 1024, quality: int = 85) -> Tuple[str, str]:
    """按协议把图缩到最长边 <= max_side 的 JPEG q85，返回 (b64, mime)。无 PIL 时原图直传。"""
    path = Path(image_path)
    raw = path.read_bytes()
    try:
        from PIL import Image  # 延迟导入：算 AP50 / 单测不需要 PIL
        img = Image.open(io.BytesIO(raw))
        img = img.convert("RGB")
        w, h = img.size
        longest = max(w, h)
        if longest > max_side:
            sc = max_side / float(longest)
            img = img.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        return base64.b64encode(buf.getvalue()).decode("ascii"), "image/jpeg"
    except Exception:  # noqa: BLE001 - 没装 PIL / 解码失败 → 原图
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        return base64.b64encode(raw).decode("ascii"), mime


def build_llm_call(model: Optional[str] = None, base_url: Optional[str] = None,
                   api_key: Optional[str] = None,
                   api_key_env: str = "SAFETY_LLM_API_KEY",
                   image_format: Optional[str] = None,
                   timeout: float = 90.0, temperature: float = 0.0,
                   max_side: int = 1024, root: Path = ROOT,
                   use_proxy: bool = False) -> Callable[[str, str], Dict[str, Any]]:
    """造一个默认 llm_call（OpenAI 兼容 /chat/completions，图片 base64）。

    优先用显式参数，其次环境变量，最后读项目 .env。返回函数带属性 .model/.base_url。
    """
    env = _load_dotenv(Path(root) / ".env")
    model = model or os.environ.get("SAFETY_LLM_MODEL") or env.get("SAFETY_LLM_MODEL") or "glm-4v-flash"
    base_url = (base_url or os.environ.get("SAFETY_LLM_BASE_URL")
                or env.get("SAFETY_LLM_BASE_URL") or "https://open.bigmodel.cn/api/paas/v4")
    key = (api_key or os.environ.get(api_key_env) or env.get(api_key_env)
           or os.environ.get("SAFETY_LLM_API_KEY") or env.get("SAFETY_LLM_API_KEY") or "")
    image_format = (image_format or os.environ.get("SAFETY_LLM_IMAGE_FORMAT")
                    or env.get("SAFETY_LLM_IMAGE_FORMAT") or "data_uri").lower()
    if not key:
        raise RuntimeError(
            f"没有 API Key：请在 .env 里配 {api_key_env}，或传 api_key/--api-key-env")
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = url + "/chat/completions"
    bare_base64 = image_format in ("base64", "raw", "bare")

    def _call(image_path: str, prompt: str) -> Dict[str, Any]:
        import urllib.error
        import urllib.request
        t0 = time.perf_counter()
        b64, mime = image_to_b64_jpeg(image_path, max_side=max_side)
        img_url = b64 if bare_base64 else f"data:{mime};base64,{b64}"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": img_url}},
            ]}],
            "temperature": temperature,
        }
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {key}"})
        out: Dict[str, Any] = {"text": "", "usage": None, "latency_s": None,
                               "model": model, "error": None}
        try:
            # r896 MB-03：无论是否 use_proxy，都经同源 redirect 校验（默认 opener
            # 的 HTTPRedirectHandler 会保留 Authorization）。
            resp_ctx = _build_benchmark_opener(use_proxy=use_proxy).open(req, timeout=timeout)
            with resp_ctx as resp:
                data = json.loads(resp.read().decode("utf-8"))
            out["text"] = (((data.get("choices") or [{}])[0].get("message") or {})
                           .get("content") or "")
            out["usage"] = data.get("usage")
        except urllib.error.HTTPError as err:
            body = ""
            try:
                body = err.read().decode("utf-8", "replace")[:300]
            except Exception:  # noqa: BLE001
                pass
            out["error"] = f"HTTP {err.code}: {body}"
        except Exception as err:  # noqa: BLE001 - 网络/解析异常统一记录，不中断整轮
            out["error"] = f"{type(err).__name__}: {err}"
        out["latency_s"] = round(time.perf_counter() - t0, 3)
        return out

    _call.model = model          # type: ignore[attr-defined]
    _call.base_url = base_url    # type: ignore[attr-defined]
    return _call


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
def run_model_benchmark(llm_call: Callable[[str, str], Dict[str, Any]],
                        images: Optional[Sequence[Dict[str, Any]]] = None,
                        gt: Optional[Sequence[Dict[str, Any]]] = None,
                        n_images: int = N_TOTAL,
                        workers: int = 1,
                        on_progress: Optional[Callable[[int, int, Dict[str, Any]], None]] = None,
                        model_name: str = "",
                        prompt: str = BBOX_PROMPT,
                        target_fps: float = 1.0,
                        safety: float = 1.5,
                        max_workers: int = MAX_WORKERS_UI,
                        keep_items: bool = True,
                        root: Path = ROOT,
                        budget_guard: Optional[Callable[[], Optional[str]]] = None) -> Dict[str, Any]:
    """跑一遍测试：每张图调用户模型 → 解析框 → 算 AP50 + 延迟/ token / 并发建议。

    images 为空时自动 load_bench(n_images)。gt 可单独给（与 images 同序、同长度）。
    llm_call(image_path, prompt) -> {"text", "usage", "latency_s", "error"}。
    """
    if images is None:
        bench = load_bench(n_images=n_images, root=root)
        images = bench["items"]
        bench_meta = {k: bench[k] for k in
                      ("source", "n_requested", "n_loaded", "n_total_available",
                       "is_subset", "subset_note")}
    else:
        images = list(images)[:max(1, int(n_images))] if n_images else list(images)
        bench_meta = {"source": "caller", "n_requested": len(images),
                      "n_loaded": len(images), "n_total_available": N_TOTAL,
                      "is_subset": len(images) < N_TOTAL,
                      "subset_note": f"调用方给了 {len(images)} 张"}
    if gt is not None:
        gt = list(gt)
        if len(gt) != len(images):
            # r896 MB-11：zip 会静默取短，把多出的图丢掉还报 n_images=更小。
            raise ValueError(
                f"gt 数量（{len(gt)}）必须与 images 数量（{len(images)}）一致；"
                "否则会在不报错的情况下截断样本。"
            )
        images = [dict(it, gt_container=(g.get("gt_container")
                                        if isinstance(g, dict) else []) or
                       it.get("gt_container", []))
                  for it, g in zip(images, gt)]
    if not model_name:
        model_name = getattr(llm_call, "model", "") or "injected_llm"
    w = max(1, min(int(workers), 64))
    total = len(images)
    results: List[Dict[str, Any]] = [{} for _ in range(total)]

    def _one(idx: int) -> None:
        it = images[idx]
        img = it["image"]
        blocked = None
        if budget_guard is not None:
            try:
                blocked = budget_guard()
            except Exception as err:  # noqa: BLE001 - 预算检查失败也不能放任继续花钱
                blocked = f"budget_check_error: {type(err).__name__}: {err}"
        t0 = time.perf_counter()
        if blocked:
            # r896 CT-01：每个 worker 取下一张、真正发请求之前先过预算门。
            # 这里记 error 但不调 llm_call，也就不会产生 provider 费用。
            resp = {"text": "", "error": f"budget_exhausted: {blocked}", "latency_s": 0.0}
            wall = 0.0
        else:
            try:
                resp = llm_call(img, prompt) or {}
            except Exception as err:  # noqa: BLE001 - 单张失败不炸整轮
                resp = {"text": "", "error": f"{type(err).__name__}: {err}", "latency_s": None}
        wall = time.perf_counter() - t0
        lat = resp.get("latency_s")
        if lat is not None:
            try:
                lat = float(lat)
            except (TypeError, ValueError):
                # r896 MB-10：一个脏 latency 字段不能把整轮评测/已花钱的结果弄丢。
                lat = wall
        else:
            lat = wall
        width = int(it.get("width") or 0)
        height = int(it.get("height") or 0)
        if not width or not height:
            try:
                from PIL import Image
                with Image.open(img) as im:
                    width, height = im.size
            except Exception:  # noqa: BLE001
                width, height = 1000, 1000
        parsed = parse_boxes(resp.get("text") or "", width, height)
        usage = resp.get("usage") or {}
        results[idx] = {
            "sample_id": it.get("sample_id") or it.get("sid") or f"item_{idx}",
            "latency_s": round(lat, 3),
            "wall_s": round(wall, 3),
            "error": resp.get("error"),
            "text_len": len(resp.get("text") or ""),
            "usage": usage if isinstance(usage, dict) else None,
            "boxes": parsed["boxes"],
            "scale": parsed["scale"],
            # r896 MB-02：空 boxes 是合法的“这张图没容器”，不是解析失败。
            "parse_ok": bool(parsed["ok"]),
            "parse_error": parsed["raw_error"] if not parsed["ok"] else None,
            "n_pred": len(parsed["boxes"]),
            "gt_container": it.get("gt_container", []),
            "budget_blocked": bool(blocked) or
                              ("budget_exhausted" in str(resp.get("error") or "").lower()) or
                              ("BudgetExhausted" in str(resp.get("error") or "")),
        }
        if on_progress:
            try:
                on_progress(idx + 1, total, results[idx])
            except Exception:  # noqa: BLE001 - 进度回调失败不影响评测
                pass

    t_start = time.perf_counter()
    if w <= 1:
        for i in range(total):
            _one(i)
    else:
        with ThreadPoolExecutor(max_workers=w) as pool:
            list(pool.map(_one, range(total)))
    wall_s = time.perf_counter() - t_start
    budget_blocked = [r for r in results if r.get("budget_blocked")]

    ok = [r for r in results if r and not r.get("error")]
    latencies = [r["latency_s"] for r in ok if r.get("latency_s") is not None]
    # 失败请求也占时间：它们进入 all_requests，也进入并发/滞后/吞吐的容量口径。
    # r896 MB-08：旧版只用成功 latencies 做推荐，超时/失败越多反而推荐越乐观。
    all_latencies = [r["latency_s"] for r in results
                     if r.get("latency_s") is not None and not r.get("budget_blocked")]
    capacity_latencies = list(all_latencies)
    capacity_failures = sum(1 for r in results
                            if r.get("error") and not r.get("budget_blocked"))
    parse_ok = [r for r in ok if r.get("parse_ok")]
    records = [{"gt": r.get("gt_container", []),
                "preds": [{"xyxy": b["xyxy"], "conf": b["confidence"], "cls": 0}
                          for b in r.get("boxes", [])]}
               for r in results]
    acc = ap50(records, cls=0)
    acc.update({
        "parse_ok": len(parse_ok),
        "parse_rate": round(len(parse_ok) / total, 4) if total else None,
        "failed_requests": total - len(ok),
        "n_images": total,
        "avg_preds_per_image": round(sum(r.get("n_pred", 0) for r in results) / total, 2)
        if total else None,
        "detected_scales": _count([r.get("scale") for r in results]),
        "prompt": "r865 PROTOCOL §1 container-only tight（逐字）",
        "note": "GT 是 AI 预标（r786），非人工确认；诊断用，不是验收",
    })

    tk_in = tk_out = tk_total_only = 0
    n_with_usage = 0
    # r896 MB-04：错误响应也可能已经计费并带回 usage；token/钱统计按收到 usage
    # 的全部结果累加，ok 列表只用于成功率 / 成功率相关统计。
    for r in results:
        u = r.get("usage") or {}
        if not isinstance(u, dict) or not u:
            continue
        n_with_usage += 1
        _p = int(u.get("prompt_tokens") or u.get("input_tokens") or 0)
        _c = int(u.get("completion_tokens") or u.get("output_tokens") or 0)
        tk_in += _p
        tk_out += _c
        if _p + _c == 0:
            tk_total_only += int(u.get("total_tokens") or 0)  # R11-EVAL-04
    tk_total = tk_in + tk_out + tk_total_only
    tokens = {
        "prompt_tokens": tk_in, "completion_tokens": tk_out,
        "total_tokens": tk_total, "total_only_tokens": tk_total_only,
        "n_with_usage": n_with_usage,
        "n_images": total,
        "per_image_tokens": (round(tk_total / n_with_usage, 1)
                             if n_with_usage else (round(tk_total / total, 1) if total else None)),
        "note": "token 按所有带回 usage 的结果累计（含 error 响应）；provider 没回 usage 时为 0，实际以账单为准",
    }

    lat_stats = latency_stats(latencies)
    capacity_stats = latency_stats(capacity_latencies)
    conc = recommend_concurrency(capacity_latencies, target_fps=target_fps,
                                 safety=safety, max_workers=max_workers)
    lag = alert_lag(capacity_latencies, workers=w, target_fps=target_fps)
    pfs = per_frame_seconds(capacity_latencies, workers=w)
    fps_at_w = processing_fps(capacity_latencies, workers=w)
    # R12-EVAL-04 / R13-EVAL-02：total-only 拆分未知，不能全当 input 单点计价。
    # 拆分部分（prompt/completion）按实测；total-only 部分按 [total*min(in,out), total*max(in,out)] 区间。
    if n_with_usage:
        _cost_in_per = int(tk_in / n_with_usage)
        _val_out = int(tk_out / n_with_usage)
        _cost_out_range = (max(1, _val_out - 100), _val_out + 100) if _val_out > 0 else (0, 0)
    else:
        _cost_in_per, _cost_out_range = 1000, (500, 1000)
    _cost_measured = bool(n_with_usage) and tk_total_only == 0
    _price_kwargs: Dict[str, float] = {}
    if n_with_usage and tk_total_only > 0:
        _bounds = _total_only_price_bounds(int(tk_total_only), model_name)
        if _bounds is not None:
            _price_kwargs = {"usd_per_mtok_in": _bounds[0], "usd_per_mtok_out": _bounds[1]}
    cost = estimate_cost(n_images=total, model=model_name, workers=w,
                         avg_latency_s=lat_stats["mean_s"],
                         in_tokens_per_image=_cost_in_per,
                         out_tokens_range=_cost_out_range,
                         safety=safety, target_fps=target_fps,
                         tokens_measured=_cost_measured, **_price_kwargs)
    if n_with_usage and tk_total_only > 0:
        _apply_total_only_cost_range(cost, int(tk_total_only), model_name, total)

    p50_lag = lag.get("p50_s")
    p95_lag = lag.get("p95_s")
    if p50_lag is None:
        lag_sentence = "当前 workers 连中位延迟都扛不住，会持续排队（预警会越来越晚），建议加并发或降帧率"
    elif p95_lag is None:
        lag_sentence = (f"你看到的预警约 {p50_lag} 秒前的画面；"
                        f"最差情况（p95）当前并发扛不住，会排队")
    else:
        lag_sentence = (f"你看到的预警约 {p50_lag} 秒前的画面（最差约 {p95_lag} 秒前）")
    human = (
        f"当前 workers={w}：平均每次识别 {lat_stats['mean_s']} 秒，"
        f"摊到每帧约 {pfs.get('mean') if pfs.get('mean') is not None else '-'} 秒 ≈ "
        f"{fps_at_w if fps_at_w is not None else '-'} FPS；{lag_sentence}"
    )

    out: Dict[str, Any] = {
        "schema": "model-benchmark-r878-v1",
        "model": model_name,
        "workers_used": w,
        "n_images": total,
        "bench": bench_meta,
        "accuracy": acc,
        "latency": {**lat_stats, "all_requests": latency_stats(all_latencies),
                    "unit": "秒/次（单图单请求）"},
        "capacity_latency_source": "all_attempts",
        "capacity_advice": {
            "latency_source": "all_attempts",
            "failed_requests": capacity_failures,
            "mean_s": capacity_stats["mean_s"],
            "warning": (
                f"本次有 {capacity_failures} 个失败/超时请求；并发、滞后与吞吐建议已按全部尝试的耗时计算"
                if capacity_failures else ""
            ),
        },
        "tokens": tokens,
        "wall_s": round(wall_s, 2),
        "wall_human": _human_s(wall_s),
        "concurrency": conc,
        "recommended_workers": conc["recommended_workers"],
        "min_workers_for_1fps": conc["min_workers_for_1fps"],
        "per_frame_seconds": pfs,
        "processing_fps_at_workers": fps_at_w,
        "alert_lag_seconds": lag,
        "cost_estimate": cost,
        "budget_exhausted": bool(budget_blocked),
        "budget_blocked_calls": len(budget_blocked),
        "budget_exhausted_message": (
            next((str(r.get("error") or "") for r in budget_blocked if r.get("error")), "")
            if budget_blocked else ""),
        "human_summary": human,
        "limits": [
            "GT 是 AI 预标（merged_boxes_r786），非人工确认，也不是验收标准。",
            "AP50 与 workers 无关；workers 只影响吞吐/排队，测得越接近真实并发越准。",
            "推荐并发只是建议，用户可自行改（1–16）；改小会排队、改大可能被 provider 限流。",
            "延迟含网络与 provider 排队；同一模型不同时段会波动。",
            "token/钱以 provider 实际账单为准。",
        ],
    }
    if keep_items:
        out["items"] = [
            {k: r.get(k) for k in ("sample_id", "latency_s", "wall_s", "error",
                                   "n_pred", "scale", "parse_ok", "parse_error",
                                   "usage", "boxes", "budget_blocked")}
            for r in results
        ]
    return out


def _load_cost_tracker():
    """R16-01：CLI 入口 sys.path 可能只有 ROOT（没有 src）→ 两种 import 都试，返回模块或 None。"""
    try:
        import cost_tracker_r885 as _ct
        return _ct
    except ImportError:
        try:
            from src import cost_tracker_r885 as _ct
            return _ct
        except ImportError:
            return None


def _total_only_price_bounds(tk_total_only: int, model_name: str):
    """台账里该模型的 (input, output) 单价；取不到返回 None。"""
    try:
        _ctr = _load_cost_tracker()
        if _ctr is None:
            raise ImportError("cost_tracker_r885 unavailable")
        _ov = _ctr.estimate_cost({"total_tokens": int(tk_total_only)}, model_name)
        _pr = (_ov or {}).get("price") or {}
        pin = _pr.get("input_usd_per_1m"); pout = _pr.get("output_usd_per_1m")
        if (isinstance(pin, (int, float)) and not isinstance(pin, bool)
                and isinstance(pout, (int, float)) and not isinstance(pout, bool)):
            return float(pin), float(pout)
    except Exception:  # noqa: BLE001
        pass
    return None


def _apply_total_only_cost_range(cost: Dict[str, Any], tk_total_only: int, model_name: str,
                                 n_images: int, price_bounds=None) -> None:
    """R13-EVAL-02 / R14-EVAL-03：total-only token 的保守成本区间（in/out 拆分未知）。
    区间 = [total*min(in,out), total*max(in,out)]；并把 total-only 数补进 tokens.total_range。"""
    if tk_total_only <= 0 or not isinstance(cost, dict):
        return
    _cd = cost.get("cost") if isinstance(cost.get("cost"), dict) else None
    _ctok = cost.get("tokens") if isinstance(cost.get("tokens"), dict) else None
    if _ctok is not None:
        _ctok["total_only_tokens"] = int(tk_total_only)
        _tr = _ctok.get("total_range")
        if isinstance(_tr, (list, tuple)) and len(_tr) == 2:
            _ctok["total_range"] = [_tr[0] + int(tk_total_only), _tr[1] + int(tk_total_only)]
        _ctok["note"] = str(_ctok.get("note") or "") + "；total-only token 已计入 total_range（拆分未知）"
    if _cd is None or _cd.get("usd_low") is None or _cd.get("usd_high") is None:
        return
    _bounds = price_bounds if price_bounds is not None else _total_only_price_bounds(tk_total_only, model_name)
    if _bounds is None:
        return
    pin, pout = _bounds
    _lo_add = tk_total_only * min(pin, pout) / 1e6
    _hi_add = tk_total_only * max(pin, pout) / 1e6
    _cd["usd_low"] = round(_cd["usd_low"] + _lo_add, 5)
    _cd["usd_high"] = round(_cd["usd_high"] + _hi_add, 5)
    _cd["usd_mid"] = round((_cd["usd_low"] + _cd["usd_high"]) / 2.0, 5)
    if n_images:
        _cd["usd_per_image_range"] = [round(_cd["usd_low"] / n_images, 6),
                                      round(_cd["usd_high"] / n_images, 6)]
    _cd["basis"] = (str(_cd.get("basis") or "")
                    + f"；另含 total-only {int(tk_total_only)} token（拆分未知，按 in/out 单价区间计）")
    _cd["total_only_tokens"] = int(tk_total_only)


def _count(values: Iterable[Any]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in values:
        k = str(v)
        out[k] = out.get(k, 0) + 1
    return out


# --------------------------------------------------------------------------
# pilot → 全量
# --------------------------------------------------------------------------
def run_with_pilot(llm_call: Callable[[str, str], Dict[str, Any]],
                   n_images: int = N_TOTAL, pilot_images: int = 1,
                   workers: int = 1, target_fps: float = 1.0,
                   safety: float = 1.5, model_name: str = "",
                   on_progress: Optional[Callable[[int, int, Dict[str, Any]], None]] = None,
                   max_workers: int = MAX_WORKERS_UI,
                   root: Path = ROOT,
                   before_full: Optional[Callable[[Dict[str, Any]], Any]] = None) -> Dict[str, Any]:
    """先用 1 张 pilot 量单张延迟/token（校准预估），再跑全量 n 张。

    r896：pilot 的响应会被全量复用（同一张图不重复调模型）；``before_full(pre_est)``
    在花全量钱之前收到基于 pilot 的 ``pre_run_estimate``，返回 False 可只停在 pilot。
    """
    bench = load_bench(n_images=n_images, root=root)
    items = bench["items"]
    pilot_n = max(1, min(int(pilot_images), len(items)))
    raw_llm_call = llm_call
    pilot_cache: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def _capture(image_path: str, prompt: str) -> Dict[str, Any]:
        resp = raw_llm_call(image_path, prompt)
        pilot_cache[(str(image_path), prompt)] = resp
        return resp

    pilot = run_model_benchmark(_capture, images=items[:pilot_n], n_images=pilot_n,
                               workers=1, model_name=model_name, target_fps=target_fps,
                               safety=safety, max_workers=max_workers, root=root)
    pilot_avg = (pilot.get("latency") or {}).get("mean_s")
    rest = items[pilot_n:]
    pre_est = None
    if pilot_avg is not None:
        _extra = {}
        _ptok = pilot.get("tokens") or {}
        _nuse = int(_ptok.get("n_with_usage") or 0)
        _pilot_total_only = int(_ptok.get("total_only_tokens") or 0)
        if _nuse > 0:
            # R2-SEVAL-04：确认门的预估必须用 pilot 实测 token，而不是默认 1000/500-1000。
            _in = int(_ptok.get("prompt_tokens") or 0)
            _out = int(_ptok.get("completion_tokens") or 0)
            _extra = {
                "in_tokens_per_image": int(_in / _nuse),
                "out_tokens_range": ((max(1, int(_out / _nuse) - 100), int(_out / _nuse) + 100)
                                     if _out > 0 else (0, 0)),
                "tokens_measured": _pilot_total_only == 0,
            }
            if _pilot_total_only > 0:
                # R14-EVAL-03：total-only 拆分未知 → 用台账 in/out 单价给区间，别报 0 input
                _b = _total_only_price_bounds(_pilot_total_only, model_name or "injected_llm")
                if _b is not None:
                    _extra["usd_per_mtok_in"] = _b[0]
                    _extra["usd_per_mtok_out"] = _b[1]
        pre_est = estimate_cost(
            n_images=len(items), model=model_name or "injected_llm",
            workers=max(1, int(workers)), avg_latency_s=pilot_avg, safety=safety, **_extra)
        if _nuse > 0 and _pilot_total_only > 0:
            # pilot 的 total-only 按 n_images/n_usage 等比放大到全量
            _apply_total_only_cost_range(
                pre_est, int(round(_pilot_total_only * len(items) / _nuse)),
                model_name or "injected_llm", len(items))
    full = None
    if rest:
        if callable(before_full):
            try:
                proceed = before_full(pre_est or {})
            except Exception:
                # 回调失败时不要悄悄替用户花钱；按“不确认”处理并让调用方看到异常。
                raise
            if proceed is False:
                result = pilot
                result["pilot"] = {
                    "n": pilot_n, "avg_latency_s": pilot_avg,
                    "tokens": pilot.get("tokens"),
                    "cost_estimate_at_pilot": (
                        (pilot.get("cost_estimate") or {}).get("cost") if pilot else None),
                }
                result["pre_run_estimate"] = pre_est
                result["stopped_before_full"] = True
                return result

        def _reuse_pilot(image_path: str, prompt: str) -> Dict[str, Any]:
            # r896 MB-05：pilot 已付过钱的响应直接复用，而不是在全量里再调一次。
            cached = pilot_cache.get((str(image_path), prompt))
            return cached if cached is not None else raw_llm_call(image_path, prompt)

        full = run_model_benchmark(_reuse_pilot, images=items, n_images=len(items),
                                   workers=workers, model_name=model_name,
                                   target_fps=target_fps, safety=safety,
                                   max_workers=max_workers, on_progress=on_progress,
                                   root=root)
        result = full
        result["pilot"] = {
            "n": pilot_n,
            "avg_latency_s": pilot_avg,
            "tokens": pilot.get("tokens"),
            "cost_estimate_at_pilot": (
                (pilot.get("cost_estimate") or {}).get("cost") if pilot else None),
        }
    else:
        result = pilot
    if pilot_avg is not None:
        result.setdefault("cost_estimate", {})["pilot_calibrated_avg_latency_s"] = pilot_avg
        result["pre_run_estimate"] = pre_est
    return result


__all__ = [
    "BBOX_PROMPT", "GT56_PATH", "N_TOTAL", "DEFAULT_N", "MAX_WORKERS_UI",
    "PRICE_TABLE", "STANDARD_WORKERS",
    "ap50", "iou", "parse_boxes", "detect_coordinate_scale", "to_pixel_box",
    "extract_json", "latency_stats", "recommend_concurrency", "alert_lag",
    "per_frame_seconds", "processing_fps", "estimate_cost", "load_bench",
    "build_llm_call", "image_to_b64_jpeg", "run_model_benchmark", "run_with_pilot",
]
