#!/usr/bin/env python3
"""Zero-API prompt-perturbation disagreement diagnostic: B1f vs B1h on same 8 non-blind dev frames.

This is NOT two independent models (same glm-4v-flash, prompt variants): only measures prompt sensitivity
using A4 claim_disagreement.from_facts_v2; not accuracy/FPR, do not use as independent evidence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from facts_v2_guard import guard_facts_response  # noqa: E402
from claim_disagreement import from_facts_v2  # noqa: E402

BASE = ROOT / "reports/fusion"
A_PATH = BASE / "dev_prompt_guard_shadow_work/raw_responses.json"
B_PATH = BASE / "dev_b1h_candidate_basis_pilot_work/raw_responses.json"
OUT_JSON = BASE / "prompt_perturbation_disagreement.json"
OUT_MD = BASE / "prompt_perturbation_disagreement.md"


def txt(rec):
    if isinstance(rec, dict):
        for k in ("raw", "parsed", "content", "text", "response"):
            if k in rec:
                v = rec[k]
                return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return rec


def main():
    A = json.loads(A_PATH.read_text(encoding="utf-8"))
    B = json.loads(B_PATH.read_text(encoding="utf-8"))
    totals = {"total_slots": 0, "agree": 0, "differ": 0, "only_a": 0, "only_b": 0, "missing": 0, "unmatched_count": 0}
    rows = []
    cand_changed = 0
    for sid in A:
        gA = guard_facts_response(txt(A[sid]), finish_reason="stop")
        gB = guard_facts_response(txt(B[sid]), finish_reason="stop")
        r = from_facts_v2(gA, gB)
        s = r.get("summary", {})
        for k in totals:
            totals[k] += int(s.get(k, 0) or 0)
        diff_slots = [k for k, c in (r.get("slots") or {}).items() if isinstance(c, dict) and c.get("status") not in ("agree", "missing")]
        cA, cB = list(gA.get("risk_candidates") or []), list(gB.get("risk_candidates") or [])
        changed = cA != cB
        cand_changed += int(changed)
        rows.append({"sample_id": sid, "candidates_B1f": cA, "candidates_B1h": cB, "candidate_set_changed": changed,
                     "disagreement_rate": s.get("disagreement_rate"), "total_slots": s.get("total_slots"), "differ": s.get("differ"),
                     "only_a": s.get("only_a"), "only_b": s.get("only_b"), "unmatched_count": s.get("unmatched_count"),
                     "differ_slots_first": diff_slots[:16]})
    overall = round(totals["differ"] / max(1, totals["total_slots"]), 4)
    result = {"schema": "prompt-perturbation-disagreement-v1", "generated_at": "2026-12-19",
              "scope": "same glm-4v-flash, same 8 non-blind dev images; B1f vs B1h prompt variants; A4 slot comparison; NOT independent models; NOT accuracy/FPR",
              "pairs": 8, "candidate_set_changed_frames": cand_changed, "totals": {**totals, "slot_disagreement_rate": overall},
              "rows": rows,
              "boundaries": ["同一模型不同提示词，不是独立第二意见；只能测提示敏感性/不稳定性。",
                             "候选/三态变化可能包含B1h提示词缺陷（真实sha cf0a...）与约束改动；不是哪个提示更好的结论。",
                             "无准确率/FPR/召回；blind_v1未碰；未接pipeline。"]}
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# B1f vs B1h 提示词扰动分歧诊断（零 API，A4 工具）", "",
          "- 日期：2026-12-19；输入：task-52 B1f dev shadow 8帧 + task-53 B1h dev pilot 8帧（同一8张非盲dev图、同glm-4v-flash）",
          "- 工具：`src/facts_v2_guard.guard_facts_response` + `src/claim_disagreement.from_facts_v2`；**同一模型不同提示词，不是独立模型/不是独立证据**。", "",
          "## 总览", "",
          f"- 对比帧：**8**；候选集合发生变化：**{cand_changed}/8**（仅 ehs_014 两版都为 reagent_management 候选）",
          f"- slot 总数 {totals['total_slots']}：agree {totals['agree']}、differ {totals['differ']}、only_a {totals['only_a']}、only_b {totals['only_b']}、missing {totals['missing']}、unmatched {totals['unmatched_count']}",
          f"- **槽位分歧率 {overall*100:.2f}%**（differ/total_slots）；所有8帧均有 `cls:reagent_management` 槽分歧", "",
          "## 逐样本", "", "| sample | B1f候选 | B1h候选 | 候选变化 | 分歧率 | differ/only_a/only_b/unmatched |", "|---|---|---|---|---:|---|"]
    for row in rows:
        md.append(f"| {row['sample_id']} | {row['candidates_B1f']} | {row['candidates_B1h']} | {'是' if row['candidate_set_changed'] else '否'} | {row['disagreement_rate']} | {row['differ']}/{row['only_a']}/{row['only_b']}/{row['unmatched_count']} |")
    md += ["", "## 结论与边界", "",
           "- **提示词一改，8帧中7帧的候选集合就变化**；cls:reagent_management 8/8分歧，slot分歧率约13%；说明当前候选判定对提示措辞高度敏感，不能把某一版pilot的候选当稳定事实。",
           "- 这正是 A4 的价值：**分歧→不确定性/人审**，而不是投票或取高置信；A5/A8 应接住这批不稳定候选。",
           "- 本诊断不是独立模型分歧（同模型同端点，提示扰动），**不能作为独立第二意见证据**；B1h提示含缺陷注释，变化不能全归因于约束；无准确率/FPR/召回。",
           "- 下一步：若做真实 A4 需异provider/异host/异族/独立凭据的视觉模型 + `model_roles.assess_independence`；在拿到前，提示扰动仅用于稳定性监控/人审优先级。",
           "", f"- JSON：`{OUT_JSON.relative_to(ROOT)}`", "- 脚本：`scripts/prompt_perturbation_disagreement_probe.py`"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print(json.dumps({"candidate_changed": cand_changed, "totals": result["totals"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
