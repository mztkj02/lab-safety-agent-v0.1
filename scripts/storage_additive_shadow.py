"""Evaluate additive storage shadow candidates against existing dev reports."""

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from reagent_storage_rules import RULE_ID, evaluate_storage_shadow  # noqa: E402
from storage_sidecar import TRI_STATE_FIELDS  # noqa: E402

GROUPS = (
    ("clean", "reports/risk_parallel/clean_synthetic_dev_eval_final/multi", 140),
    ("normal", "reports/risk_parallel/normal30_final2/multi", 30),
    ("real_ehs", "reports/risk_parallel/real_ehs_clear_verified_final2/multi", 19),
)
DECISION_KEYS = (
    "risk_type", "rule_id", "matched_rule_ids", "status", "severity", "confidence",
    "evidence", "location", "uncertainty", "recommendation", "source_image", "instance_id",
)


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _project(row: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: copy.deepcopy(row.get(key)) for key in DECISION_KEYS}


def _baseline(report: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], str]:
    frames = report.get("config", {}).get("rule_findings") or []
    rows = [
        finding
        for frame in frames
        if isinstance(frame, Mapping)
        for finding in (frame.get("findings") or [])
        if isinstance(finding, Mapping)
    ]
    if frames:
        return copy.deepcopy(rows), "config.rule_findings"
    findings = report.get("findings") or []
    return copy.deepcopy([row for row in findings if isinstance(row, Mapping)]), "findings"


def _empty_summary() -> Dict[str, Dict[str, Any]]:
    return {
        field: {"total": 0, "complete": 0, "unknown": 0, "confirmed": 0, "complete_rate": 0.0}
        for field in TRI_STATE_FIELDS
    }


def _merge_summary(target: Dict[str, Dict[str, Any]], source: Mapping[str, Any]) -> None:
    for field in TRI_STATE_FIELDS:
        for key in ("total", "complete", "unknown", "confirmed"):
            target[field][key] += source.get(field, {}).get(key, 0)
        total = target[field]["total"]
        target[field]["complete_rate"] = target[field]["complete"] / total if total else 0.0


def _image_context(
    report: Mapping[str, Any], frame: Mapping[str, Any], facts: Mapping[str, Any]
) -> Tuple[str, str, Sequence[int]]:
    input_value = report.get("input_path")
    input_path = Path(str(input_value)) if input_value else None
    source_image = str(
        facts.get("source_image") or frame.get("frame") or (input_path.name if input_path else "")
    )
    if not source_image:
        raise ValueError("missing source_image context")
    if input_path is not None and Path(source_image).name != input_path.name:
        raise ValueError("source_image does not match report input_path")

    image_sha = facts.get("image_sha256")
    image_size = facts.get("image_size")
    if image_size is None and facts.get("image_width") is not None and facts.get("image_height") is not None:
        image_size = [facts["image_width"], facts["image_height"]]

    if input_path is not None and input_path.is_file():
        actual_sha = hashlib.sha256(input_path.read_bytes()).hexdigest()
        try:
            from PIL import Image
            with Image.open(input_path) as image:
                actual_size = list(image.size)
        except Exception as exc:
            raise ValueError(f"cannot read image dimensions: {exc}") from exc
        if image_sha is not None and str(image_sha).lower() != actual_sha:
            raise ValueError("facts.image_sha256 does not match report input image")
        if image_size is not None and list(image_size) != actual_size:
            raise ValueError("facts.image_size does not match report input image")
        image_sha, image_size = actual_sha, actual_size

    if image_sha is None or image_size is None:
        raise ValueError("missing image_sha256/image_size context and no readable report input image")
    return str(image_sha), source_image, image_size


