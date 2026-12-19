"""Build gold snapshot r766 after user H1/H2 human adjudication + internal evaluation approval (user r766)."""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "reports" / "real_ehs_blind_v2_snapshots"
OLD = S / "v20261220_model_consensus_gold_r761"
OUT = S / "v20261220_gold_r766"
F = ROOT / "reports" / "fusion"
RAW_H1 = "H1中应该是partial，因为这个应该是实验中配置完的临时锥形瓶和烧杯，所以没有标签"
RAW_H2 = "H2no，不知桶内是什么，仅仅作为警告，不算风险"


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    old_manifest = json.loads((OLD / "snapshot_manifest.json").read_text(encoding="utf-8"))
    old_sha = sha(OLD / "snapshot_labels.csv")
    rows = list(csv.DictReader((OLD / "snapshot_labels.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 147
    cols = list(rows[0].keys())
    newcols = [c for c in cols if c not in ("internal_eval_eligible", "external_acceptance_eligible", "public_release_allowed", "internal_blind_metric_eligible")] + ["internal_eval_eligible", "internal_blind_metric_eligible", "external_acceptance_eligible", "public_release_allowed"]
    out = []
    for r in rows:
        rr = dict(r); sid = rr["sample_id"]
        if sid == "bv2_0091":
            rr.update({"gold_label": "True", "gold_status": "partial", "gold_risk_types": "reagent_management", "gold_basis": "user_wechat_human_adjudication_r766", "gold_label_origin": "human_wechat", "model_consensus_outcome": "user_human_adjudication_r766", "human_review_required": "False", "human_review_reason": ""})
        elif sid == "bv2_0142":
            rr.update({"gold_label": "True", "gold_status": "no", "gold_risk_types": "", "gold_basis": "user_wechat_human_adjudication_r766", "gold_label_origin": "human_wechat", "model_consensus_outcome": "user_human_adjudication_r766", "human_review_required": "False", "human_review_reason": ""})
        elif rr["gold_label"] != "True":
            raise RuntimeError(f"unexpected non-gold row {sid}")
        # user r766 approved internal evaluation only; source authorization still pending -> not public/external acceptance
        rr["evaluation_eligible"] = "True" if rr["gold_label"] == "True" else "False"
        rr["blind_metric_eligible"] = "True" if rr["gold_label"] == "True" else "False"
        rr["internal_eval_eligible"] = "True" if rr["gold_label"] == "True" else "False"
        rr["internal_blind_metric_eligible"] = "True" if rr["gold_label"] == "True" else "False"
        rr["external_acceptance_eligible"] = "False"
        rr["public_release_allowed"] = "False"
        rr["freeze_eligible"] = "False"
        rr["is_gold"] = "False"
        out.append(rr)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / ".gitattributes").write_text("* text eol=lf\n", encoding="utf-8", newline="\n")
    with (OUT / "snapshot_labels.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=newcols, lineterminator="\n"); w.writeheader(); w.writerows(out)
    gold = [x for x in out if x["gold_label"] == "True"]
    counts = {"candidates": 147, "gold_label_true": len(gold), "gold_label_false": 147 - len(gold), "human_review_required": sum(1 for x in out if x["human_review_required"] == "True"),
              "gold_status_counts": dict(Counter(x["gold_status"] for x in out)), "gold_basis_counts": dict(Counter(x["gold_basis"] for x in out)),
              "gold_yes_risk_types": dict(Counter(t for x in out if x["gold_status"] == "yes" for t in x["gold_risk_types"].split(";") if t)),
              "human_wechat": sum(1 for x in out if x["gold_label_origin"] == "human_wechat"), "model_consensus": sum(1 for x in out if x["gold_label_origin"].startswith("model_consensus")),
              "internal_eval_eligible_true": sum(1 for x in out if x["internal_eval_eligible"] == "True"), "external_acceptance_eligible_true": sum(1 for x in out if x["external_acceptance_eligible"] == "True"),
              "public_release_allowed_true": sum(1 for x in out if x["public_release_allowed"] == "True"), "is_gold_true": sum(1 for x in out if x["is_gold"] == "True"),
              "source_authorization_counts": dict(Counter(x["source_authorization_status"] for x in out))}
    manifest = {"snapshot_id": "blind_v2_v20261220_gold_r766", "version": "2026-12-20.8-gold-r766", "created_at": "2026-12-20T05:25:00+08:00", "snapshot_type": "internal_eval_gold_after_user_adjudication_r766",
                "is_gold": False, "freeze_eligible": False, "source_authorization_status": "public_official_page_no_open_license_pending_permission (147/147)",
                "internal_evaluation_allowed": True, "internal_evaluation_allowed_by_user": "user r766 '4.可以'", "internal_eval_eligible": True, "internal_blind_metric_eligible": True,
                "external_acceptance_eligible": False, "public_release_allowed": False, "protocol_frozen_labels": False,
                "gold_label_status": "147/147 gold_label: human45 (43 original user-wechat + H1/H2 user adjudication r766) + model-consensus102 (user-authorized r761); internal evaluation allowed; source auth pending; not public; not human double annotation",
                "gold_basis_definitions": {"user_wechat_human_label_r5": "43 original user-wechat human labels (r5) unchanged", "user_wechat_human_adjudication_r766": "2 user-wechat human adjudications: H1 bv2_0091 -> partial, reagent_management (freshly prepared conical flasks/beakers, no labels); H2 bv2_0142 -> no (drums unknown content, warning only, not risk)", "user_authorized_3model_consensus_r761": "102 provisional-only rows passing Kimi-facts -> Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4 judges -> two agree -> third-model rejudge agrees => gold (not human double annotation)"},
                "H1_H2_user_quotes": {"H1": RAW_H1, "H2": RAW_H2}, "H1_H2_rulings": {"bv2_0091": {"gold_status": "partial", "gold_risk_types": ["reagent_management"]}, "bv2_0142": {"gold_status": "no", "gold_risk_types": []}},
                "counts": counts, "inputs": {"base_snapshot_r761": {"path": str(OLD.relative_to(ROOT)), "snapshot_labels_sha256": old_sha, "manifest_sha256": sha(OLD / "snapshot_manifest.json")}, "gold_after_human_report": "reports/fusion/blind_v2_gold_after_human_r766.json"},
                "limitations": ["147/147 gold_label = human45 + user-authorized model-consensus102; NOT a full human double-annotation gold set (102 are AI consensus).", "User r766 approved internal evaluation only; source authorization remains pending 147/147; no public release; external acceptance eligibility false.", "Human adjudications H1/H2 are single-user-wechat; H1 risk type reagent_management inferred by Lead from user's reason (temporary conical flasks/beakers without labels); correct if user says otherwise.", "Model consensus gold derived from Kimi facts; facts lacked PPE descriptions -> ppe_missing=0 input blindspot; consensus partial labels remain gray.", "Old r5/r6/r7/r761 snapshots untouched."],
                "files_snapshot_dir": str(OUT.relative_to(ROOT)), "outputs": []}
    (OUT / "snapshot_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (OUT / "README.md").write_text("\n".join([
        "# blind_v2 gold快照 r766（H1/H2用户裁决完成；内部评测可用；来源授权仍pending）", "",
        "- 在r761金标候选快照基础上：H1=bv2_0091→**partial（试剂管理；临时锥形瓶/烧杯配置完无标签）**；H2=bv2_0142→**no（桶内未知，仅警告不算风险）**。",
        f"- **147/147 gold_label=True**：human_wechat **45**（原43+H1/H2）+ 用户授权模型共识 **102**；human_review_required=0。",
        f"- gold_status：yes **{counts['gold_status_counts'].get('yes',0)}** / partial **{counts['gold_status_counts'].get('partial',0)}** / no **{counts['gold_status_counts'].get('no',0)}**（含human45）。",
        "- 用户r766“4.可以”→ **仅内部评测/内部盲测可用**；`is_gold=false`、`external_acceptance_eligible=false`、`public_release_allowed=false`；**source authorization 147 pending**；不是人工双标gold、不对外、不是最终验收。",
        "- 102共识金标=Kimi事实→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4→两票一致→第三模型复判同意；非人工双标；与Kimi最终一致97/104（r762审计）。",
        "- facts无PPE穿戴描述→ppe_missing=0是输入盲区；consensus partial14仍灰；H1类型为Lead据用户理由推断（reagent_management），若用户纠正以用户为准。",
        "- r5/r6/r7/r761未改。",
    ]) + "\n", encoding="utf-8", newline="\n")
    (OUT / "AUTHORIZATION_DECISION.md").write_text("\n".join([
        "# 授权记录 — r766内部评测gold（非对外/非来源授权）", "",
        "- 用户r766：“4.可以” → 同意把模型共识金标+human43用于**内部评测**；Lead解释并已记录 `user_decisions_r766.md`。",
        "- 用户r767：H1 partial（试剂管理，临时配置无标签）；H2 no（桶内未知，仅警告）。→ gold_label 147/147。",
        "- 来源图片授权仍147/147 pending；public_release_allowed=false；external_acceptance_eligible=false；不发原图、不对外宣称公开可用。",
        "- 102条模型共识金标不是人工双标；human45为user-wechat标签（43 r5 +2 r766）。",
    ]) + "\n", encoding="utf-8", newline="\n")
    (OUT / "ERRATA.md").write_text("\n".join([
        "# ERRATA — r766 gold snapshot", "",
        "- H1 bv2_0091: model consensus human review -> user partial, risk_types=[reagent_management] (user reason: experiment prepared temporary conical flasks/beakers, no labels; risk type inferred).",
        "- H2 bv2_0142: model consensus human review -> user no, risk_types=[] (drums content unknown; warning only, not risk).",
        "- gold_label 147/147: human_wechat45 + model_consensus102. gold_status yes24/partial23/no100.",
        "- Internal evaluation allowed per user r766; source auth pending; is_gold=false; public=false; external acceptance false.",
        "- Old r761/r7/r6/r5 untouched.",
    ]) + "\n", encoding="utf-8", newline="\n")
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(f"{sha(p)}  {p.name}" for p in files) + "\n", encoding="utf-8", newline="\n")
    bad = []
    for line in (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, n = line.split("  ", 1)
        if sha(OUT / n) != h: bad.append(n)
    assert not bad and sha(OLD / "snapshot_labels.csv") == old_sha
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    manifest["outputs"] = [{"path": str((OUT / "snapshot_labels.csv").relative_to(ROOT)), "bytes": (OUT / "snapshot_labels.csv").stat().st_size, "sha256": sha(OUT / "snapshot_labels.csv")}]
    (OUT / "snapshot_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    # regenerate SHA after manifest update
    files = sorted(p for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(f"{sha(p)}  {p.name}" for p in files) + "\n", encoding="utf-8", newline="\n")
    rep = {"schema": "blind-v2-gold-after-human-r766-v1", "generated_at": "2026-12-20T05:25:00+08:00", "snapshot_dir": str(OUT.relative_to(ROOT)), "counts": counts, "H1": {"sample_id": "bv2_0091", "gold_status": "partial", "gold_risk_types": ["reagent_management"], "user_quote": RAW_H1, "type_inferred_by_lead": True}, "H2": {"sample_id": "bv2_0142", "gold_status": "no", "gold_risk_types": [], "user_quote": RAW_H2}, "internal_evaluation_allowed": True, "internal_eval_eligible": True, "external_acceptance_eligible": False, "public_release_allowed": False, "is_gold": False, "source_auth_pending": 147, "sha_bad": bad, "sha_entries": len(files), "old_r761_snapshot_labels_sha256": old_sha, "old_r761_unchanged": True, "limitations": manifest["limitations"]}
    (F / "blind_v2_gold_after_human_r766.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = ["# blind_v2 gold快照 r766（H1/H2用户裁决后）", "", "- **H1=bv2_0091 → partial / 试剂管理**（用户：实验中配置完的临时锥形瓶/烧杯，无标签；类型由Lead据语境推断）；**H2=bv2_0142 → no / []**（桶内未知，仅警告不算风险）。", f"- **gold_label 147/147**：human_wechat45（原43+H1/H2）+ 用户授权模型共识102；human_review_required=0。", f"- gold_status（含human45）：**yes {counts['gold_status_counts'].get('yes',0)} / partial {counts['gold_status_counts'].get('partial',0)} / no {counts['gold_status_counts'].get('no',0)}**；gold_basis：{counts['gold_basis_counts']}。", "- **内部评测可用**（用户r766“4.可以”）：internal_eval_eligible=True/internal_blind_metric_eligible=True；但**is_gold=false / external_acceptance_eligible=false / public_release_allowed=false / source auth 147 pending**；不是人工双标gold、不对外、不是最终验收。", "- 102共识金标=Kimi事实→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4→两票一致→第三模型复判；与Kimi最终一致97/104；facts无PPE穿戴→ppe_missing=0盲区；consensus partial14仍灰。", "- 旧r5/r6/r7/r761未改（r761 SHA保持）；新快照7文件LF/SHA校验。"]
    (F / "blind_v2_gold_after_human_r766.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "sha_bad": bad, "sha_entries": len(files), "files": [p.name for p in sorted(OUT.iterdir())], "old_r761_unchanged": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
