import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
A = ROOT / "reports/real_ehs_blind_v2_candidates/first_pass_labels.csv"
B = ROOT / "reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv"
OUT = ROOT / "reports/real_ehs_blind_v2_adjudication"
a = list(csv.DictReader(A.open(encoding="utf-8-sig")))
b = {r["sample_id"]: r for r in csv.DictReader(B.open(encoding="utf-8-sig"))}
rows = []
for x in a:
    y = b[x["sample_id"]]
    fs, ss = (x.get("visual_status") or "").strip().lower(), (y.get("visual_status") or "").strip().lower()
    if fs == ss:
        continue
    pair = f"{fs}→{ss}"
    priority = {"yes→no": 1, "yes→partial": 2, "partial→no": 3, "no→partial": 4, "partial→yes": 5}.get(pair, 9)
    rows.append({"sample_id": x["sample_id"], "pair": pair, "priority": priority,
                 "first_risk_type": x.get("risk_type", ""), "second_risk_type": y.get("risk_type", ""),
                 "source_claim": x.get("source_claim", ""),
                 "first_visual": x.get("issue_description_visual", ""),
                 "second_visual": y.get("evidence_visual", ""),
                 "authorization_status": x.get("authorization_status", ""),
                 "freeze_eligible": x.get("freeze_eligible", "")})
rows.sort(key=lambda r: (r["priority"], r["sample_id"]))
with (OUT / "adjudication_queue.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
counts = Counter(r["pair"] for r in rows)
lines = ["# blind_v2 争议仲裁队列（105 条）", "",
         "## 建议批次", "",
         "| 批次 | 第一标→第二标 | 条数 | 处理 |", "|---|---|---:|---|"]
labels = {"yes→no": ("P1", "最强冲突：先审"), "yes→partial": ("P2", "是否图内可验证/需背景"), "partial→no": ("P3", "弱证据是否成立"), "no→partial": ("P4", "第二标弱阳性"), "partial→yes": ("P5", "第二标强阳性")}
for pair, n in sorted(counts.items(), key=lambda kv: -kv[1]):
    code, action = labels.get(pair, ("P9", "其他"))
    lines.append(f"| {code} | {pair} | {n} | {action} |")
both_pos = [r for r in rows if r["first_risk_type"] and r["second_risk_type"] and r["first_risk_type"] != r["second_risk_type"]]
lines += ["", f"另：双阳性但 risk_type 不一致 {len(both_pos)} 条；须先判是否同一风险类型再决定是否分立。", "",
          "## 仲裁规则（建议）", "",
          "1. 只看原图和页面上下文，不读取本轮任何模型输出；先判 yes/partial/no，再判 risk_type。",
          "2. 图内直接可见才 yes/partial；依赖通报背景、整改后图、设备名称猜风险的一律 no/不可判断。",
          "3. 每条必须写 evidence_visual 与 location；无证据不得 confirmed。",
          "4. 105 条全部有裁决前，不得冻结；授权仍 pending_permission，freeze_eligible 全为 false。",
          "5. 仲裁完成前，blind_v2 不是盲测结果，不得宣传为通过。", ""]
(OUT / "adjudication_triage.md").write_text("\n".join(lines), encoding="utf-8")
print(json.dumps({"queue": len(rows), "counts": counts, "both_positive_type_mismatch": len(both_pos)}, ensure_ascii=False, indent=2))