def evaluate_report(report: Mapping[str, Any]) -> Dict[str, Any]:
    """Build an append-only in-memory diff; never write back to the source report."""
    original = copy.deepcopy(report)
    baseline, baseline_source = _baseline(report)
    frames = report.get("config", {}).get("risk_facts") or []
    candidates: List[Dict[str, Any]] = []
    observations: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    summary = _empty_summary()
    sidecar_present = False
    sidecar_valid = True
    frames_with_storage = 0

    for frame_index, frame in enumerate(frames):
        if not isinstance(frame, Mapping) or not isinstance(frame.get("facts"), Mapping):
            continue
        facts = frame["facts"]
        if "storage_observations" not in facts:
            continue
        sidecar_present = True
        frames_with_storage += 1
        try:
            image_sha, source_image, image_size = _image_context(report, frame, facts)
            evaluated = evaluate_storage_shadow(
                facts,
                image_sha256=image_sha,
                source_image=source_image,
                image_size=image_size,
            )
        except (TypeError, ValueError) as exc:
            sidecar_valid = False
            errors.append({"frame_index": frame_index, "error": str(exc)})
            continue
        if not evaluated["sidecar_valid"]:
            sidecar_valid = False
        _merge_summary(summary, evaluated["field_completeness"])
        for record in evaluated["observations"]:
            observations.append({"frame_index": frame_index, **record})
        for candidate in evaluated["candidates"]:
            candidates.append({"frame_index": frame_index, **candidate})
        for error in evaluated["errors"]:
            errors.append({"frame_index": frame_index, "error": error})

    additive = baseline + candidates
    baseline_hash = _digest(baseline)
    prefix_hash = _digest(additive[:len(baseline)])
    shelf_count = sum(row.get("fastpath") == "shelf_visible_region" for row in baseline)
    if not sidecar_present:
        status = "no_real_storage_sidecar"
    elif not sidecar_valid or errors:
        status = "storage_sidecar_invalid"
    else:
        status = "additive_shadow_evaluated"

    assert report == original, "source report must not be mutated"
    return {
        "sample_id": report.get("sample_id") or "unknown",
        "status": status,
        "storage_sidecar_present": sidecar_present,
        "storage_sidecar_valid": sidecar_valid if sidecar_present else None,
        "frames_checked": len(frames),
        "frames_with_storage": frames_with_storage,
        "storage_observation_count": sum(row["total"] for row in summary.values()) // len(TRI_STATE_FIELDS),
        "storage_candidate_count": len(candidates),
        "field_completeness": summary,
        "observations": observations,
        "errors": errors,
        "baseline": {
            "source": baseline_source,
            "finding_count": len(baseline),
            "confirmed_count": sum(row.get("status") == "confirmed" for row in baseline),
            "sha256": baseline_hash,
            "shelf_fastpath_count": shelf_count,
        },
        "decision_diff": {
            "added": [_project(row) for row in candidates],
            "removed": [],
            "changed": [],
        },
        "evidence_chain_diff": {
            "added": [
                {
                    "observation_id": row.get("observation_id"),
                    "rule_id": row.get("rule_id"),
                    "zone": row.get("evidence_chain", [{}])[0].get("value", {}).get("zone"),
                    "evidence_chain": copy.deepcopy(row.get("evidence_chain") or []),
                }
                for row in candidates
            ],
            "removed": [],
        },
        "shelf": {
            "preserved": baseline_hash == prefix_hash and additive[:len(baseline)] == baseline,
            "baseline_prefix_sha256": prefix_hash,
            "existing_fastpath_count_retained": shelf_count,
        },
        "candidates": candidates,
    }


def scan_reports(root: Path = ROOT, groups: Iterable[Tuple[str, str, int]] = GROUPS) -> Dict[str, Any]:
    samples: List[Dict[str, Any]] = []
    group_results: Dict[str, Any] = {}
    overall_summary = _empty_summary()
    for group, relative_dir, expected in groups:
        directory = root / relative_dir
        files = sorted(directory.glob("*_report.json"))
        group_samples = []
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            row = evaluate_report(data)
            row["group"] = group
            row["source_report"] = str(path.relative_to(root)).replace("\\", "/")
            group_samples.append(row)
            _merge_summary(overall_summary, row["field_completeness"])
        samples.extend(group_samples)
        group_results[group] = {
            "reports": len(files),
            "expected": expected,
            "count_matches": len(files) == expected,
            "sidecar_present": sum(row["storage_sidecar_present"] for row in group_samples),
            "candidates": sum(row["storage_candidate_count"] for row in group_samples),
            "shelf_preserved": all(row["shelf"]["preserved"] for row in group_samples),
        }

    total = len(samples)
    expected_total = sum(group[2] for group in groups)
    present = sum(row["storage_sidecar_present"] for row in samples)
    observation_count = sum(row["storage_observation_count"] for row in samples)
    candidate_count = sum(row["storage_candidate_count"] for row in samples)
    invalid_count = sum(row["status"] == "storage_sidecar_invalid" for row in samples)
    scan_complete = total == expected_total and all(row["count_matches"] for row in group_results.values())
    if present == 0:
        status = "no_real_storage_sidecar"
        statement = (
            f"{total} 份既有 dev 报告的 facts 均无 storage_observations；"
            "无可用真实 sidecar，未执行真实 additive 验收，不能宣称通过。"
        )
        acceptance = "not_evaluated_no_real_sidecar"
    else:
        status = "additive_shadow_evaluated"
        statement = f"{present} 份报告含 storage_observations；结果仅为 shadow diff，不构成 cutover 验收。"
        acceptance = "shadow_only_not_cutover_acceptance"

    return {
        "schema_version": "storage-additive-shadow-v1",
        "mode": "shadow_only",
        "rule_id": RULE_ID,
        "status": status,
        "statement": statement,
        "acceptance_status": acceptance,
        "scan": {
            "reports": total,
            "expected": expected_total,
            "complete": scan_complete,
            "pipeline_connected": False,
            "existing_reports_modified": False,
            "blind_v1_run": False,
        },
        "totals": {
            "samples_with_storage_observations": present,
            "storage_observations": observation_count,
            "invalid_samples": invalid_count,
            "shadow_candidates": candidate_count,
            "shelf_preserved_samples": sum(row["shelf"]["preserved"] for row in samples),
        },
        "field_completeness": overall_summary,
        "groups": group_results,
        "samples": samples,
        "follow_up": [
            "由受控专用 storage 预检生成真实 sidecar，并绑定实际图片 SHA、尺寸和 provenance。",
            "在真实 sidecar 上重跑逐样本、逐 observation、证据链 additive diff，并人工复核正负例。",
            "仅用 dev 校准 confidence 门槛；不得使用 blind_v1 调参。",
            "additive 验收后再评审 atomic-cutover；当前 shelf 保持开启且不得退役。",
        ],
    }


