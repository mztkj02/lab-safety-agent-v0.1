# fp-gate STATUS（常驻·误报控制与确认门）

## 最近一轮 r914（2026-12-22 06:25，无变化复验）
- 主仓仍 6e3055f；重跑 `audit_fp_gate_r873.py` **22/22 PASS**、`FINAL_MANIFEST_fp_gate_r911` 29 行 sha256 **0 mismatch**；fp-gate 文件本轮未改动，无新模型调用/新数字。
- 终稿维持：见 `HANDOFF_FP_GATE_r873.md` 与 `FINAL_MANIFEST_fp_gate_r911.md`。等独立 risk GT；NO-GO 未变。

## 上一轮 r913（2026-12-22 04:25，终稿指针）
- 在 HANDOFF §6 加了终稿清单指针（`FINAL_MANIFEST_fp_gate_r911.md/.json` + r912 复验），并重跑 manifest 刷新 HANDOFF 的 sha256（仍 29/29、missing=0、0 mismatch）；重跑 audit 仍 22/22 PASS。
- 主仓已到 6e3055f（4273 passed）；fp-gate 无新模型调用、无新数字。等独立 risk GT；NO-GO 未变，未改主线、未 commit。

## 上一轮 r912（2026-12-22 02:25，最新 commit 后复验；无新产出）
- 主线已 commit（到 fc97d37）：重跑 `audit_fp_gate_r873.py` 仍 **22/22 PASS**（当前 mainpath_orchestrator_r788.py 已干净入库）；FINAL_MANIFEST_fp_gate_r911 的 29 个主交付文件 sha256 **0 mismatch**。
- 无新模型调用、无新数字；fp-gate 终稿维持 r911。等独立 risk GT；NO-GO 未变，未改主线、未 commit。

## 上一轮 r911（2026-12-22 00:25，终稿清单）
- 新增 `final_manifest_fp_gate_r911.py/.md/.json`（仿 risk_recall r910）：**29 个主交付文件全部存在、missing=0**，逐个记 bytes+sha256（HANDOFF、gate v1/v2/v3、6 份 REPORT、gated/restored CSV、审计/CI/一致性/refcheck 脚本与 JSON）。
- 清单生成时核验：audit_fp_gate_r873 all_pass=True、verify_r880_statusfix_r881 all_pass=True、handoff_refcheck_r906 ok=True。
- 权威口径不变：r785 回溯，DS v2 auto 12（TP9/FP3）→ gate v3 auto 9（TP9/FP0）、human32、none30、hit19/miss12 不变；union+zoom statusfixed r880 → auto10（TP10/FP0）、human32、hit29/miss2；fresh 池无 gold 仅描述；NO-GO。本线终稿，未改主线、未 commit、未碰活服务。

## 上一轮 r906（2026-12-21 22:25，交付前卫生检查）
- 重跑 `audit_fp_gate_r873.py`：**22/22 PASS**；`verify_r880_statusfix_r881.py`：all_pass=True（src/mainpath_orchestrator_r788.py 后来有改动，当前状态重放数字仍一致）。
- 新增 `handoff_refcheck_r906.py` → `handoff_refcheck_r906.json`：HANDOFF_FP_GATE_r873.md 里引用的 fp_gate/仓内文件 **全部存在**（51 个候选 token，43 个可解析存在，missing=[]；其余为 risk_recall 简写/通配）；audit_all_pass=true。**ok=true**。
- 本线收尾：无新模型调用、无新精度声明；等独立 risk GT。NO-GO 未变，未改主线、未 commit、未碰活服务。

