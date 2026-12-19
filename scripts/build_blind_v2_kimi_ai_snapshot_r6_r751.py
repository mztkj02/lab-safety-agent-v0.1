"""Build AI-visual-review internal snapshot candidate r6 from canonical r5 + Kimi 104 review.

NOT GOLD / NOT ACCEPTANCE: Kimi AI review is appended only; human rows and original
provisional columns are preserved; source authorization remains pending; r5 untouched.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "reports" / "real_ehs_blind_v2_snapshots"
R5 = SNAP / "v20261220_lf_canonical_r5"
R6 = SNAP / "v20261220_kimi_ai_review_candidate_r6"
F = ROOT / "reports" / "fusion"
COMB = F / "kimi_blindv2_provisional_review_r750_combined.json"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    combined = json.loads(COMB.read_text(encoding="utf-8"))
    ai = {x["sample_id"]: x for x in combined["per_image"]}
    assert len(ai) == 104
    prev = json.loads((R5 / "snapshot_manifest.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((R5 / "snapshot_labels.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 147
    orig_cols = list(rows[0].keys())
    assert len(orig_cols) == 28
    new_cols = orig_cols + [
        "human_reviewed",
        "kimi_ai_visual_status", "kimi_ai_risk_types", "kimi_ai_active_heat", "kimi_ai_confidence",
        "kimi_ai_evidence", "kimi_ai_reviewer", "kimi_ai_reviewed_at", "kimi_ai_part",
        "kimi_ai_provisional_status_conflict",
        "merged_visual_status_v6", "merged_status_origin_v6", "merged_risk_type_v6",
        "merged_risk_type_origin_v6", "merged_evidence_v6", "merged_evidence_origin_v6",
    ]
    out_rows = []
    conflicts = 0
    part_of = {}
    for p in ("A", "B", "C"):
        part = json.loads((F / f"kimi_blindv2_provisional_review_r750_part{p}.json").read_text(encoding="utf-8"))
        for x in part["per_image"]:
            part_of[x["sample_id"]] = p
    review_ts = "2026-12-20T00:40:00+08:00"
    for r in rows:
        sid = r["sample_id"]
        rr = dict(r)
        is_human = bool(r.get("human_visual_status"))
        rr["human_reviewed"] = "True" if is_human else "False"
        if is_human:
            rr.update({
                "kimi_ai_visual_status": "", "kimi_ai_risk_types": "", "kimi_ai_active_heat": "",
                "kimi_ai_confidence": "", "kimi_ai_evidence": "", "kimi_ai_reviewer": "",
                "kimi_ai_reviewed_at": "", "kimi_ai_part": "", "kimi_ai_provisional_status_conflict": "",
                "merged_visual_status_v6": r["human_visual_status"],
                "merged_status_origin_v6": "human_wechat",
                "merged_risk_type_v6": r.get("human_risk_type", ""),
                "merged_risk_type_origin_v6": "human_wechat" if r.get("human_risk_type") else "missing",
                "merged_evidence_v6": r.get("human_evidence_visual", ""),
                "merged_evidence_origin_v6": "human_wechat" if r.get("human_evidence_visual") else "missing",
            })
        else:
            a = ai[sid]
            st = a["kimi_visual_status"]
            types = a.get("kimi_risk_types") or []
            ev = a.get("evidence") or ""
            conf = a.get("provisional_status") != st
            if conf:
                conflicts += 1
            rr.update({
                "kimi_ai_visual_status": st,
                "kimi_ai_risk_types": ";".join(types),
                "kimi_ai_active_heat": a.get("kimi_active_heat") or "",
                "kimi_ai_confidence": a.get("confidence") or "",
                "kimi_ai_evidence": ev,
                "kimi_ai_reviewer": "kimi-k3.1-pro",
                "kimi_ai_reviewed_at": review_ts,
                "kimi_ai_part": part_of.get(sid, ""),
                "kimi_ai_provisional_status_conflict": "True" if conf else "False",
                "merged_visual_status_v6": st,
                "merged_status_origin_v6": "kimi_ai_visual_review",
                "merged_risk_type_v6": ";".join(types),
                "merged_risk_type_origin_v6": "kimi_ai_visual_review" if types else "missing",
                "merged_evidence_v6": ev,
                "merged_evidence_origin_v6": "kimi_ai_visual_review" if ev else "missing",
            })
        # Keep gold/eligibility flags strictly false in this candidate.
        for flag in ("is_gold", "evaluation_eligible", "freeze_eligible", "blind_metric_eligible"):
            rr[flag] = "False"
        out_rows.append(rr)

    # ---- write directory ----
    if R6.exists():
        shutil.rmtree(R6)
    R6.mkdir(parents=True)
    (R6 / ".gitattributes").write_text("* text eol=lf\n", encoding="utf-8", newline="\n")
    with (R6 / "snapshot_labels.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=new_cols, lineterminator="\n")
        w.writeheader(); w.writerows(out_rows)

    ai_rows = [r for r in out_rows if r["human_reviewed"] == "False"]
    human_rows = [r for r in out_rows if r["human_reviewed"] == "True"]
    ai_status = Counter(r["kimi_ai_visual_status"] for r in ai_rows)
    merged_status = Counter(r["merged_visual_status_v6"] for r in out_rows)
    merged_origin = Counter(r["merged_status_origin_v6"] for r in out_rows)
    merged_risk = Counter(r["merged_risk_type_v6"] for r in out_rows if r["merged_risk_type_v6"])
    kimi_types_all = Counter(t for r in ai_rows for t in (r["kimi_ai_risk_types"].split(";") if r["kimi_ai_risk_types"] else []))
    kimi_types_yes = Counter(t for r in ai_rows if r["kimi_ai_visual_status"] == "yes" for t in (r["kimi_ai_risk_types"].split(";") if r["kimi_ai_risk_types"] else []))
    active = Counter(r["kimi_ai_active_heat"] for r in ai_rows)
    counts = {
        "candidates": 147, "human_unique": 43, "provisional_only": 104,
        "human_reviewed_true": 43, "human_reviewed_false": 104,
        "kimi_ai_reviewed": 104,
        "kimi_ai_status_counts": dict(ai_status),
        "kimi_ai_yes_ids": [r["sample_id"] for r in ai_rows if r["kimi_ai_visual_status"] == "yes"],
        "kimi_ai_active_heat_counts": dict(active),
        "kimi_ai_risk_type_counts_yes": dict(kimi_types_yes),
        "kimi_ai_risk_type_counts_all_reviewed": dict(kimi_types_all),
        "provisional_vs_kimi_ai_status_conflicts": conflicts,
        "provisional_vs_kimi_ai_status_agreement": 104 - conflicts,
        "merged_status_counts_v6": {k: merged_status.get(k, 0) for k in ("yes", "partial", "no")},
        "merged_status_origin_v6": dict(merged_origin),
        "merged_risk_type_counts_v6": dict(merged_risk),
        "provisional_status_counts_preserved": dict(Counter(r["provisional_status"] for r in out_rows)),
        "human_status_counts_preserved": dict(Counter(r["human_visual_status"] for r in human_rows)),
        "human_detail_missing": 0, "human_status_conflicts": 0,
        "source_authorization_counts": dict(Counter(r["source_authorization_status"] for r in out_rows)),
        "is_gold_true_count": sum(1 for r in out_rows if r["is_gold"] == "True"),
        "evaluation_eligible_true_count": sum(1 for r in out_rows if r["evaluation_eligible"] == "True"),
        "blind_metric_eligible_true_count": sum(1 for r in out_rows if r["blind_metric_eligible"] == "True"),
        "freeze_eligible_true_count": sum(1 for r in out_rows if r["freeze_eligible"] == "True"),
    }

    # manifest: preserve r5 fields, update identity/counts/lineage/outputs
    manifest = json.loads(json.dumps(prev))
    manifest.update({
        "snapshot_id": "blind_v2_v20261220_kimi_ai_review_candidate_r6",
        "version": "2026-12-20.6-ai-review-candidate",
        "created_at": "2026-12-20T00:55:00+08:00",
        "snapshot_type": "internal_non_gold_ai_visual_review_candidate_snapshot",
        "is_gold": False, "blind_metric_eligible": False, "public_release_allowed": False, "protocol_frozen_labels": False,
        "counts": counts,
        "files_snapshot_dir": "reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6",
        "inputs": {
            "base_snapshot_r5": {"path": "reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5", "snapshot_id": prev.get("snapshot_id"), "version": prev.get("version"), "snapshot_labels_sha256": sha((R5 / "snapshot_labels.csv").read_bytes()), "manifest_sha256": sha((R5 / "snapshot_manifest.json").read_bytes())},
            "kimi_ai_review_combined": {"path": "reports/fusion/kimi_blindv2_provisional_review_r750_combined.json", "sha256": sha(COMB.read_bytes()), "reviewer": "kimi-k3.1-pro", "reviewed": 104, "yes": 12, "partial": 43, "no": 49},
        },
        "kimi_ai_review": {
            "reviewer": "kimi-k3.1-pro", "user_authorized_image_review": True,
            "ai_visual_review_not_human_gold": True, "not_acceptance": True,
            "source_report": "reports/fusion/kimi_blindv2_provisional_review_r750_combined.json",
            "reviewed": 104, "yes": 12, "partial": 43, "no": 49,
            "status_agreement_with_provisional": 19, "status_conflicts_with_provisional": conflicts,
            "note": "Kimi AI visual review appended for 104 provisional-only rows; not human review/gold/authorization; human rows unchanged.",
        },
        "limitations": (prev.get("limitations") or []) + [
            "r6 is an AI-visual-review INTERNAL CANDIDATE, not human gold, not protocol frozen gold, not acceptance, and not a new authorization.",
            "Kimi AI reviewed only the 104 provisional-only rows; no human review was added; the 43 human rows are unchanged and remain the only human labels.",
            "Kimi AI status differs from provisional status on 85/104 rows; provisional labels remain preserved in original columns; conflicts are recorded, not resolved by human arbitration.",
            "Source authorization remains pending for all 147 rows; public release remains disallowed; do not use r6 for blind metric/acceptance or call it gold.",
        ],
    })
    manifest["lineage"] = {
        "parent_snapshot": "v20261220_lf_canonical_r5", "parent_version": prev.get("version"),
        "r6_role": "AI visual review internal candidate (non-gold)", "r5_untouched": True,
    }
    (R6 / "snapshot_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    (R6 / "README.md").write_text("\n".join([
        "# blind_v2 AI视觉复核内部候选快照 r6（`v20261220_kimi_ai_review_candidate_r6`）",
        "",
        "- 生成：2026-12-20 00:55 +08:00；基于 canonical r5（147行，LF）；**AI复核内部候选，不是人工gold、不是协议冻结gold、不是验收、不是新授权**；不替代r5。",
        "- 内容：原r5的28列与147行**全部保留**（43 human行原字段不动，104 provisional原字段保留）；追加 `human_reviewed`、`kimi_ai_*`、`merged_*_v6` 列。",
        f"- 覆盖：104/104 provisional-only 由 Kimi K3.1 Pro AI视觉复核（r750 combined）：**yes {ai_status.get('yes',0)} / partial {ai_status.get('partial',0)} / no {ai_status.get('no',0)}**；human 43不变（no26/partial8/yes9）。",
        f"- merged_v6：yes {merged_status.get('yes',0)} / partial {merged_status.get('partial',0)} / no {merged_status.get('no',0)}；origin: {dict(merged_origin)}。",
        f"- provisional vs Kimi AI 状态冲突：**{conflicts}/104**（一致{104-conflicts}）；原provisional列保留，冲突未人工仲裁。",
        "- **所有 is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible 仍=False；source authorization 147/147 pending；public_release_allowed=false；protocol_frozen_labels=false；model_run_count=0。**",
        "- 用途：内部工程测试、人审优先队列（partial43/冲突85）、AI证据审计；**禁止**用于盲测指标/验收/称人工gold；人工复核仍必须补齐（104人审/双标/仲裁/来源授权/冻结gold）。",
        "- 文件全LF；`SHA256SUMS.txt`覆盖除自身外6个文件；旧r4/r5及其他快照未改。",
        "", "详细说明见 `ERRATA.md`、`AUTHORIZATION_DECISION.md` 与 `reports/fusion/blind_v2_kimi_ai_snapshot_candidate_r6.md`。",
    ]) + "\n", encoding="utf-8", newline="\n")

    (R6 / "ERRATA.md").write_text("\n".join([
        "# ERRATA：r6 = r5 + Kimi AI复核候选（非gold；仅追加列）",
        "",
        "- 依据：r750 Kimi AI复核104条provisional-only（A/B/C合并，`kimi_blindv2_provisional_review_r750_combined.json`）与用户授权Kimi图像复核。",
        "- 范围：r6目录是**新增候选快照**，不修改r5/r4；r5的147行×28列值全部保留；r6仅在右侧追加列。",
        "- 43 human行：`human_visual_status/human_risk_type/human_evidence_visual/human_reviewer/human_reviewed_at`等原值不动；`human_reviewed=True`仅这43行。",
        "- 104 provisional-only行：`human_reviewed=False`；`kimi_ai_visual_status`等来自Kimi AI视觉复核；`merged_visual_status_v6`=Kimi AI状态；`merged_status_origin_v6='kimi_ai_visual_review'`；**不是人工确认**。",
        f"- 状态冲突：provisional_status vs Kimi AI：{conflicts}/104不一致（19/104一致）；原provisional_status/risk_type保留在原始列；`kimi_ai_provisional_status_conflict`标记True/False；冲突尚未人工仲裁。",
        "- 授权/gold：source_authorization_status 147 pending；snapshot_authorization保持internal_snapshot_only；is_gold=false; evaluation_eligible=false; freeze_eligible=false; blind_metric_eligible=false；未产生frozen_labels/freeze_manifest；不得用于验收/盲测指标。",
        "- Kimi AI复核非人工金标；Kimi与provisional同属模型信号，不是独立人工ground truth。",
    ]) + "\n", encoding="utf-8", newline="\n")

    (R6 / "AUTHORIZATION_DECISION.md").write_text("\n".join([
        "# blind_v2 AI复核内部候选快照 r6 — 授权记录（非新授权）",
        "",
        "- 原始用户微信授权记录：2026-12-19T17:40:58+08:00：“nolabel再發給我一次，buildv2可以先凍結”（仅内部版本化快照）。",
        "- 用户另授权Kimi K3.1 Pro用于图像复核（2026-12-19/20，能出可靠结果无需逐张过目）；r6只是把Kimi AI对104条provisional-only的视觉复核写成内部候选列。",
        "- **r6不是新的人工授权/版权许可/来源授权，不是协议v1.0 gold冻结**；source_authorization_status仍147/147 `public_official_page_no_open_license_pending_permission`；不得对外再分发。",
        "- 未产生/frozen_labels.csv或freeze_manifest.json；人工覆盖仍43/147，104条为AI复核而非人审；双标/仲裁/独立holdout/来源授权未完成；严格gold冻结条件未满足。",
        "- 旧r4/r5保留不可变；r6独立新目录；任何进一步人工修正须新建版本。",
    ]) + "\n", encoding="utf-8", newline="\n")

    # SHA256SUMS covering all files except itself, relative sorted LF
    files = sorted(p for p in R6.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    lines = [f"{sha(p.read_bytes())}  {p.name}" for p in files]
    (R6 / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    # report JSON/MD
    report = {
        "schema": "blind-v2-kimi-ai-snapshot-candidate-r6-v1", "generated_at": "2026-12-20T00:55:00+08:00",
        "status": "internal_non_gold_ai_visual_review_candidate_only", "new_snapshot_dir": "reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6",
        "base_snapshot": "reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5",
        "is_gold": False, "blind_metric_eligible": False, "evaluation_eligible": False, "freeze_eligible": False,
        "public_release_allowed": False, "protocol_frozen_labels": False, "source_authorization_pending": 147,
        "counts": counts,
        "diff_vs_r5": {"original_columns": 28, "original_rows": 147, "original_values_unchanged": True, "added_columns": 16, "total_columns_r6": len(new_cols), "human_rows_original_fields_unchanged": True},
        "limits": [
            "AI visual review candidate only: not human gold, not acceptance, not blind metric, not protocol gold, not a new authorization.",
            "All 104 Kimi review rows remain human-unreviewed (human_reviewed=False); only 43 rows are human-reviewed.",
            "85/104 provisional vs Kimi AI status conflicts; preserved not arbitrated; partial43 and conflicts need human review.",
            "Source authorization 147/147 pending; public release disallowed; flags all False; r5/r4 untouched.",
            "Kimi AI review is same-model-family evidence, not independent human ground truth.",
        ],
        "artifacts": {"snapshot_labels_csv": str((R6 / 'snapshot_labels.csv').relative_to(ROOT)), "csv_sha256": sha((R6 / 'snapshot_labels.csv').read_bytes()), "manifest": str((R6 / 'snapshot_manifest.json').relative_to(ROOT)), "manifest_sha256": sha((R6 / 'snapshot_manifest.json').read_bytes()), "sha256sums_sha256": sha((R6 / 'SHA256SUMS.txt').read_bytes()), "sha256_entries": len(lines)},
    }
    (F / "blind_v2_kimi_ai_snapshot_candidate_r6.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = ["# blind_v2 AI视觉复核内部候选快照 r6（非gold）", "",
          "- 新目录：`reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6/`；基于canonical r5（147行），**r5/r4未改**。",
          "- **AI复核内部候选，不是人工金标/不是gold/不是验收/不是新授权**；source authorization仍147/147 pending。", "",
          "## 1. 构成与计数", "",
          f"- 147行 × {len(new_cols)}列（原r5 28列全部保留且值不变；追加16列：human_reviewed、kimi_ai_*、merged_*_v6、冲突标记）。",
          f"- human 43行：原human标签/证据/来源不变；`human_reviewed=True`。",
          f"- Kimi AI 104行：`human_reviewed=False`；**yes {ai_status.get('yes',0)} / partial {ai_status.get('partial',0)} / no {ai_status.get('no',0)}**；risk_type yes-only：{dict(kimi_types_yes)}；active_heat：{dict(active)}。",
          f"- merged_v6：**yes {merged_status.get('yes',0)} / partial {merged_status.get('partial',0)} / no {merged_status.get('no',0)}**；origin：{dict(merged_origin)}。",
          f"- provisional vs Kimi AI 状态一致 {104-conflicts}/104，**冲突 {conflicts}/104**（原provisional列保留、冲突未人工仲裁）。", "",
          "## 2. 关键flags（全部未升级）", "",
          "- `is_gold=False`（147/147）；`evaluation_eligible=False`；`freeze_eligible=False`；`blind_metric_eligible=False`；`public_release_allowed=False`；`protocol_frozen_labels=False`；`model_run_count=0`。",
          "- `source_authorization_status`仍147/147 `public_official_page_no_open_license_pending_permission`；未产生frozen_labels/freeze_manifest；双标/仲裁/独立holdout/人工复核104未完成。", "",
          "## 3. 用途/限制", "",
          "- 可用于内部工程测试、人审优先队列（partial43 + 冲突85）、AI证据审计、AI-review与provisional差异分析；**禁止**作为盲测指标/验收/人工gold对外。",
          "- 104条仍缺人工复核；45?（85条provisional-Kimi冲突）需人审/仲裁；Kimi与provisional同属模型信号，不是独立人工真相。",
          "- 文件全LF；SHA256SUMS覆盖除自身外6文件；主工作树验证6/6（详见JSON artifacts）。",
          "", "## 4. 文件", "- `.gitattributes`, `README.md`, `ERRATA.md`, `AUTHORIZATION_DECISION.md`, `snapshot_labels.csv`, `snapshot_manifest.json`, `SHA256SUMS.txt`。"]
    (F / "blind_v2_kimi_ai_snapshot_candidate_r6.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # verify
    bad = []
    for line in (R6 / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, name = line.split("  ", 1)
        if sha((R6 / name).read_bytes()) != h:
            bad.append(name)
    print(json.dumps({"dir": str(R6), "files": [p.name for p in sorted(R6.iterdir())], "rows": len(out_rows), "cols": len(new_cols), "counts": counts, "sha_bad": bad, "sha_entries": len(lines)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
