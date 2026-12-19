"""Build blind_v2 model-consensus gold-label snapshot candidate r761 (user decision #4).

Per-row gold_label=True for 43 human-labeled rows + 102 consensus-gold rows;
2 all-three-different rows remain human_review_required. Overall snapshot is_gold=false
because 2 rows not gold and source authorization is pending; old snapshots untouched.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "reports" / "real_ehs_blind_v2_snapshots"
R5 = SNAP / "v20261220_lf_canonical_r5"
OUT = SNAP / "v20261220_model_consensus_gold_r761"
F = ROOT / "reports" / "fusion"
GOLD = F / "blind_v2_model_consensus_gold_r761.json"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    gmap = {x["sample_id"]: x for x in gold["gold"]}
    hmap = {x["sample_id"]: x for x in gold["human_review"]}
    rows = list(csv.DictReader((R5 / "snapshot_labels.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 147
    orig_cols = list(rows[0].keys())
    new_cols = orig_cols + [
        "gold_label", "gold_status", "gold_risk_types", "gold_basis", "gold_label_origin",
        "model_consensus_outcome", "model_consensus_pair_models", "model_consensus_third_model",
        "model_consensus_rejudge_part", "human_review_required", "human_review_reason",
    ]
    out = []
    for r in rows:
        sid = r["sample_id"]; rr = dict(r)
        is_human = bool(r.get("human_visual_status"))
        if is_human:
            rr.update({"gold_label": "True", "gold_status": r["human_visual_status"],
                       "gold_risk_types": r.get("human_risk_type", ""), "gold_basis": "user_wechat_human_label_r5",
                       "gold_label_origin": "human_wechat", "model_consensus_outcome": "",
                       "model_consensus_pair_models": "", "model_consensus_third_model": "",
                       "model_consensus_rejudge_part": "", "human_review_required": "False", "human_review_reason": ""})
        elif sid in gmap:
            g = gmap[sid]
            rr.update({"gold_label": "True", "gold_status": g["gold_status"], "gold_risk_types": ";".join(g["gold_risk_types"]),
                       "gold_basis": "user_authorized_3model_consensus_r761", "gold_label_origin": "model_consensus_qwen38_deepseekv41_glm54",
                       "model_consensus_outcome": g["outcome"], "model_consensus_pair_models": "+".join(g["pair_models"]),
                       "model_consensus_third_model": g["third_model"], "model_consensus_rejudge_part": g.get("rejudge_part", ""),
                       "human_review_required": "False", "human_review_reason": ""})
        elif sid in hmap:
            h = hmap[sid]
            rr.update({"gold_label": "False", "gold_status": "human_review_required", "gold_risk_types": "",
                       "gold_basis": "", "gold_label_origin": "", "model_consensus_outcome": h["outcome"],
                       "model_consensus_pair_models": "", "model_consensus_third_model": "",
                       "model_consensus_rejudge_part": "", "human_review_required": "True",
                       "human_review_reason": "three_judges_all_different"})
        else:
            raise RuntimeError(f"missing consensus mapping for {sid}")
        # gold is a label-level column, not an overall snapshot freeze; keep eligibility flags conservative
        for flag in ("evaluation_eligible", "freeze_eligible", "blind_metric_eligible"):
            rr[flag] = "False"
        rr["is_gold"] = "False"  # snapshot-level: 2 rows pending + source authorization pending
        out.append(rr)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / ".gitattributes").write_text("* text eol=lf\n", encoding="utf-8", newline="\n")
    with (OUT / "snapshot_labels.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=new_cols, lineterminator="\n"); w.writeheader(); w.writerows(out)

    counts = {
        "candidates": 147,
        "gold_label_true": sum(1 for x in out if x["gold_label"] == "True"),
        "gold_label_false_human_review": sum(1 for x in out if x["gold_label"] == "False"),
        "human_wechat_gold": sum(1 for x in out if x["gold_basis"] == "user_wechat_human_label_r5"),
        "model_consensus_gold": sum(1 for x in out if x["gold_basis"] == "user_authorized_3model_consensus_r761"),
        "consensus_gold_status_counts": dict(Counter(x["gold_status"] for x in out if x["gold_basis"] == "user_authorized_3model_consensus_r761")),
        "consensus_gold_yes_risk_types": dict(Counter(t for x in out if x["gold_basis"] == "user_authorized_3model_consensus_r761" and x["gold_status"] == "yes" for t in x["gold_risk_types"].split(";") if t)),
        "human_review_required": [x["sample_id"] for x in out if x["human_review_required"] == "True"],
        "source_authorization_counts": dict(Counter(x["source_authorization_status"] for x in out)),
        "is_gold_true_count": 0, "evaluation_eligible_true_count": 0, "blind_metric_eligible_true_count": 0,
    }
    manifest = {
        "snapshot_id": "blind_v2_v20261220_model_consensus_gold_r761", "version": "2026-12-20.7-model-consensus-gold-r761",
        "created_at": "2026-12-20T03:30:00+08:00", "snapshot_type": "internal_model_consensus_gold_candidate_per_user_r761",
        "is_gold": False, "blind_metric_eligible": False, "public_release_allowed": False, "protocol_frozen_labels": False,
        "gold_label_status": "partial_145_of_147_human43_plus_consensus102; 2 human_review_required; source auth pending",
        "user_authorization_ref": "reports/fusion/user_decisions_r761.md item4 + user_decisions_r761 item5 human confirm pending",
        "gold_basis_definitions": {
            "user_wechat_human_label_r5": "43 existing user-wechat human labels from r5; original values preserved",
            "user_authorized_3model_consensus_r761": "102 provisional-only rows passing user r761 procedure: Kimi facts -> Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4 independent judges -> two agree -> third-model rejudge agrees => gold (NOT human double annotation)",
        },
        "counts": counts,
        "inputs": {"base_snapshot_r5": {"path": str(R5.relative_to(ROOT)), "snapshot_labels_sha256": sha((R5 / "snapshot_labels.csv").read_bytes()), "manifest_sha256": sha((R5 / "snapshot_manifest.json").read_bytes())},
                   "consensus_report": {"path": "reports/fusion/blind_v2_model_consensus_gold_r761.json", "sha256": sha(GOLD.read_bytes())}},
        "source_authorization_status": "public_official_page_no_open_license_pending_permission (147/147)",
        "limitations": ["Per-row gold_label marks user-authorized model-consensus labels and user-wechat human labels; NOT independent human double-annotation gold for the 102 consensus rows.", "2 rows (bv2_0091,bv2_0142) remain human_review_required and gold_label=False.", "Overall snapshot is_gold=false and blind_metric_eligible=false: 2 rows not gold + source authorization pending; no public release.", "Kimi facts lacked PPE wear descriptions -> ppe_missing=0 is an input blind spot, not evidence of PPE compliance.", "Gold partial labels (14 consensus partial) remain gray; operational auto-decision should be cautious.", "r5/r6/r7 untouched; old human/provisional fields preserved."],
        "files_snapshot_dir": "reports/real_ehs_blind_v2_snapshots/v20261220_model_consensus_gold_r761",
        "outputs": [{"path": "reports/real_ehs_blind_v2_snapshots/v20261220_model_consensus_gold_r761/snapshot_labels.csv", "bytes": (OUT / "snapshot_labels.csv").stat().st_size, "sha256": sha((OUT / "snapshot_labels.csv").read_bytes())}],
    }
    (OUT / "snapshot_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (OUT / "README.md").write_text("\n".join([
        "# blind_v2 模型共识金标候选快照 r761（用户r761决策#4）", "",
        "- 依据：用户2026-12-20 03:02回复“走kimi…3个不同模型…两票一致交第三个复判…一致可直接金标…三个都不一致再走人工复核”。",
        "- 基础：canonical r5（147行×28列）原值保留；追加 gold_label/gold_status/gold_risk_types/gold_basis/model_consensus_* 等列。",
        f"- **逐行gold_label**：True {counts['gold_label_true']}/147（human_wechat 43 + model_consensus 102）；False 2/147（kv2_0091/bv2_0142转人工复核）。",
        f"- 共识金标（102）：no73/yes15/partial14；yes类型 reagent10/food2/spill2/heat1；gold_basis=user_authorized_3model_consensus_r761（非人工双标gold）。",
        "- **整体快照 is_gold=false / blind_metric_eligible=false / public_release_allowed=false**：2行未金标 + source authorization 147 pending；不是完整冻结金标集，不对外。",
        "- 模型：Qwen3.8-Flash + DeepSeek-V4.1-Flash + GLM-5.4（第三模型复判GLM 101条/Qwen 1条）；Kimi仅列事实；完整审计见 reports/fusion/blind_v2_model_consensus_gold_r761.json。",
        "- 限制：共识金标非人工双标；facts缺PPE穿戴描述→ppe_missing=0是输入盲区；gold partial14仍灰；旧r5/r6/r7未改。",
    ]) + "\n", encoding="utf-8", newline="\n")
    (OUT / "AUTHORIZATION_DECISION.md").write_text("\n".join([
        "# 授权记录 — 模型共识金标候选 r761（非新版权授权）", "",
        "- 用户r761决策#4（2026-12-20 03:02）：授权Kimi列事实→3个不同模型判定→两票一致交第三个模型复判→一致可直接金标；三个都不一致再走人工复核。",
        "- 本快照按该流程把102条共识记录标为gold_label；43条user-wechat human标签沿用r5原值；2条全不一致保持human_review_required。",
        "- **source image authorization 仍147/147 pending；public release disallowed；不是对外发布许可；不是新版权授权。**",
        "- 整体is_gold=false（2条未金标+source auth pending）；本快照为内部金标候选，不覆盖r5/r6/r7。",
    ]) + "\n", encoding="utf-8", newline="\n")
    (OUT / "ERRATA.md").write_text("\n".join([
        "# ERRATA — r761 model-consensus gold candidate", "",
        "- 新增快照，不修改旧r5/r6/r7；r5原28列147行值不变；43 human行原值不变；104 provisional原字段保留。",
        "- gold_label=True: human43 + consensus102; gold_label=False: bv2_0091, bv2_0142 (all three judges different -> human review).",
        "- 共识status no73/yes15/partial14; gold partial14 still gray; gold_basis user_authorized_3model_consensus_r761 (not human double annotation).",
        "- overall is_gold=false/blind_metric_eligible=false; source auth pending147; public_release_allowed=false.",
        "- 模型替换审计：MiniMax-M4 QUOTA402→StepFun step-5 402→DeepSeek-V4.1-Flash入列；3裁判=Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4。",
    ]) + "\n", encoding="utf-8", newline="\n")
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(f"{sha(p.read_bytes())}  {p.name}" for p in files) + "\n", encoding="utf-8", newline="\n")

    bad = []
    for line in (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, n = line.split("  ", 1)
        if sha((OUT / n).read_bytes()) != h: bad.append(n)
    # report json/md
    rep = {"schema": "blind-v2-model-consensus-gold-snapshot-r761-v1", "generated_at": "2026-12-20T03:32:00+08:00", "snapshot_dir": str(OUT.relative_to(ROOT)), "counts": counts, "manifest_is_gold": False, "sha_bad": bad, "sha_entries": len(files), "source_auth_pending": 147, "gold_basis": manifest["gold_basis_definitions"], "limitations": manifest["limitations"]}
    (F / "blind_v2_model_consensus_gold_snapshot_r761.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = ["# blind_v2 模型共识金标候选快照 r761", "", "- 新目录 `reports/real_ehs_blind_v2_snapshots/v20261220_model_consensus_gold_r761/`；基于canonical r5（147行原值保留）；旧r5/r6/r7未改。", f"- **逐行 gold_label=True {counts['gold_label_true']}/147**（human_wechat 43 + 模型共识 102）；**False 2**（{', '.join(counts['human_review_required'])} 转人工）。", f"- 共识金标102：no {counts['consensus_gold_status_counts'].get('no',0)} / yes {counts['consensus_gold_status_counts'].get('yes',0)} / partial {counts['consensus_gold_status_counts'].get('partial',0)}；yes类型 {counts['consensus_gold_yes_risk_types']}。", "- **整体 is_gold=false / blind_metric_eligible=false / source auth147 pending / public_release=false**：2行未金标+来源授权未解，不是完整冻结金标集。", "- 金标依据：user_authorized_3model_consensus_r761（模型共识，非人工双标）；human_wechat 43沿用用户标签。", "- 重要限制：事实层没有PPE穿戴描述→ppe_missing=0是输入盲区；gold partial14仍灰；共识非人工双标gold；不用于对外/验收。", "", "文件：README/ERRATA/AUTHORIZATION_DECISION/SHA256SUMS/snapshot_labels.csv/snapshot_manifest.json（7文件，全LF）。"]
    (F / "blind_v2_model_consensus_gold_snapshot_r761.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "sha_bad": bad, "sha_entries": len(files), "files": [p.name for p in sorted(OUT.iterdir())]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
