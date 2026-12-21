# P2_FIX_audit-w3-bridge_r896 — W3-BR / A-07 的 P2 清扫

- Owner：`audit-w3-bridge`；triage：`P2_TRIAGE_r896.md` 的 `## audit-w3-bridge`（16 条 = A-07 + W3-BR-02..16；W3-BR-01 已在前轮 `fix-w3-bridge-r896` 修）。
- 本轮只改 9 个授权 src + 测试 + 三份产物；未 commit、未重启、未删数据、未打印 key。
- 结果：**16/16 处置 = fixed 15 + handoff 1（A-07 已由 audit-agents 接手修复并复测）**；open=0。

## 1. 结果总表

| ID | 状态 | 改，一行话 | 测试（新文件） |
| --- | --- | --- | --- |
| A-07 | handoff | 不在 audit-w3-bridge 的 9 文件写范围；已发 lead 并 handoff 给 audit-agents | `test_a07_rule_cache_key_distinguishes_evidence` |
| W3-BR-02 | fixed | 把入口空目录检查保留，先在 output_dir.parent 下 tempfile.mkdtemp 写 images/labels/data.yaml/classes.txt；成功后再 rmdir 原空目录并 replace；finally 删除 staging | `test_export_midway_failure_leaves_output_retryable` |
| W3-BR-03 | fixed | __post_init__ 规范化 correction_id，空则 uuid 生成；from_dict 用 `or ''` 保留兼容；_set_status 先拒绝空 ID | `test_legacy_record_without_correction_id_gets_unique_id` |
| W3-BR-04 | fixed | Data: crop 返回后 `region = img.crop(...).convert('RGB')`，之后仍保存高质量 JPEG | `test_image_cropper_saves_rgba_and_palette_png` |
| W3-BR-05 | fixed | 函数开头加 `if limit <= 0: return []` | `test_case_memory_limit_zero_and_negative_return_empty` |
| W3-BR-06 | fixed | REAGENT_PROMPT 加逐容器 confidence；packaging 逐项加 confidence；bulging 改为 items[{is_container,bulging,confidence,evidence}] 并要求 has_container_bulging=True 且至少一项合格；spill 顶层加 confidence | `test_focused_explicit_hits_require_min_confidence_and_row_evidence` |
| W3-BR-07 | fixed | 先看显式 bbox_space（显式 norm 且 norm 存在时优先取 norm 字段）；否则 bbox_xyxy > bbox > bbox_norm；默认 space 与选中字段一致 | `test_normalize_pixel_bbox_with_both_fields_uses_pixel_space` |
| W3-BR-08 | fixed | 加 _PLACEHOLDER_TOKEN_SET 与两端标点 trim 表；clean.casefold().strip(...) 精确 in set 才拒 | `test_ocr_placeholder_filter_is_not_substring_based` |
| W3-BR-09 | fixed | _IDENTITY_AXES 改为 axis -> alias 元组；_identity_values 收集该 axis 所有字段的值，host/base_url 统一 urlparse(hostname)（含端口/路径归一） | `test_independence_note_compares_canonical_aliases` |
| W3-BR-10 | fixed | 非 Mapping 直接 False（missing 全四维）；四维逐一取 canonical 值，缺任一或 shared 都 False；只有四维齐备且互异才 True | `test_independence_note_fails_closed_on_missing_or_non_mapping_metadata, test_independence_note_true_only_when_all_four_factors_present_and_distinct` |
| W3-BR-11 | fixed | 新显式解析：bool 原样；int/float ==1；str casefold in 真值集；其他 False | `test_pipeline_gate_does_not_treat_false_strings_as_enabled, test_pipeline_gate_accepts_explicit_true_values` |
| W3-BR-12 | fixed | high_risk 条件加 `f.status not in {'rejected','resolved','simulated'} and f.risk_type != 'analysis_failed'` | `test_summary_high_risk_excludes_non_real_conclusions` |
| W3-BR-13 | fixed | 候选取 location strip；非 unknown/未知才覆盖；候选空/unknown 时若 base 为空才补候选或 'unknown' | `test_rule_reentry_keeps_base_location_when_candidate_says_unknown` |
| W3-BR-14 | fixed | 先 type 检查，再 try float(value)/except(OverflowError,ValueError) -> SidecarError；math.isfinite(number) 检查后用 number 舍入 | `test_bbox_number_huge_int_is_sidecar_error` |
| W3-BR-15 | fixed | except 列表加 UnicodeDecodeError，统一 raise SidecarError('cannot read sidecar: ...') | `test_load_sidecar_invalid_utf8_is_sidecar_error` |
| W3-BR-16 | fixed | 拆 coded 与 needs_human：rc 仍保留 needs_human_review 供审计/人审；hits 仅对 coded 计数；human 仅由 needs_human | `test_needs_human_review_alone_goes_tier3_without_tier2, test_uncertain_plus_needs_human_review_still_gets_tier2_and_tier3` |

