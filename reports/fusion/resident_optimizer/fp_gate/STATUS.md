# fp-gate STATUS（常驻·误报控制与确认门）

## 最近一轮 r860（2026-12-21 12:25，fresh60b 影子 → 门 v3）
- risk_recall r857–r859 在新池 fresh60b（r853，60 张，无 gold）冻结输出：yes2/partial38/no20 → r788 replay **auto 2 / human 38 / none 20**；两个 auto 都是 heat：freshb_053、freshb_059。
- 门 v2 影子：**两个都 H1 demote**。freshb_059 原文「厚布质隔热手套」= 明确独立可燃物，v2 词表漏「手套」→ 误降级；freshb_053 两条 yes 的 check 自写「不够明确 / 证据不足 / 无法确认」→ 降级方向对。
- 新 `gate_r860.py` v3：H1 锚点+14（手套/隔热手套/布质/围裙/桌布/木板/木质台面等）；新增 H2（per_type_checks 自含 证据不足/不够明确/无法确认 等 → demote）。**r785 零回归**（v2 仍 demote 同 3 个→auto 9 TP9/FP0/human32/none30；v31/v32/v3.0 全 0）；fresh60 4 auto 全 pass；fresh60b → freshb_053 demote（H2）、freshb_059 pass（手套锚点）→ replay auto 1 / human 39 / none 20，audit ok。
- 边界：fresh60b 无 gold、仅描述；看过 fresh60b 后调过词表 → 它不再是该门的干净盲测池。H1 词表已被两轮证脆，建议只当人审优先级/影子层，不生产化。详见 `REPORT_r860.md`。

## 上一轮 r841（2026-12-21 10:25，fresh60 影子 + H1 锚点 v2）
- fresh60（无 gold）冻结 gated zoom 表 r788 replay：auto 4 / human 25 / none 31（audit ok）；auto = fresh_004、fresh_013、fresh_035、fresh_052。
- r831 门 v1 影子：3 pass，**fresh_052 被 H1 误降级**——原文 v31「干枯松针、草茎」/v32「干燥松针和草屑」明确写了独立可燃物，但不在 v1 锚点词表。→ 新 `gate_r841.py`（v2）只扩 H1 词表（+松针/草茎/草屑/干草/稻草/木屑/树叶/布料等 24 词）；**r785 回归 changed=[]**（v2 仍 3 demote 同 3 个，auto 9 TP9/FP0，human32/none30），fresh60 4 auto 全 pass。
- 附带：fresh_013 v31 整体 yes 但 check[spill] 明写「结论：保留spill partial」→ 自相矛盾信号在 r785 各 auto 余命中多个 TP（union auto 10 中 3 个 TP）→ 仍不当门，只建议列为**人审优先 flag**；fresh60 仅它命中。无 gold 不称 TP/FP。详见 `REPORT_r841.md`。

## 上上轮 r840（2026-12-21 08:26，zoom 层状态契约）
- 发现：risk_recall r834/r839 的 zoom-gated CSV 把 union statusfilled 的 10 个 yes 全写成 partial（r834 脚本 status='partial' if ft else 'no'）；直接 r788 replay → **auto 0 / human 42 / none 29**（原 union auto10/human32/none29），自动路径被整层关掉；ds_score 的 6.45%/FP13 不查 status 所以分数没变、问题被掩盖。
- 处置：产出 status 回填变体 `zoom_r839_status_restored_r840.csv`、`zoom_r834_status_restored_r840.csv`（base 有型→沿用 statusfilled status；仅 zoom 型→partial；空→no）。回填后 r839：**auto 10（TP10/FP0，sample_id 与 union 完全同）→ human 32（19阳/13阴）→ none 29；hits 29/miss 2=6.45%；触达 29/31；audit ok**。r831 规则门对同 auto 集零 demote。未改 risk_recall 原文件。
- 建议：zoom 回写必须保留原 prediction_status（可照 r833 的写法），并加断言「replay auto 集合 ⊆ 上游 auto 集合，除非显式 demote」；r785 回溯非验收、NO-GO 未变。详见 `REPORT_r840.md`。

## 最近一轮 r832（2026-12-21，续 r831）
- 做了什么：① 把 r831 规则门原样外推到 prompt v3.0（未参与门设计），r788 replay：v3 baseline auto 11（TP10/FP1，精度 90.9%）→ 过门后**零 demote，仍 11（TP10/FP1）**；唯一 FP risk_052（reagent，敞口无标签单瓶，conf .66，review_needed=[label_resolution]）不在门覆盖范围 → 门是 v2 定向补丁，非通用。② 探 review_needed 非空→降级：v3 会 demote 4 个（含 3 TP，含 risk_049 gold yes）、v3.1 demote 7/9 TP → 否决。③ union human 32 分流：P1 两套提示词同型候选 25（17 阳：yes2+partial15；8 阴），P2 单提示词 7（2 阳/5 阴），P3 0；只排序不删队列。
- 当前最优仍是 union：auto 10/10 全 TP、人审 32（19 阳/13 阴）、静默阳性 2、保守漏 3/31=9.68%；r831 门对 union/v3.1/v3.2 零改动。
- 边界：全为 r785 回溯，非独立验收；v3 是同一 71 图另一提示词，不是独立集；NO-GO 未变。详见 `REPORT_r832.md`。未改主线/未commit/未碰活服务。

## 上一轮 r831（07:28）
- 规则门 `fp_confirm_gate_r831_v1`：S1 spill 清理措辞→人审；H1 heat 无明确松散可燃物锚点→人审。v2 auto TP 9→9、FP 3→0、auto 12→9、精度 75%→100%、human 29→32；hit 19/miss 12、静默阳性 9、触达 22/31 全不变。详见 `REPORT_r831.md`。
- 口径：ds_score 18/40=45% 含 partial；其中 15 个 r788 已在 human，只有 3 个在 auto_candidate（extkimi_004/005、extheat_004）。

## 下一步
- 冻结门后在 fresh holdout 预注册复验；先 shadow 作人审理由/优先级。若续 reagent 边界：risk_052 型「单只敞口无标签瓶、内容不可辨→auto」需要新 prompt/人审，不要用关键词硬压。
## Blocked
- 无（danger-full-access 可写本目录）。
## 建议主线合入
- r831 门暂不合入；若试，只在 r788 `_candidate` 前对 status=yes 的 auto 候选 demote→partial 并写审计理由，不得自动 suppress、不得改 gold/权重。人审 P1/P2 优先级可作为队列排序字段候选。
