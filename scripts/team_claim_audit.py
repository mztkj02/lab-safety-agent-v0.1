#!/usr/bin/env python3
"""Audit team-chat.json for subagent protocol compliance (claim / completion / handoff list).

Read-only over the local team-chat file. Does not enforce at runtime; Lead runs this after
each swarm batch and treats missing protocol records as not-accepted / not-delivered.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHAT = Path.home() / ".dsh" / "profiles" / "desktop" / "team-chat.json"
DEFAULT_SINCE = "2026-12-18T18:05:00Z"  # round652 onward: enforcement starts here
OUT_JSON = ROOT / "reports/fusion/team_claim_audit.json"
OUT_MD = ROOT / "reports/fusion/team_claim_audit.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", default=str(DEFAULT_CHAT))
    ap.add_argument("--since", default=DEFAULT_SINCE)
    ap.add_argument("--all", action="store_true", help="audit every non-lead member in file")
    args = ap.parse_args()
    raw = json.loads(Path(args.chat).read_text(encoding="utf-8"))
    msgs = raw.get("messages", []) if isinstance(raw, dict) else raw
    since = args.since
    # ISO strings in the file are UTC and sortable.
    def ts(m):
        return str(m.get("at") or m.get("created_at") or m.get("time") or "")
    selected = [m for m in msgs if args.all or ts(m) >= since]
    by = defaultdict(lambda: {"claim": 0, "complete": 0, "progress": 0, "checklist": 0,
                              "first": None, "last": None, "claim_ids": [], "complete_ids": []})
    unattributed = []
    for m in selected:
        member = str(m.get("member") or m.get("sender") or "").strip()
        if member == "user":
            text0 = str(m.get("text") or "")
            if "[接活]" in text0 or "[完成]" in text0 or "[进展]" in text0:
                unattributed.append({"at": ts(m), "text": text0[:160]})
            continue
        if not member or member == "lead":
            continue
        text = str(m.get("text") or "")
        t = ts(m)
        b = by[member]
        if b["first"] is None:
            b["first"] = t
        b["last"] = t
        if "[接活]" in text or text.lstrip().startswith("接活"):
            b["claim"] += 1
        if "[完成]" in text or text.lstrip().startswith("完成"):
            b["complete"] += 1
        if "[进展]" in text or text.lstrip().startswith("进展"):
            b["progress"] += 1
        if any(marker in text for marker in ("可接活", "后续", "下一步", "清单")):
            b["checklist"] += 1
    members = []
    counts = defaultdict(int)
    for name, b in sorted(by.items()):
        missing = []
        if not b["claim"]:
            missing.append("claim")
        if not b["complete"]:
            missing.append("completion")
        if not b["checklist"]:
            missing.append("handoff_list")
        if missing:
            counts["noncompliant"] += 1
            for x in missing:
                counts["missing_" + x] += 1
        else:
            counts["compliant"] += 1
        members.append({
            "member": name,
            "claim": b["claim"], "complete": b["complete"], "progress": b["progress"], "checklist": b["checklist"],
            "first": b["first"], "last": b["last"], "missing": missing,
            "status": "ok" if not missing else ("claimed_not_completed" if b["claim"] and not b["complete"] else "noncompliant"),
        })
    result = {
        "schema": "team-claim-audit-v1",
        "source": str(args.chat),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "enforced_since": None if args.all else since,
        "messages_total": len(msgs),
        "messages_selected": len(selected),
        "counts": dict(counts),
        "unattributed_user_messages": unattributed,
        "members": members,
        "enforcement": [
            "先 claim task + 子 Agent 自己 team_chat post [接活] 后才计为接活；只回 lead 私聊不计。",
            "结束必须 team_chat post [完成] + 可接活清单；缺任一按未交付，由 Lead 复验/接手或重派。",
            "禁止同一可写文件多 Agent 并发写；写范围以 task board 为准。",
            "子 Agent 失败/429/上下文耗尽时 Lead 立即接管或换人，任务板按 lead 验收结果完成。",
            "本脚本只读审计；Lead 每轮 swarm 后运行，非合规成员列红。",
            "回执 member 必须写真实子 Agent 名，禁止署名 user/lead 冒充人类或主控；否则记入未归属审计。",
        ],
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 子 Agent 接活/完成协议审计", "",
          f"- 生成时间：{result['generated_at']}", f"- 来源：`{args.chat}`（只读）",
          f"- 审计窗口：{'ALL' if args.all else since + ' 起（round652 起生效）'}", f"- 消息：选中 {len(selected)} / 总 {len(msgs)}", "",
          "## 汇总", "", "| 合规 | 不合规 | 缺接活 | 缺完成 | 缺可接活清单 |", "|---:|---:|---:|---:|---:|",
          f"| {counts.get('compliant',0)} | {counts.get('noncompliant',0)} | {counts.get('missing_claim',0)} | {counts.get('missing_completion',0)} | {counts.get('missing_handoff_list',0)} |", "",
          "## 成员明细", "", "| 成员 | 接活 | 完成 | 进展 | 可接活清单 | 状态 | 缺失 |", "|---|---:|---:|---:|---:|---|---|"]
    for m in members:
        md.append(f"| {m['member']} | {m['claim']} | {m['complete']} | {m['progress']} | {m['checklist']} | {m['status']} | {', '.join(m['missing']) or '—'} |")
    if unattributed:
        md += ["", f"## 未归属的 user 署名消息（{len(unattributed)} 条）", ""]
        md += [f"- `{u['at']}`：`{u['text'][:140]}`" for u in unattributed]
        md += ["", "> 子 Agent 回执不得署名为 `user`；需按真实 agent 名补发或在下一轮由 Lead 记录归属。"]
    md += ["", "## 硬门禁（Lead 执行）", ""] + [f"- {x}" for x in result["enforcement"]]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print(json.dumps({"selected": len(selected), "counts": dict(counts), "members": [(m["member"], m["status"], m["missing"]) for m in members]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