> A-07 非本 owner 文件（根因在 `src/agents.py:1657,1667-1677`），已 handoff 给 audit-agents；对方改为 `(risk_type, evidence_key)`，同 evidence 仍缓存、不同 evidence 不再串规则；本轮复核 `tests/test_p2_agents_r896.py` 5 passed。
> W3-BR-04 与 `code_audit_r896_w3_eval` 的 W3-EV-15 同根（RGBA crop→JPEG）；本轮是 `src/tools.py` 唯一写者，已修，建议合并计数。

## 2. 红→绿证据

- 新增 `tests/test_fix_p2_w3_bridge_r896.py`（11 个测试函数 / 28 个参数化 case），覆盖 W3-BR-02..16 每一条。
- **修前**：`17 failed, 11 passed in 0.44s`（新文件，W3-BR-02..16 全部有失败证据；原始记录 `D:\XHHinfo\tmp\p2_w3_bridge_before.txt`）。
- **修后**：新文件 `28 passed in 0.27s`。
- **最终相关回归**：`556 passed, 3 warnings in 10.83s`，26 个文件（含 `test_fix_w3_bridge_r896.py`、`test_p2_agents_r896.py`），日志 `reports/fusion/qa/p2_tests_audit-w3-bridge.txt`。
- `py_compile` 9 个改动 src + 3 个测试：exit 0；`git diff --check` exit 0（仅 tools.py CRLF 提示）。pytest 未设置 `PYTHONIOENCODING=utf-8`。
- 早期 broad run 的 `tests/test_model_benchmark_r878.py::test_run_with_pilot_then_full` 失败，与同时段 audit-bench 正改 `src/model_benchmark_r878.py`（157+/32-）有关，非本 owner 变更，未混入最终 556 passed。

## 3. 逐条详情

### A-07 [handoff] 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence

- **写范围/行**：src/agents.py · `src/agents.py:1657,1667-1677`
- **修前证据**：本审计开始时代码仍 `cache_key = risk_type`（agents.py:1642-1647），同 risk_type 不同 evidence 第二次复用第一条规则。
- **修法**：不在 audit-w3-bridge 的 9 文件写范围；已发 lead 并 handoff 给 audit-agents。audit-agents 已把 `_rule_cache` 类型/键改为 `(risk_type, evidence_key)`（str 保留原值，非 str 用 sort_keys JSON），同一 evidence 仍缓存、不同 evidence 不再串。本轮复核 tests/test_p2_agents_r896.py 5 passed。
- **测试**：`tests/test_p2_agents_r896.py::test_a07_rule_cache_key_distinguishes_evidence`
- **回归**：tests/test_p2_agents_r896.py 5 passed in 0.09s（本轮独立复核）；audit-agents 全量相关 25 文件 1016 passed in 24.98s。

### W3-BR-02 [fixed] export_yolo_dataset 事务化：先写同级 staging，全部成功才替换输出目录；失败清理 staging，不再留非空半成品堵死重试

- **写范围/行**：src/continuous_learning.py · `src/continuous_learning.py:257-331`
- **修前证据**：修复前：bad corrected_label 在 copy 之后 _class_index 才抛错，out 留下 images/labels/0000_img.png；重试同一 out 被 FileExistsError 拒绝。
- **修法**：把入口空目录检查保留，先在 output_dir.parent 下 tempfile.mkdtemp 写 images/labels/data.yaml/classes.txt；成功后再 rmdir 原空目录并 replace；finally 删除 staging。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_export_midway_failure_leaves_output_retryable`
- **回归**：先坏类导出抛 ValueError 后 out 不存在或为空；随后合法记录重试成功（annotations=1/images=1）。

### W3-BR-03 [fixed] CorrectionRecord 缺失/空 correction_id 在 __post_init__ 自动生成唯一 corr_ ID；_set_status 拒绝空 ID

- **写范围/行**：src/continuous_learning.py · `src/continuous_learning.py:59-70,94-105,160-163`
- **修前证据**：修复前两条 legacy 记录 correction_id 都是 ''，approve('') 会静默批准第一条。
- **修法**：__post_init__ 规范化 correction_id，空则 uuid 生成；from_dict 用 `or ''` 保留兼容；_set_status 先拒绝空 ID。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_legacy_record_without_correction_id_gets_unique_id`
- **回归**：缺字段两条记录生成不同 ID；store.approve('') 抛 ValueError，两条仍 pending。

