#!/usr/bin/env python3
"""Build the versioned, internal-only blind_v2 provisional+human-override snapshot (NOT gold).

Per readiness audit: strict protocol frozen_labels/freeze_manifest are NOT produced (conditions unmet:
only verbal internal user instruction; 43/147 human-covered; human yes rows missing type/evidence;
bv2_0097 conflict pending; 104 provisional-only rows never human-reviewed). This script only writes
a NEW versioned directory under reports/real_ehs_blind_v2_snapshots/, never modifies source tables.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADJ = ROOT / "reports/real_ehs_blind_v2_adjudication"
SNAP_ROOT = ROOT / "reports/real_ehs_blind_v2_snapshots"
SNAP_ID = "v20261219_provisional_human_override"
OUT_DIR = SNAP_ROOT / SNAP_ID
TZ = timezone(timedelta(hours=8))

SOURCES = [
    "reports/real_ehs_blind_v2_candidates/manifest.json",
    "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv",
    "reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv",
    "reports/real_ehs_blind_v2_adjudication/kimi_third_pass.jsonl",
    "reports/real_ehs_blind_v2_adjudication/provisional_labels_third_pass.csv",
    "reports/real_ehs_blind_v2_adjudication/kimi_hard_disagreements.csv",
    "reports/real_ehs_blind_v2_adjudication/human_review_hard25.csv",
    "reports/real_ehs_blind_v2_adjudication/no_label_human_review.csv",
    "reports/real_ehs_blind_v2_adjudication/human_reply_log.md",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_meta(rel: str) -> dict:
    p = ROOT / rel
    return {"path": rel, "bytes": p.stat().st_size, "sha256": sha(p), "mtime_iso": datetime.fromtimestamp(p.stat().st_mtime, TZ).isoformat(timespec="seconds")}


def read_csv(path: Path):
    return list(csv.DictReader(path.open(encoding="utf-8-sig")))


def main():
    global OUT_DIR, SNAP_ID
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-id", default=SNAP_ID, help="new versioned snapshot directory name (append-only)")
    ap.add_argument("--version", default="2026-12-19.1", help="manifest version label")
    ap.add_argument("--force", action="store_true", help="overwrite this exact snapshot dir only")
    args = ap.parse_args()
    SNAP_ID = args.snapshot_id
    OUT_DIR = SNAP_ROOT / SNAP_ID
    if OUT_DIR.exists() and not args.force:
        raise SystemExit(f"snapshot exists (append-only rule): {OUT_DIR}")
    if OUT_DIR.exists() and args.force:
        # Only for an unpublished in-progress draft with the exact snapshot dir; never use after release freeze.
        if OUT_DIR.parent.resolve() != SNAP_ROOT.resolve() or OUT_DIR.name != SNAP_ID:
            raise SystemExit("refusing force outside exact snapshot dir")
        shutil.rmtree(OUT_DIR)
    now = datetime.now(TZ).isoformat(timespec="seconds")
    prov = read_csv(ADJ / "provisional_labels_third_pass.csv")
    hard = read_csv(ADJ / "human_review_hard25.csv")
    nlab = read_csv(ADJ / "no_label_human_review.csv")
    assert len(prov) == 147 and len(hard) == 25 and len(nlab) == 22
    # human status fields by sample; detect overlap conflicts (bv2_0097 hard=no vs no_label=partial)
    human = {}
    for r in hard:
        e = human.setdefault(r["sample_id"], {"hard": None, "no_label": None})
        if (r.get("human_visual_status") or "").strip(): e["hard"] = r
    for r in nlab:
        e = human.setdefault(r["sample_id"], {"hard": None, "no_label": None})
        if (r.get("human_visual_status") or "").strip(): e["no_label"] = r
    conflicts = []
    for sid, e in sorted(human.items()):
        h, n = e["hard"], e["no_label"]
        if h and n and (h.get("human_visual_status") or "").strip() != (n.get("human_visual_status") or "").strip():
            conflicts.append({"sample_id": sid, "hard25_status": h.get("human_visual_status"), "no_label_status": n.get("human_visual_status"), "note": "pending user confirmation; excluded from merged status counts"})
    conflict_ids = {c["sample_id"] for c in conflicts}
    out_rows, detail_missing = [], []
    for p in prov:
        sid = p["sample_id"]; e = human.get(sid, {}); h = e.get("hard"); n = e.get("no_label")
        h_status = None; h_risk = ""; h_ev = ""; h_rev = ""; h_at = ""
        for src in (h, n):
            if src and (src.get("human_visual_status") or "").strip():
                st = src["human_visual_status"].strip()
                if h_status and st != h_status:
                    pass  # conflict handled below
                h_status, h_risk, h_ev = st, (src.get("human_risk_type") or "").strip(), (src.get("human_evidence_visual") or "").strip()
                h_rev, h_at = (src.get("reviewer") or "").strip(), (src.get("reviewed_at") or "").strip()
        human_reviewed = h_status is not None
        conflict = sid in conflict_ids
        merged_status = "conflict_pending" if conflict else (h_status or p.get("provisional_status") or "")
        origin = "conflict_pending" if conflict else ("human_wechat" if human_reviewed else "provisional_model")
        # never backfill human fields; merged risk/evidence use human values first, then clearly-marked provisional fallback.
        if conflict:
            merged_risk, risk_origin, merged_ev, ev_origin = "", "conflict_pending", "", "conflict_pending"
        elif human_reviewed:
            merged_risk = h_risk or ((p.get("provisional_risk_type") or "") if merged_status in ("yes", "partial") else "")
            risk_origin = "human_wechat" if h_risk else ("provisional_fallback" if merged_risk else "missing")
            merged_ev = h_ev or ((p.get("kimi_evidence") or "") if merged_status in ("yes", "partial") else "")
            ev_origin = "human_wechat" if h_ev else ("provisional_fallback" if merged_ev else "missing")
        else:
            merged_risk = (p.get("provisional_risk_type") or p.get("risk_type") or "") if merged_status in ("yes", "partial") else ""
            risk_origin = "provisional_model" if merged_risk else "missing"
            merged_ev = (p.get("kimi_evidence") or "") if merged_status in ("yes", "partial") else ""
            ev_origin = "provisional_model" if merged_ev else "missing"
        detail_complete = (not human_reviewed) and False  # only human rows can have human detail
        if human_reviewed:
            detail_complete = True if merged_status == "no" else bool(h_risk and h_ev)
            if not detail_complete:
                detail_missing.append({"sample_id": sid, "human_visual_status": h_status, "human_risk_type": h_risk, "human_evidence_visual": h_ev, "table": "hard25" if h else "no_label"})
        out = {
            "sample_id": sid, "file_path": p["file_path"], "sha256": p["sha256"],
            "provisional_status": p.get("provisional_status") or "", "provisional_basis": p.get("basis") or "",
            "provisional_risk_type": p.get("provisional_risk_type") or p.get("risk_type") or "",
            "first_status": p.get("first_status") or "", "second_status": p.get("second_status") or "", "kimi_status": p.get("kimi_status") or "",
            "human_visual_status": h_status or "", "human_risk_type": h_risk, "human_evidence_visual": h_ev, "human_reviewer": h_rev, "human_reviewed_at": h_at,
            "merged_visual_status": merged_status, "merged_status_origin": origin,
            "merged_risk_type": merged_risk, "merged_risk_type_origin": risk_origin,
            "merged_evidence": merged_ev, "merged_evidence_origin": ev_origin,
            "human_detail_complete": detail_complete if human_reviewed else "",
            "source_authorization_status": p.get("authorization_status") or "",
            "snapshot_authorization": "internal_snapshot_only_by_user_wechat_2026-12-19",
            "is_gold": False, "evaluation_eligible": False, "freeze_eligible": False, "blind_metric_eligible": False,
            "notes": ("user verbal authorization = internal snapshot only; source license/authorization remains pending; "
                      + ("CONFLICT hard25=no vs no_label=partial pending user confirmation" if conflict else "")),
        }
        out_rows.append(out)
    assert len(out_rows) == 147
    fields = list(out_rows[0].keys())
    OUT_DIR.mkdir(parents=True, exist_ok=False)
    snap_csv = OUT_DIR / "snapshot_labels.csv"
    with snap_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(out_rows)
    # counts
    merged_counts = Counter(r["merged_visual_status"] for r in out_rows)
    human_rows = [r for r in out_rows if r["human_visual_status"]]
    prov_only = [r for r in out_rows if not r["human_visual_status"]]
    # 0097 has conflicting human statuses -> count once as conflict_pending (do not count it as yes/partial/no)
    human_status_counts = Counter(r["merged_visual_status"] for r in human_rows)
    inputs_meta = [file_meta(rel) for rel in SOURCES if (ROOT / rel).exists()]
    manifest = {
        "snapshot_id": "blind_v2_" + SNAP_ID, "version": args.version, "created_at": now,
        "snapshot_type": "internal_versioned_provisional_human_override_snapshot",
        "is_gold": False, "blind_metric_eligible": False, "public_release_allowed": False, "protocol_frozen_labels": False,
        "protocol_version_reference": "v1.0", "dataset": "real_ehs_blind_v2",
        "owner_instruction": {"user_quote": "nolabel再發給我一次，buildv2可以先凍結", "recorded_at": now, "channel": "wechat",
                              "scope": "internal versioned snapshot only; does NOT constitute source-image license clearance or protocol gold freeze",
                              "note": "captured as direct user instruction; exact WeChat UI timestamp not available"},
        "counts": {"candidates": len(out_rows), "human_unique": len(human_rows), "provisional_only": len(prov_only),
                   "human_status_counts": dict(human_status_counts), "merged_status_counts": dict(merged_counts),
                   "human_detail_missing": len(detail_missing), "conflicts": len(conflicts),
                   "provisional_status_counts": dict(Counter(r["provisional_status"] for r in out_rows)),
                   "source_authorization_counts": dict(Counter(r["source_authorization_status"] for r in out_rows))},
        "conflicts_pending": conflicts, "human_detail_missing": detail_missing,
        "detail_missing_ids": [x["sample_id"] for x in detail_missing],
        "inputs": inputs_meta,
        "outputs": [{"path": str(snap_csv.relative_to(ROOT)), "bytes": snap_csv.stat().st_size, "sha256": sha(snap_csv)}],
        "limitations": [
            "This is an internal frozen snapshot, NOT protocol v1.0 frozen_labels/freeze_manifest gold set.",
            "Only 43/147 rows have human_visual_status (hard25 25 + no-label22, 4 overlap -> unique43); 104 rows remain provisional model labels, never human-reviewed.",
            (f"human detail missing for {len(detail_missing)} yes/partial human rows; snapshot uses provisional fallback marked *_origin=provisional_fallback where human fields are missing; do NOT treat fallback as human-confirmed." if detail_missing else "human detail missing: 0; all 17 human yes/partial rows now have human_risk_type and human_evidence_visual (7 filled by user 2026-12-19 round742)."),
            (f"{len(conflicts)} human-status conflicts pending: {[c['sample_id'] for c in conflicts]}; conflict_pending rows excluded from merged counts." if conflicts else "human-status conflicts: 0; bv2_0097 was resolved by the user to the no_label second-pass value (partial / spill_or_obstruction); historical v2.0/v2.1 snapshots are retained unchanged for audit."),
            "147/147 source authorization_status remain pending_permission (public official page, no open license); user WeChat instruction only authorizes internal snapshot, not external redistribution.",
            "Snapshots are append-only; any correction must create a new version directory and preserve old hashes. No model run performed on this snapshot."
        ],
        "model_run_count": 0,
        "files_snapshot_dir": "reports/real_ehs_blind_v2_snapshots/" + SNAP_ID,
    }
    man_path = OUT_DIR / "snapshot_manifest.json"
    man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "AUTHORIZATION_DECISION.md").write_text("\n".join([
        "# blind_v2 内部冻结快照授权记录",
        "",
        f"- 记录时间：{now}",
        "- 用户微信原文：“nolabel再發給我一次，buildv2可以先凍結”",
        "- 解释：授权 Lead 先生成 **内部版本化快照**（冻结当前 provisional + 人工覆盖状态），便于后续审计/补齐；**不是** 147 条 source image 的版权/公开授权，**不是**协议 v1.0 的 gold frozen_labels。",
        "- 来源授权状态仍：147/147 `public_official_page_no_open_license_pending_permission`；不得对外再分发。",
        f"- 未产生 `frozen_labels.csv`/`freeze_manifest.json`（协议严格冻结条件仍未满足：人工覆盖43/147、104条provisional无人审、来源授权147 pending、双标/仲裁/独立holdout未完成；截至本版本 human_detail_missing={len(detail_missing)}、human-status conflicts={len(conflicts)}）。",
        f"- 本版本状态（version {args.version}）：人工43/147；human_detail_missing={len(detail_missing)}；conflicts={len(conflicts)}；0097已按用户终局no_label partial；其余yes/partial的human type+evidence均已齐（若>0见manifest）；104 provisional仍需人工核查或明确接受为非gold；补齐授权/双标/仲裁后才能升级协议金标；旧版保留不可变。",
    ]) + "\n", encoding="utf-8")
    (OUT_DIR / "README.md").write_text("\n".join([
        "# blind_v2 内部冻结快照 " + SNAP_ID,
        "",
        f"- 生成：{now}；147行；`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`。",
        "- 用途：版本化留存“当前 provisional+人工覆盖”状态；不是最终盲测金标，不得用于最终准确率/验收结论。",
        f"- 行数：147；人工覆盖43（hard25 25 + no-label 22，去重43）；provisional-only104；human-status conflicts={len(conflicts)}（0097已裁：no_label partial）。",
        f"- 人工状态：见 snapshot_manifest.counts；human_detail_missing={len(detail_missing)}（如>0见human_detail_missing，保留空human字段不冒充；本版若为0表示17条yes/partial均已有human type+evidence）。",
        "- 来源授权：147 pending_permission；用户微信仅授权内部快照，不授权对外/再分发。",
        "- 文件：snapshot_labels.csv, snapshot_manifest.json, AUTHORIZATION_DECISION.md, README.md, SHA256SUMS.txt。",
        "- 不可变：旧版本只增不改；修改请新建版本目录。未运行任何模型。",
    ]) + "\n", encoding="utf-8")
    # SHA256SUMS for all files except itself
    lines = []
    for f in sorted(OUT_DIR.iterdir()):
        if f.name == "SHA256SUMS.txt" or not f.is_file(): continue
        lines.append(f"{sha(f)}  {f.name}")
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT_DIR)
    print("counts", json.dumps(manifest["counts"], ensure_ascii=False))
    print("conflicts", conflicts)
    print("detail missing", detail_missing)


if __name__ == "__main__":
    main()
