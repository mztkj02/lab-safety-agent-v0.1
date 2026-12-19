"""Shadow-only end-to-end replay demo for autonomous_risk_shadow (zero API).

只读回放四个已有 raw response 存档，经现有组件重算 guard / gateway，再走
``run_autonomous_risk_shadow``，打印整帧影子路由统计到 stdout。

* 不调用任何 API/模型/网络/子进程；只读这 4 个 raw_responses.json。
* 不写任何文件（不落 JSON/JSONL）；结果仅在 stdout，供报告引用。
* 跳过 HTTP 400 或没有 raw 文本的记录（计入 skipped_http400 / skipped_no_raw）。
* guard 使用 ``guard_facts_response(raw, finish_reason=..., risk_types=RISK_TYPES)``；
  gateway 使用 ``gate_fact_candidates(guard, cfg={"enabled": True})``；
  未改默认（cfg.enabled=True 只用于本次影子回放）。
* 断言 confirmed_total == 0 且 auto_confirm_allowed 从未为 True，否则非零退出。

用法::

    .venv\\Scripts\\python.exe scripts/autonomous_risk_shadow_demo.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / "src", ROOT / "scripts", ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from autonomous_risk_shadow import (  # noqa: E402
    FRAME_AUTO_CANDIDATE,
    FRAME_DECISIONS,
    FRAME_HUMAN_REVIEW_REQUIRED,
    FRAME_NO_CANDIDATE,
    FRAME_NO_CANDIDATE_WITH_ABSTENTION,
    SHADOW_SCHEMA,
    SHADOW_VERSION,
    run_autonomous_risk_shadow,
)
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402

DEMO_SCHEMA = "autonomous-risk-shadow-demo.v1"

# (dataset label, raw_responses.json relative path under reports/fusion/)
DATASETS = [
    ("clean_v2_normal_fp_pilot", "prompt_clean_v2_normal_fp_pilot_work/raw_responses.json"),
    ("a4_normal30_independent_probe", "a4_normal30_independent_probe_work/raw_responses.json"),
    ("a4_independent_vision_dev_probe", "a4_independent_vision_dev_probe_work/raw_responses.json"),
    ("dev_prompt_guard_shadow", "dev_prompt_guard_shadow_work/raw_responses.json"),
]

DEFAULT_RISK_TYPES = (
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)


def load_risk_types() -> List[str]:
    """RISK_TYPES：与 prompt_ab 系列脚本同源（configs/strategy_current.json）。"""
    try:
        data = json.loads((ROOT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
        rts = [str(x) for x in (data.get("risk_types") or [])]
        if rts:
            return rts
    except Exception:  # noqa: BLE001 - 缺失时用与 prompt_ab 归档一致的 7 类
        pass
    return list(DEFAULT_RISK_TYPES)


RISK_TYPES = load_risk_types()


def _zero_frame_counts() -> Dict[str, int]:
    return {
        FRAME_AUTO_CANDIDATE: 0,
        FRAME_HUMAN_REVIEW_REQUIRED: 0,
        FRAME_NO_CANDIDATE_WITH_ABSTENTION: 0,
        FRAME_NO_CANDIDATE: 0,
    }


def _zero_candidate_counts() -> Dict[str, int]:
    return {"auto_candidate": 0, "human_review_required": 0}


def _bump(counter: Dict[str, int], key: str) -> None:
    counter[key] = counter.get(key, 0) + 1


def _compact_frame(sample_id: str, out: Mapping[str, Any], rec: Mapping[str, Any]) -> Dict[str, Any]:
    candidates: List[Dict[str, Any]] = []
    for cand in out.get("candidates") or []:
        candidates.append({
            "risk_type": cand.get("risk_type"),
            "decision": cand.get("decision"),
            "gate_decision": cand.get("gate_decision"),
            "max_confidence": cand.get("max_confidence"),
            "bound_object_ids": list(cand.get("bound_object_ids") or []),
            "reasons": list(cand.get("reasons") or []),
        })
    src = out.get("source_decisions") or {}
    return {
        "sample_id": sample_id,
        "http_status": rec.get("http_status"),
        "finish_reason": rec.get("finish_reason"),
        "frame_decision": out.get("frame_decision"),
        "human_review_required": out.get("human_review_required"),
        "abstention_classes": list(out.get("abstention_classes") or []),
        "gate_frame_decision": src.get("gate_frame_decision"),
        "gateway_decision_original": src.get("gateway_decision_original"),
        "confirmed_findings": out.get("confirmed_findings"),
        "candidates": candidates,
    }


def run_demo() -> Dict[str, Any]:
    """回放四个数据集并返回内存中的汇总 dict（不写盘、不调用 API）。"""
    totals: Dict[str, Any] = {
        "records_total": 0,
        "processed_frames": 0,
        "skipped_http400": 0,
        "skipped_no_raw": 0,
        "skipped_other": 0,
        "frame_decisions": _zero_frame_counts(),
        "candidate_decisions": _zero_candidate_counts(),
        "candidate_gate_decisions": {},
        "abstention_classes": {},
        "confirmed_findings": 0,
        "auto_confirm_allowed_violations": 0,
        "errors": 0,
        "fail_closed_frames": 0,
    }
    results: Dict[str, Any] = {
        "schema": DEMO_SCHEMA,
        "shadow_schema": SHADOW_SCHEMA,
        "shadow_version": SHADOW_VERSION,
        "mode": "shadow_only",
        "zero_api": True,
        "files_written": [],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "risk_types": list(RISK_TYPES),
        "datasets": {},
    }

    for label, rel_path in DATASETS:
        raw_path = ROOT / "reports" / "fusion" / rel_path
        data = json.loads(raw_path.read_text(encoding="utf-8"))
        if not isinstance(data, Mapping):
            raise TypeError(f"{rel_path}: raw_responses.json root must be a mapping")
        ds: Dict[str, Any] = {
            "raw_file": f"reports/fusion/{rel_path}",
            "records_total": len(data),
            "processed_frames": 0,
            "skipped_http400": 0,
            "skipped_no_raw": 0,
            "skipped_other": 0,
            "frame_decisions": _zero_frame_counts(),
            "candidate_decisions": _zero_candidate_counts(),
            "candidate_gate_decisions": {},
            "abstention_classes": {},
            "errors": 0,
            "fail_closed_frames": 0,
            "confirmed_findings": 0,
            "frames": [],
        }

        for sample_id, rec in data.items():
            sid = str(sample_id)
            if not isinstance(rec, Mapping):
                ds["skipped_other"] += 1
                continue

            http_status = rec.get("http_status")
            if http_status == 400:
                ds["skipped_http400"] += 1
                continue

            raw = rec.get("raw")
            if isinstance(raw, Mapping):
                raw = json.dumps(raw, ensure_ascii=False)
            if not isinstance(raw, str) or not raw.strip():
                ds["skipped_no_raw"] += 1
                continue

            finish_reason = rec.get("finish_reason") or "stop"
            frame_meta = {
                "dataset": label,
                "sample_id": sid,
                "raw_file": ds["raw_file"],
                "http_status": http_status,
                "finish_reason": finish_reason,
                "replay": "zero_api_shadow_only",
            }
            try:
                # 现有组件：只读 guard 重算 + 现有 gateway（仅本次回放 cfg.enabled=True）
                guard = guard_facts_response(
                    raw, finish_reason=str(finish_reason), risk_types=RISK_TYPES
                )
                gateway = gate_fact_candidates(guard, cfg={"enabled": True})
                out = run_autonomous_risk_shadow(guard, gateway, frame_meta=frame_meta)
            except Exception as exc:  # noqa: BLE001 - 回放异常显式计数，不伪装成已打标帧
                ds["errors"] += 1
                ds["frames"].append({
                    "sample_id": sid,
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                })
                continue

            frame_decision = out.get("frame_decision")
            _bump(ds["frame_decisions"], str(frame_decision))
            ds["processed_frames"] += 1
            ds["confirmed_findings"] += int(out.get("confirmed_findings") or 0)
            if out.get("auto_confirm_allowed") is True:
                ds["auto_confirm_allowed_violations"] = (
                    ds.get("auto_confirm_allowed_violations", 0) + 1
                )
            if out.get("fail_closed"):
                ds["fail_closed_frames"] += 1

            for cand in out.get("candidates") or []:
                _bump(ds["candidate_decisions"], str(cand.get("decision")))
                _bump(ds["candidate_gate_decisions"], str(cand.get("gate_decision")))
            for abst in out.get("abstention_classes") or []:
                _bump(ds["abstention_classes"], str(abst))

            ds["frames"].append(_compact_frame(sid, out, rec))

        totals["records_total"] += ds["records_total"]
        totals["processed_frames"] += ds["processed_frames"]
        totals["skipped_http400"] += ds["skipped_http400"]
        totals["skipped_no_raw"] += ds["skipped_no_raw"]
        totals["skipped_other"] += ds["skipped_other"]
        totals["errors"] += ds["errors"]
        totals["fail_closed_frames"] += ds["fail_closed_frames"]
        totals["confirmed_findings"] += ds["confirmed_findings"]
        totals["auto_confirm_allowed_violations"] = (
            totals.get("auto_confirm_allowed_violations", 0)
            + ds.get("auto_confirm_allowed_violations", 0)
        )
        for key, value in ds["frame_decisions"].items():
            totals["frame_decisions"][key] = totals["frame_decisions"].get(key, 0) + value
        for key, value in ds["candidate_decisions"].items():
            totals["candidate_decisions"][key] = totals["candidate_decisions"].get(key, 0) + value
        for key, value in ds["candidate_gate_decisions"].items():
            totals["candidate_gate_decisions"][key] = (
                totals["candidate_gate_decisions"].get(key, 0) + value
            )
        for key, value in ds["abstention_classes"].items():
            totals["abstention_classes"][key] = totals["abstention_classes"].get(key, 0) + value
        results["datasets"][label] = ds

    results["totals"] = totals
    results["invariants"] = {
        "shadow_only": True,
        "confirmed_total": totals["confirmed_findings"],
        "confirmed_total_is_zero": totals["confirmed_findings"] == 0,
        "auto_confirm_allowed_never_true": totals["auto_confirm_allowed_violations"] == 0,
        "all_frame_decisions_allowed": all(k in FRAME_DECISIONS for k in totals["frame_decisions"]),
        "zero_api": True,
        "no_files_written": True,
        "not_acceptance": True,
    }
    return results


def main() -> int:
    summary = run_demo()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    totals = summary["totals"]
    inv = summary["invariants"]
    if (
        not inv["confirmed_total_is_zero"]
        or not inv["auto_confirm_allowed_never_true"]
        or not inv["all_frame_decisions_allowed"]
        or totals["errors"] != 0
    ):
        print(
            "SHADOW DEMO INVARIANT VIOLATION: "
            f"confirmed={totals['confirmed_findings']} "
            f"auto_confirm_violations={totals['auto_confirm_allowed_violations']} "
            f"errors={totals['errors']}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
