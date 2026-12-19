> **历史首轮(4图12框)已过时，勿用于最终结论**：见 `a3_bbox_human_eval_first8.md/json`（8图26框，确认23/拒3，precision88.46%，proposal recall95.83% selected mini-pilot，非Go/非验收）。

# V2 bbox小表首轮人工回复统计（待澄清；非验收/非gold）

- 用户原话逐字记录在 `a3_bbox_user_replies.md`；映射顺序#14/#19/#28/#42；本统计含**暂定假设**：保温杯按容器计（#14 1,2,4），#19两框unclear不算确认/拒绝。

| # | 旧GT容器 | 确认 | 拒绝 | unclear | 框隐含数 | 状态/待确认 |
|---|---:|---:|---:|---:|---:|---|
| #14 | 4 | 3 | 1 | 0 | 3 | needs_review |
| #19 | 2 | 0 | 0 | 2 | None | needs_review |
| #28 | 3 | 2 | 0 | 0 | 2 | needs_review |
| #42 | 5 | 4 | 0 | 0 | 4 | needs_review |

- 清晰判断的框：确认9/拒绝1 → **valid 9/10=90.0%**（但#14保温杯口径未定，若不算容器则valid大幅降）。
- 全体12框：valid 9/12=75.0%（#19 2框unclear）；**n小/口径待定→不能宣称validity≥80% Go/验收**。

- 待用户四问：①#14 GT4→3还是漏1/保温杯算否；②#19两框是否算容器；③#28 GT3→2还是漏1；④#42 GT5→4还是漏1。**未改A3计数CSV；对象GT待clarify后定。**