### W3-BR-04 [fixed] ImageCropper.crop 保存 JPEG 前统一 .convert('RGB')，RGBA/P PNG 不再 OSError

- **写范围/行**：src/tools.py · `src/tools.py:283-287`
- **修前证据**：修复前 Image.new('RGBA') 裁剪后 region.save(JPEG) 抛 OSError: cannot write mode RGBA as JPEG。
- **修法**：Data: crop 返回后 `region = img.crop(...).convert('RGB')`，之后仍保存高质量 JPEG。与 audit-w3-eval W3-EV-15 同根（本轮 tools.py 唯一写者）。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_image_cropper_saves_rgba_and_palette_png`
- **回归**：RGBA 与 P 两种 PNG 都返回存在的 JPEG，Image.open 后 mode == RGB。

### W3-BR-05 [fixed] CaseMemory.retrieve(limit<=0) 直接返回 []

- **写范围/行**：src/tools.py · `src/tools.py:131-137`
- **修前证据**：修复前 retrieve('x',0) 命中 matched[-0:] == matched[:]，返回全部 3 条；limit=-1 返回全量减 1。
- **修法**：函数开头加 `if limit <= 0: return []`。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_case_memory_limit_zero_and_negative_return_empty`
- **回归**：limit=0/-1 为空；limit=2 仍返回末两条（保持原语义）。

### W3-BR-06 [fixed] focused_review 对 explicit reagent/packaging/container_bulging/spill 增加 confidence>=MIN_FACT_CONFIDENCE 与逐项/顶层 evidence 门槛；prompt 补 confidence/items schema

- **写范围/行**：src/focused_review.py · `src/focused_review.py:15,42-44,120-213`
- **修前证据**：修复前 _hit('reagent_management', 0.01 confidence)/packaging/bulging/spill 纯布尔均 True；packaging/bulging prompt 本来没有 confidence/逐项字段。
- **修法**：REAGENT_PROMPT 加逐容器 confidence；packaging 逐项加 confidence；bulging 改为 items[{is_container,bulging,confidence,evidence}] 并要求 has_container_bulging=True 且至少一项合格；spill 顶层加 confidence。_hit 四类都要求数字（排除 bool）>=MIN_FACT_CONFIDENCE 且证据非空。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_focused_explicit_hits_require_min_confidence_and_row_evidence`
- **回归**：旧 tests/test_focused_review.py 正例行同步补 confidence/evidence 和 bulging items；非法 confidence=None/True/0.69/空证据全 False，高置信正例 True。

### W3-BR-07 [fixed] crop_ocr_reentry._normalize_pixel_bbox 根据实际选中的 bbox 字段决定默认 space，不再把像素框当归一化框

- **写范围/行**：src/crop_ocr_reentry.py · `src/crop_ocr_reentry.py:81-111`
- **修前证据**：修复前同时给 bbox_xyxy=[10,10,50,50] 与 bbox_norm_xyxy=[.1,.1,.5,.5] 且无 bbox_space：raw 选像素、space 选 norm -> bbox_out_of_bounds。
- **修法**：先看显式 bbox_space（显式 norm 且 norm 存在时优先取 norm 字段）；否则 bbox_xyxy > bbox > bbox_norm；默认 space 与选中字段一致。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_normalize_pixel_bbox_with_both_fields_uses_pixel_space`
- **回归**：dual 字段返回 (10,10,50,50)；仅 norm 字段仍返回 (10,10,50,50)。既有 test_crop_ocr_reentry 全过。

### W3-BR-08 [fixed] OCR placeholder 判断改整行归一化精确匹配，不再用 'none' 等 token 做整行子串匹配