def _markdown(report: Mapping[str, Any]) -> str:
    lines = [
        "# storage additive shadow（189 份既有 dev 报告）",
        "",
        f"- 状态：**{report['status']}**",
        f"- 结论：{report['statement']}",
        f"- 验收口径：`{report['acceptance_status']}`；不接 pipeline、不改既有报告、不运行 blind_v1。",
        "- shelf：保留既有 findings，additive 仅在内存追加 shadow candidate；未做 atomic cutover。",
        "",
        "## 扫描与分组",
        "",
        f"扫描 {report['scan']['reports']}/{report['scan']['expected']}；完整计数：`{report['scan']['complete']}`。",
        "",
        "| 分组 | 报告数 | 预期 | 含 sidecar | shadow candidates | shelf 保留 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, group in report["groups"].items():
        lines.append(
            f"| {name} | {group['reports']} | {group['expected']} | {group['sidecar_present']} | "
            f"{group['candidates']} | {group['shelf_preserved']} |"
        )
    totals = report["totals"]
    lines.extend([
        "",
        "## 总量与字段完整率",
        "",
        f"- 含 storage observations 的样本：{totals['samples_with_storage_observations']}",
        f"- observations：{totals['storage_observations']}；无效样本：{totals['invalid_samples']}；shadow candidates：{totals['shadow_candidates']}",
        f"- shelf baseline canonical JSON 保留：{totals['shelf_preserved_samples']}/{report['scan']['reports']} 样本",
        "",
    ])
    if totals["storage_observations"] == 0:
        lines.append("无真实 observation，字段 complete/unknown/confirmed 完整率不可评估；零计数不是验收通过。")
    else:
        lines.extend([
            "| 字段 | total | complete | unknown | confirmed | complete_rate |",
            "|---|---:|---:|---:|---:|---:|",
        ])
        for field, row in report["field_completeness"].items():
            lines.append(
                f"| {field} | {row['total']} | {row['complete']} | {row['unknown']} | "
                f"{row['confirmed']} | {row['complete_rate']:.3f} |"
            )
    lines.extend([
        "",
        "## 逐样本 diff 索引",
        "",
        "完整逐 observation、追加 decision、证据链与 baseline SHA 见同名 JSON。",
        "",
        "| 样本 | 分组 | 状态 | observations | candidates | baseline findings | shelf | 新增 decision |",
        "|---|---|---|---:|---:|---:|---|---:|",
    ])
    for row in report["samples"]:
        lines.append(
            f"| {row['sample_id']} | {row['group']} | {row['status']} | "
            f"{row['storage_observation_count']} | {row['storage_candidate_count']} | "
            f"{row['baseline']['finding_count']} | {row['shelf']['preserved']} | "
            f"{len(row['decision_diff']['added'])} |"
        )
    lines.extend(["", "## 后续可接活清单", ""])
    lines.extend(f"{index}. {item}" for index, item in enumerate(report["follow_up"], 1))
    lines.append("")
    return "\n".join(lines)


def write_outputs(report: Mapping[str, Any], root: Path = ROOT) -> Tuple[Path, Path]:
    json_path = root / "reports/fusion/storage_additive_shadow.json"
    md_path = root / "reports/fusion/storage_additive_shadow.md"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return json_path, md_path


def main() -> int:
    report = scan_reports()
    json_path, md_path = write_outputs(report)
    print(report["statement"])
    print(f"reports={report['scan']['reports']} candidates={report['totals']['shadow_candidates']}")
    print(json_path)
    print(md_path)
    return 0 if report["scan"]["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