## 上一轮 r901（2026-12-21 20:28，统计不确定性）
- 无模型调用：`uncertainty_fp_gate_r901.py` → Wilson 95% CI + Fisher exact。auto 精度 9/12=75% CI [46.8,91.1] → 过门 9/9=100% CI [70.1,100]（区间宽且重叠，不能宣称统计证明提升）；auto FP 3/40=7.5% CI [2.6,19.9] → 0/40 CI [0,8.8]；demote 选择性 FP 3/3 vs TP 0/9 Fisher p=0.0045（同集设计，仅描述）。
- 人审 P1 17/25=68% CI [48.4,82.8] vs P2 2/7=28.6% CI [8.2,64.1]，Fisher p=0.0906 **不显著** → 仅排序启发式，不能宣称 P1 更准；旧口径 18/40=45% CI [30.7,60.2] 含 partial。
- 能写的确切事实：r785 上 3 个 auto FP 全移人审、9/9 auto TP 保留，hit19/miss12 不变。HANDOFF §5 已加 CI 说明；NO-GO 未变。

## 上一轮 r896（2026-12-21 18:25，status 契约扫尾）
- 扫描 reports/ 下 42 个带 `prediction_status` 列的 CSV（35 个为 r785 同 71 张，可与 union statusfilled 对账）：**contract_broken 仅 4 个且全部已知/已解释**——`v312_union_predictions_r785.csv`（设计上未回填、用 statusfilled）、r834 raw、r839 both raw、r839_r839 raw（均已被 r880 `*_statusfixed_r880.csv` 取代，留档勿 replay）。
- 其余 31 个正常（含 v31/v32/v3/union statusfilled/zoom anytile/3 份 statusfixed/我们的 gated_*）；fresh60 yes4、fresh60b yes2 均保住。**无新的 status 契约崩坏**。
- 建议：新增派生 CSV 交付前跑 `status_contract_sweep_r896.py` + r788 replay 看 auto/human/none，并断言派生 auto ⊆ 上游 auto（除非显式 demote）。无新精度声明；NO-GO 未变。详见 `REPORT_r896.md`。

## 上一轮 r881（2026-12-21 16:25，r880 statusfix 独立复核 → 关闭）
- risk_recall r880 已采纳 r840 的 status 契约发现：改了两个 zoom 脚本的 status 赋值 + 新增 `zoom_statusfix_r880.py`，产出 r834/r839/r839-both 三份 `*_statusfixed_r880.csv`；旧 raw 保留作历史，新 replay 用 statusfixed。
- fp-gate 独立复核 `verify_r880_statusfix_r881.py` → **all_pass=True**：三份均 yes10/partial32/no29；r788 replay 均 **auto10/human32/none29、auto_fp=[]、hits29/miss2、audit ok**；r834 与 r839-both 与我们的 restored CSV **逐行 types+status 完全一致**；raw 仍 auto0/human42（留档未动）。
- 复跑 `audit_fp_gate_r873.py`：仍 **22/22 PASS**（其余冻结数字未受影响）。HANDOFF §3 已更新为已修复状态；本线除等独立 GT 外无遗留项。NO-GO 未变。

## 上一轮 r873（2026-12-21 14:30，独立复算 + 冻结交接）
- 写了 `HANDOFF_FP_GATE_r873.md`（一页看完全部 fp-gate 结果）与 `audit_fp_gate_r873.py`：从源 CSV/JSON 独立重算 22 项数字，**22/22 PASS、all_pass=True**（`audit_fp_gate_r873.json`，不调模型）。
- 复算确认：v2 基线 auto 12（TP9/FP3）→ gate v3 后 auto 9（TP9/FP0）、human 32、none 30，保守 hit19/miss12 不变；v31/v32/v3.0 过门零 demote；r839 原样交付 auto0/human42，回填版 auto10/human32/none29 hit29/miss2；union auto10 TP10/FP0；fresh60 4/25/31，fresh60b 2/38/20 → v3 后 1/39/20。
- 交接要点：门是 r785 回溯的定向补丁，不是通用门（H1 词表两轮被证脆）；建议只当 shadow 人审优先级；等独立 GT 前不再用 fresh 池调词表。详见 HANDOFF §1–§7。NO-GO 未变。

## 上一轮 r860（2026-12-21 12:25，fresh60b 影子 → 门 v3）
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