- **写范围/行**：src/crop_ocr_reentry.py · `src/crop_ocr_reentry.py:37-42,156-157`
- **修前证据**：修复前 _normalize_ocr_result('Nonene') 被 `'none' in 'nonene'` 命中，accepted=[]、placeholder=1。
- **修法**：加 _PLACEHOLDER_TOKEN_SET 与两端标点 trim 表；clean.casefold().strip(...) 精确 in set 才拒。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_ocr_placeholder_filter_is_not_substring_based`
- **回归**：'Nonene' 被接受；整行 None/N/A/无法辨认。仍被拒（placeholder=3）。

### W3-BR-09 [fixed] independence_note 按 canonical axis 聚合别名：credential 与 credential_ref、host 与 base_url 等跨字段比较并归一 host

- **写范围/行**：src/claim_disagreement.py · `src/claim_disagreement.py:206-259`
- **修前证据**：修复前 {'credential':'key-ref-A'} vs {'credential_ref':'key-ref-A'} -> independent=True/shared_factors=[]。
- **修法**：_IDENTITY_AXES 改为 axis -> alias 元组；_identity_values 收集该 axis 所有字段的值，host/base_url 统一 urlparse(hostname)（含端口/路径归一）。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_independence_note_compares_canonical_aliases`
- **回归**：credential 同值 -> shared_factors 含 credential；host 与 base_url 同一 host -> shared_factors 含 host；不同则无 shared。

### W3-BR-10 [fixed] independence_note fail-closed：非 Mapping、缺 provider/host/family/credential 任一维度都返回 independent=False 与 missing_factors

- **写范围/行**：src/claim_disagreement.py · `src/claim_disagreement.py:226-259`
- **修前证据**：修复前 independence_note('x','y') 与仅 provider 的稀疏 metadata 都 independent=True。
- **修法**：非 Mapping 直接 False（missing 全四维）；四维逐一取 canonical 值，缺任一或 shared 都 False；只有四维齐备且互异才 True。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_independence_note_fails_closed_on_missing_or_non_mapping_metadata`；`tests/test_fix_p2_w3_bridge_r896.py::test_independence_note_true_only_when_all_four_factors_present_and_distinct`
- **回归**：非 Mapping、仅 provider、缺 credential 都 False；四维齐且全异才 True。旧 test_claim_disagreement 的 diff 正例补 family 字段（新契约）。

### W3-BR-11 [fixed] pipeline_gate 仅接受 True/1/'1'/'true'/'on'/'yes'，'false'/'0'/'off'/0 不再当开启

- **写范围/行**：src/claim_disagreement.py · `src/claim_disagreement.py:260-272`
- **修前证据**：修复前 pipeline_gate({'enabled':'false'}) -> enabled True/action compare。
- **修法**：新显式解析：bool 原样；int/float ==1；str casefold in 真值集；其他 False。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_pipeline_gate_does_not_treat_false_strings_as_enabled`；`tests/test_fix_p2_w3_bridge_r896.py::test_pipeline_gate_accepts_explicit_true_values`
- **回归**：7 种假值全 skip；5 种真值全 compare。

### W3-BR-12 [fixed] AnalysisReport.summary().high_risk 排除 rejected/resolved/simulated 与 analysis_failed 占位

- **写范围/行**：src/models.py · `src/models.py:174-180`
- **修前证据**：修复前 AnalysisReport([confirmed high, rejected high, simulated high]) -> high_risk=2。
- **修法**：high_risk 条件加 `f.status not in {'rejected','resolved','simulated'} and f.risk_type != 'analysis_failed'`。**跨 owner 余项**：app/server.py:3763 仍仅按 severity，ui/index.html:6083 仍计 simulated；已报告 lead 转 server/ui，同口径需它们改。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_summary_high_risk_excludes_non_real_conclusions`
- **回归**：confirmed+rejected+simulated+analysis_failed high -> summary/to_dict high_risk == 1。

### W3-BR-13 [fixed] 规则重入采纳候选时不拿 'unknown'/'未知' 覆盖 base finding 的具体 location；有效候选 location 仍可刷新

- **写范围/行**：src/second_opinion_facts_bridge.py · `src/second_opinion_facts_bridge.py:233-237`
- **修前证据**：修复前 custom evaluator 返回 location='unknown'（evaluate_risk 默认值）时，base 'shelf left' 被覆盖为 'unknown'。
- **修法**：候选取 location strip；非 unknown/未知才覆盖；候选空/unknown 时若 base 为空才补候选或 'unknown'。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_rule_reentry_keeps_base_location_when_candidate_says_unknown`
- **回归**：unknown 保留 shelf left；bench right 正常刷新；既有 bridge 测试全过。

### W3-BR-14 [fixed] _bbox_number 对超大整数 float 转换的 OverflowError/ValueError 包成 SidecarError；非有限数仍拒

