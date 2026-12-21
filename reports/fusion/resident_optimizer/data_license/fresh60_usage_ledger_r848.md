# fresh60 使用台账 / 状态更正（r848，2026-12-21T10:39:33+08:00）

> data-license 常驻 r848。只读复核 + 写本目录与池内 sidecar；未改 manifest/图片/主线，未 commit。

## 结论（先看）
- **fresh60 已不再是 untouched/blind。** r806 冻结的 60 张字节未改，但自 07:32–10:28 已有多条流水线在这 60 张上跑模型预测、看结果、调规则/参数。
- **仍无 gold。** DS/Kimi 的 bbox/风险输出全是模型伪标签；跨家族互证 AP50 .4434/.4339 只是彼此当参照的一致性，不是准确率、不是验收。
- 以后只能叫「模型探索集/已用候选池」；任何 fresh60 分数需标『探索性、非 GT、非盲测、非验收』。不能再把它列成 clean independent test 或『验证通过』。

## 1. 冻结身份核对（文件没被动）
- manifest.json SHA256 `cc3b397c0276bf01b544f235dc43781fdf4d5df610df3035c71cdb328a0b7ba7`；与 r832 记录相同 = **True**；mtime 2026-12-20T23:59:05+08:00。
- 60 个 jpg 文件、60 条 manifest；逐项重算 SHA256/bytes 错误 **0**；`images/` 文件数 60。
- 许可/分组：{"CC BY": 22, "CC BY-SA": 30, "Public domain": 3, "CC0": 5}；{"container": 52, "heat_source": 8}。
- 说明：『冻结未改』只说明原始文件没被改；不能抵消已经被用于模型实验（污染的是使用状态，不是文件哈希）。

## 2. 已发生的使用（artifact-backed）

| 用途 | 产物 | 实际数字 | 是否 GT |
|---|---|---|---|
| DS bbox 模型预标 | `fresh60_r835/bbox_part*.json` | 60/60 张，600 框 | 否（伪标签） |
| Kimi bbox 模型预标 | `fresh60_r835/kimi_bbox_part*.json` | 60/60 张，647 框 | 否（伪标签） |
| DS risk v3.1 | `fresh60_r835/risk_v31_part*.json` | 60/60，status {"partial": 16, "no": 41, "yes": 3}，有类型 19 | 否（预测） |
| DS risk v3.2 | `fresh60_r835/risk_v32_part*.json` | 60/60，status {"partial": 22, "no": 36, "yes": 2}，有类型 24 | 否（预测） |
| Kimi risk v3.1 | `fresh60_r835/kimi_risk_v31_part*.json` | 可解析 10/60（part1 0 字节空文件）；status {"partial": 2, "no": 8} | 否（部分预测） |
| risk gated zoom（DS，3×3×60=540 片） | `resident_optimizer/risk_recall/fresh60_zoom_r840/` | 60 结果，解析 540 片/错误 0；has_gold=False；final 阳性 29/60 | 否（描述性） |
| fp-gate 影子规则 | `resident_optimizer/fp_gate/fresh60_shadow_gate_r841.json` | status {"partial": 25, "no": 31, "yes": 4}；auto ['fresh_004', 'fresh_013', 'fresh_035', 'fresh_052']；human 25；audit_ok=True | 否（无 gold） |
| bbox 外扩参数扫描 | `resident_optimizer/bbox_detect/expand_r844/` | DS→Kimi px0 .4434→px4 .4917；Kimi→DS px0 .4339→px4 更低（反向全负） | 否（彼此当参照） |

- **风险一致性 summary 小纠正**：r842 handoff/SUMMARY 写 Kimi risk 12/60；实际 `kimi_risk_v31_part1.json` 为 0 字节（空），可解析记录 **10/60**（part2 4 条 + part3 6 条），id: fresh_021–024、fresh_041–046。不要把 0 字节 part1 当 2 条有效预测。
- r840 zoom 报告已注明是预注册的冻结流水线应用、无 gold 只报描述统计；fp-gate r841 用 fresh60 影子检验后修改了 gate v2 的锚点词表（松针/草茎）→ fresh60 已影响 gate 规则，不能再作其盲测；r844 用 fresh60 讨论 expand_px +1/+3/+4 → 参数选择受 fresh60 影响。

## 3. 文本提及扫描（不是全部都已『使用』，只是可追溯）
- 在 `reports/fusion`（不含本目录）、`scripts/`、`src/`、`configs/` 的文本文件中含 `fresh60`/`fresh_0xx`/`real_ehs_fresh_test_r801` 的文件 **123** 个。分组：reports/fusion/resident_optimizer/risk_recall=69, reports/fusion/fresh60_r835=25, reports/fusion/resident_optimizer/fp_gate=11, reports/fusion/resident_optimizer/bbox_detect=10, reports/fusion/resident_optimizer/fusion=2, reports/fusion/COMPLETION_SCORE_r843.md=1, reports/fusion/MORNING_BRIEFING_r825.md=1, reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md=1, reports/fusion/RESIDENT_TEAM_r803.md=1, reports/fusion/resident_optimizer/FLOW_STATUS.md=1, scripts/scout_fresh_testset_r801.py=1
- 完整文件列表见 `fresh60_usage_ledger_r848.json` → `text_artifacts_mentioning_fresh60_or_fresh_id.files`。

## 4. 建议 / 红线
- 所有报告/GUI 引用 fresh60 数字时标注『模型互证/探索性，非 GT、非盲测、非验收』；不要把它列成 clean independent test。
- 不要把 DS/Kimi 共识框当 GT 用于验收或训练；若需 GT，走预注册标注+人工/用户确认，并披露标注者与模型建议来源。
- 若要保留一个未触碰测试集：另找新池并先冻结 manifest（本轮 r835 只找到 1 张可用 spill/packaging 候选，不能当 60 张替代）。
- 若要继续用 fresh60 调参：记录每次使用（本 ledger 续记），并永远不再把它当盲测。
- 另：r835 新采的 `Mercury escaped.jpg` 候选是单独替换候选池，不属于 fresh60，也不能顶 60 张 clean test；其许可 CC BY 4.0 需署名 Tavo Romann。