- **写范围/行**：src/storage_sidecar.py · `src/storage_sidecar.py:57-70`
- **修前证据**：修复前 _bbox_number(10**400) -> OverflowError，逃出 evaluate_storage_shadow 的 except SidecarError。
- **修法**：先 type 检查，再 try float(value)/except(OverflowError,ValueError) -> SidecarError；math.isfinite(number) 检查后用 number 舍入。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_bbox_number_huge_int_is_sidecar_error`
- **回归**：10**400 抛 SidecarError；既有 test_storage_sidecar 的有限/越界/舍入用例全过。

### W3-BR-15 [fixed] load_sidecar 捕获 UnicodeDecodeError（坏 UTF-8 sidecar）转 SidecarError

- **写范围/行**：src/storage_sidecar.py · `src/storage_sidecar.py:207-221`
- **修前证据**：修复前文件 b'\xff\xfe\x00' 调 load_sidecar 抛 UnicodeDecodeError，isinstance(SidecarError)=False。
- **修法**：except 列表加 UnicodeDecodeError，统一 raise SidecarError('cannot read sidecar: ...')。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_load_sidecar_invalid_utf8_is_sidecar_error`
- **回归**：坏 UTF-8 抛 SidecarError；既有 sidecar 正常/坏 JSON 回归全过。

### W3-BR-16 [fixed] needs_human_review 只作人类路由，不再计入 hits、不再触发 Tier2；有 coded 原因时仍 tier2(+tier3)

- **写范围/行**：src/selective_escalation.py · `src/selective_escalation.py:125-137`
- **修前证据**：修复前 policy A + confirmed 0.95 + needs_human_review=True（无 coded code）-> tiers ['tier0','tier2','tier3']、escalation_calls=1。
- **修法**：拆 coded 与 needs_human：rc 仍保留 needs_human_review 供审计/人审；hits 仅对 coded 计数；human 仅由 needs_human。
- **测试**：`tests/test_fix_p2_w3_bridge_r896.py::test_needs_human_review_alone_goes_tier3_without_tier2`；`tests/test_fix_p2_w3_bridge_r896.py::test_uncertain_plus_needs_human_review_still_gets_tier2_and_tier3`
- **回归**：纯人审 -> ['tier0','tier3'], escalation_calls 0, est_calls 0；uncertain+needs_human 仍 ['tier0','tier2','tier3']；原 test_selective_escalation 全过（它的用例是 uncertain+needs_human）。

## 4. Handoff / 残余（不静默丢）

1. **A-07 — handoff → audit-agents（已收口）**：`src/agents.py` 不在本 owner 写范围；本轮初仍 `_rule_cache[risk_type]`。已报 lead，由 audit-agents 改成 `(risk_type, evidence_key)`，`tests/test_p2_agents_r896.py` 5 passed（本轮也复核）。
2. **W3-BR-12 follow-up handoff — server/ui**：`src/models.py` 的 `AnalysisReport.summary().high_risk` 已排除 rejected/resolved/simulated/analysis_failed；但 `app/server.py:3763` 仍仅按 severity 统计、`ui/index.html:6083` 仍会把 simulated 算进 high_risk。两处不在授权写范围，已告知 lead 转 server/ui owner 同口径。
3. **W3-BR-04 duplicate**：与 audit-w3-eval 的 W3-EV-15 同根；已修 `tools.py`，建议 P2 台账按一条计。

## 5. 文件清单

- 源码：`src/claim_disagreement.py`、`src/continuous_learning.py`、`src/tools.py`、`src/crop_ocr_reentry.py`、`src/storage_sidecar.py`、`src/focused_review.py`、`src/models.py`、`src/second_opinion_facts_bridge.py`、`src/selective_escalation.py`（仅这些；未改 agents/server/ui）
- 测试：新增 `tests/test_fix_p2_w3_bridge_r896.py`；更新 `tests/test_claim_disagreement.py`（independence 正例补 family 以满足新 fail-closed 契约）、`tests/test_focused_review.py`（正例行补 confidence/evidence 与 bulging items）；前轮已有 `tests/test_fix_w3_bridge_r896.py`。
- 产物：`reports/fusion/qa/p2_status_audit-w3-bridge.json`、`reports/fusion/qa/P2_FIX_audit-w3-bridge_r896.md`、`reports/fusion/qa/p2_tests_audit-w3-bridge.txt`。

未 commit；未改其它 owner 文件；未删数据。
