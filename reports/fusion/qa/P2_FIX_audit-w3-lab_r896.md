# P2_FIX_audit-w3-lab_r896 — audit-w3-lab 的 9 条 P2 逐条处置

- owner：`audit-w3-lab`；triage：`reports/fusion/qa/P2_TRIAGE_r896.md#audit-w3-lab`（W3-LAB-11..19）。
- 写范围：`src/chemical_phase.py`、`src/ppe_zoom.py`、`src/risk_registry.py`、`src/knowledge_base.py`、`src/ppe_exemption_policy.py`、`src/prelabel_clean.py` + `tests/test_p2_audit_w3_lab_r896.py`；只新增三份产物（本报告、`p2_status_audit-w3-lab.json`、`p2_tests_audit-w3-lab.txt`）。
- 结果：**9/9 有去向：7 fixed（均先红后修）+ 2 wontfix（有理由、有既有测试依据）**；`already_fixed=0`、`handoff=0`。没有静默丢条。
- 验证：新文件修前 **9 failed / 2 passed in 0.30s** → 修后 **11 passed in 0.27s**；相关 19 文件 **470 passed in 5.03s**；`py_compile` exit 0；`git diff --check` exit 0。**本轮 pytest 未设置 PYTHONIOENCODING**（raw 输出已记录）。
- 未改 evidence_rules/zone_registry/lab_memory/evaluate/calibration/toolkit/pipeline/app/ui；未 commit、未重启、未联网、未删数据。

## 总表

| ID | 状态 | 结论 | 主要位置 |
| --- | --- | --- | --- |
| W3-LAB-11 | **fixed** | chemical_phase 不再按 phase 折叠同相容器；frames_seen 用唯一帧数 | `src/chemical_phase.py:87-153` |
| W3-LAB-12 | **fixed** | ensure_built 校验 schema + 全部 6 个源文件的 sha256 | `src/knowledge_base.py:252-270` |
| W3-LAB-13 | **fixed** | ppe_zoom 顶部文档改「默认 false（需显式开启）」，运行默认不变 | `src/ppe_zoom.py:9-11` |
| W3-LAB-14 | **fixed** | available 纳入依赖/错误状态；失败后不再写 chemical_phase_recognition=true | `src/chemical_phase.py:22-32, 38-63` |
| W3-LAB-15 | **fixed** | apply_ppe_exemption* 真正读取 policy（allowed/default/high_only/on_waived） | `src/ppe_exemption_policy.py:38-156` |
| W3-LAB-16 | **wontfix** | `visual_risk_types` 全回退是 legacy 契约（有 pinned 测试），仅修 docstring 五类→七类 | `src/risk_registry.py:47-62` |
| W3-LAB-17 | **wontfix** | 跟踪事件映射 visual 风险是设计约定（与 tracking.py 两表相等被测试固定）；改需产品跨模块决定 | `src/risk_registry.py:1-4, 30-37` |
| W3-LAB-18 | **fixed** | 裁剪文件名加 uuid；LLM 调用后 finally 删除，不再留人脸图 | `src/ppe_zoom.py:151-195` |
| W3-LAB-19 | **fixed** | lab coat 纳入 relaxed 类（0.01–0.9 / max 6 / IoU 0.6） | `src/prelabel_clean.py:50-58` |

## 逐条

### W3-LAB-11 — fixed（先红后修）

- **原问题**：`merge_frame_states` 用 `phase` 做 dict key；同帧两个 Homo 被并成一个，`frames_seen` 按检测条数累加、`source_images` 按帧名去重，二者不一致；跨帧不同容器同相也并一起。
- **修法**（`src/chemical_phase.py:87-153`）：改用 list 按实例聚合；同帧检测只与之前帧的行匹配，绝不互并；跨帧同 phase 且 bbox IoU>0（或双方均无 bbox）才匹配，按 IoU 贪心分配；`confidence=max`、`source_images` 去重、`frames_seen=len(source_images)`。新增 `_bbox_iou`。
- **红测**：3 个新用例（同帧两同相、跨帧不同位置同相、重叠同容器跨帧）中的前两个修前 fail（整体 run 9 failed/2 passed）。
- **回归**：原有 `test_lab_items.py::test_process_states_merge_and_prompt` 的轻微位移 bbox（有交叠）仍合并、confidence 取 0.9、frames_seen=2，通过。

### W3-LAB-12 — fixed（先红后修）

- **原问题**：`ensure_built` 只检查 test 标注、inventory、compat 三个文件，rules/dev/vision_model 更新后继续读旧库。
- **修法**（`src/knowledge_base.py:252-270`）：先比 `schema_version`，再遍历 `meta.sources`（现有 6 个路径），按 `_sha256(当前文件) != meta 中的 sha256` 判过期；任一变化即 build+reload。无需依赖同秒 mtime，缺 hash 也能判出。
- **红测**：临时 root 只放 `rules/lab_safety_rules.json`，初始 1 条→追加 1 条，旧 ensure_built 后 counts.rules 仍=1；修后=2 且 `risk_rules` 两行。新测试修前 FAILED。
- **回归**：`test_lab_memory.py::test_knowledge_base_build_and_query` 通过。

### W3-LAB-13 — fixed（文档，先红后修）

- **原问题**：模块顶部 docstring 写 `ppe_zoom`「默认 true」，但 `enabled({})` 实际返回 False（注释称实测误报升高所以显式开关）。
- **修法**（`src/ppe_zoom.py:9-11`）：只改文档为「`true/false # 默认 false（需显式开启）`」，环境变量补 `=1 开启 / =0 关闭`；**没有改运行默认值**（不改产品已选的低误报策略）。
- **红测**：`test_w3_lab_13_ppe_zoom_doc_matches_default_off` 修前因 doc 含「默认 true」FAILED，修后 PASS。
- **回归**：`test_ppe_zoom.py::test_enabled_default_and_switches` 通过。

### W3-LAB-14 — fixed（先红后修）

- **原问题**：`available` 只看权重文件存在；`_load`/`predict` 异常被吞成 `[]`、`_error` 留着但没人读，pipeline 的 `chemical_phase_recognition` 仍写 true。
- **修法**（`src/chemical_phase.py:22-32, 38-63`）：`available` 要求 weights 存在且 `_error` 为空；model 未加载时用 `importlib.util.find_spec("ultralytics")` 判断依赖。错误仍写 `_error`/`error` 并返回 []，但之后 `available=False`，pipeline 不再把它当已启用。
- **红测**：weights 存在、`_load` 抛 `RuntimeError("model-load-boom")`：旧 `available` 仍 True；修后 detect()=[]、error 含 boom、`available is False`。新测试修前 FAILED。
- **说明**：未改 pipeline（不在本轮写范围）；本实例一次失败后 `available=False`（不反复重试损坏模型）。

### W3-LAB-15 — fixed（先红后修）

- **原问题**：`apply_ppe_exemption` / `apply_ppe_exemption_to_findings` 接收 `policy` 但函数体从不读取；config 里的 `high_only/allowed_levels/default_level/on_waived` 是装饰，改 policy 不影响行为。
- **修法**（`src/ppe_exemption_policy.py:38-156`）：新增 `_policy_settings`（None 时 `load_policy`，文件缺失/坏则回退内置默认）、`_normalize_with_policy`、`_level_counts`；按 `allowed_levels`/`default_level` 归一；`high_only=False` 时所有有效等级都计数；豁免时用 `on_waived.remove_risk_type`、`if_no_remaining_risk_types_set_status`、`reason`；`to_findings` 用 policy 归一后的等级，`user_input_required` 随 counted。默认配置下与原硬编码完全一致。
- **红测**：修前 `policy high_only=False` 对 low 仍 waived、custom reason/status 不生效、to_findings exempted_count=1；修后全部符合。新测试修前 FAILED。
- **回归**：既有 `tests/test_ppe_exemption_policy.py`（默认 high/low/medium/unknown、非法等级、例外 reason、policy tag、visual_status）全过；`test_gui_high_risk_ppe_r773.py` 过。

### W3-LAB-16 — **wontfix**（行为保留；仅修改 docstring）

- **理由（证据）**：`visual_risk_types` 的 fallback 是既有 legacy 兼容契约：`tests/test_risk_registry.py:69-71` 明确断言 `visual_risk_types({}) == VISUAL_RISK_TYPES` 且 `visual_risk_types({"risk_types": ["normal"]}) == VISUAL_RISK_TYPES`（7 类）。旧 strategy 用 `["normal"]` 表示默认；若改成 fail-closed，这类旧配置会静默关闭所有视觉风险，风险大于收益。要支持「显式全部关闭」，需要独立开关并同步 agents/UI/测评，不能在本轮 6 文件的 `risk_registry.py` 单边改。
- **实际改动**：只把 `visual_risk_types` docstring 的「完整五类」改为「完整七类」并注明 legacy 回退契约（`src/risk_registry.py:47-62`），行为未变。
- **证据**：probe：`visual_risk_types({"risk_types": []})` 与 typo 列表仍返回 7 个视觉类型；pinned 测试保持通过。如果要清零，建议 owner 决定「新 strategy 明确空=关闭，旧无字段=默认」并用显式版本字段演进。

### W3-LAB-17 — **wontfix**（产品层决定，未改行为）

- **理由（证据）**：该映射是设计选择——模块 docstring 明确「跟踪事件不新增风险类别，而是映射回原有视觉风险」；`tracking.py:31-37` 有同表 `_RISK_TYPE_BY_EVENT`，`tests/test_risk_registry.py:39-50` 固定两表相等、`TRACKING_RISK_TYPES ⊆ VISUAL_RISK_TYPES`。要给 restricted_area_entry/zone_dwell 显示「限制区域进入/区域停留」这样的风险名，必须新增风险类型，并同步 `tracking.py`、`evaluate.py`、mainpath/UI 与评测口径，超出本轮写范围，也不应在 registry 一侧独改导致两表漂移。
- **建议 handoff**：产品/UI owner 若要真实事件名，可新增 registry 风险类型或只加展示用 `event_label`；不要直接改这张被测试固定的映射。本轮无代码行为改动（`src/risk_registry.py:30-37` 原样）。

### W3-LAB-18 — fixed（先红后修）

- **原问题**：`scan_image` 在共享 `work_dir`（pipeline 用系统 temp 的 `safety_ppe_zoom/`）按 `{stem}_head{index}.jpg` 写裁剪图，用后不删；同名 stem 会覆盖。人脸 PII 残留。
- **修法**（`src/ppe_zoom.py:151-195`）：文件名改为 `{stem}_{uuid4().hex}_head{index}.jpg`；`crop.save` 与 `llm.analyze_images` 放进同一 try；`finally` 执行 `crop_path.unlink(missing_ok=True)`（OSError 吞掉）。成功/异常都清理，同名 stem 不同路径不冲突。
- **红测**：修前 `scan_image` 后 `person_head0.jpg` 仍在；同 stem 两次 scan 的 crop path 完全相同（`set(seen)` 只有 1 个）。两新测试修前 FAILED，修后 PASS。
- **回归**：`test_ppe_zoom.py` 全部 4 个旧用例通过（含 `unavailable`、on_forehead 等）；pipeline 未改。

### W3-LAB-19 — fixed（先红后修）

- **原问题**：`prelabel_clean` 只有 `person` 特判放宽，文档承诺的 `lab coat` 仍用 0.55 上限；满框白大褂仍被丢。
- **修法**（`src/prelabel_clean.py:50-58`）：`relaxed = cls in ("person", "lab coat")`；relaxed 类用 min_area 0.01 / max_area 0.9 / max_count 6 / IoU 0.6，其它类不变。P1 的 W3-LAB-04 已移除默认面积预过滤，所以这里能真正放宽。
- **红测**：修前 `clean([(0,0,600,1000,0.9,"lab coat")],1000,1000) == []`；修后保留；0.95 lab coat 仍丢弃，非放宽类 test tube 0.60 仍丢弃。新测试修前 FAILED，修后 PASS。
- **回归**：`test_fix_w3_lab_r896.py::test_w3_lab_04_*`、`test_prelabel_guard.py` 全过。

## 测试与原始输出

| 项目 | 结果 |
| --- | --- |
| 新文件（`tests/test_p2_audit_w3_lab_r896.py`，11 tests）修前 | **9 failed, 2 passed in 0.30s** |
| 新文件修后 | **11 passed in 0.27s** |
| 相关 19 文件（含 P0/P1 回归） | **470 passed in 5.03s** |
| `python -m py_compile` 6 src + 1 test | exit 0 |
| `git diff --check` | exit 0 |
| raw output | `reports/fusion/qa/p2_tests_audit-w3-lab.txt`（未设 PYTHONIOENCODING；头部记修前红测计数） |

相关 19 文件命令（完整输出在 raw 文件）：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_p2_audit_w3_lab_r896.py tests\test_fix_w3_lab_r896.py tests\test_fix_w3_lab_p0_r896.py tests\test_lab_items.py tests\test_lab_items_bbox_fail_closed.py tests\test_labware_label_policy.py tests\test_ppe_exemption_policy.py tests\test_gui_high_risk_ppe_r773.py tests\test_ppe_veto.py tests\test_ppe_zoom.py tests\test_prelabel_guard.py tests\test_risk_coverage_policy.py tests\test_risk_registry.py tests\test_lab_memory.py tests\test_speed_pipeline.py tests\test_chemeq25_risk_consumption.py tests\test_crop_ocr_reentry.py tests\test_risk_rules.py tests\test_risk_rules_integration.py -q
```

**未跑全量**（本轮只做相关回归 19 文件 470 passed；全量可能受其他 owner 并行改动影响）。

## 变更文件 / 产物

| 文件 | 动作 |
| --- | --- |
| `src/chemical_phase.py` | W3-LAB-11 聚合重写 + W3-LAB-14 available 依赖/错误判定 |
| `src/knowledge_base.py` | W3-LAB-12 全源 sha256 失效检测 |
| `src/ppe_zoom.py` | W3-LAB-13 文档默认值；W3-LAB-18 uuid 裁剪名 + finally 删除 |
| `src/ppe_exemption_policy.py` | W3-LAB-15 policy 参数真正生效（helpers + 两个 apply） |
| `src/prelabel_clean.py` | W3-LAB-19 lab coat 纳入 relaxed |
| `src/risk_registry.py` | W3-LAB-16 docstring 五类→七类 + legacy 注释；W3-LAB-17 不改行为 |
| `tests/test_p2_audit_w3_lab_r896.py` | 新增 11 个回归（修前 9 failed / 修后 11 passed） |
| `reports/fusion/qa/p2_status_audit-w3-lab.json` | 逐条状态（items 9 条，fixed 7 / wontfix 2） |
| `reports/fusion/qa/P2_FIX_audit-w3-lab_r896.md` | 本报告 |
| `reports/fusion/qa/p2_tests_audit-w3-lab.txt` | 原始 pytest 输出 |

> 备注：`knowledge_base.py` 原工作副本为 CRLF（.gitattributes 为 eol=lf），本轮落盘统一 LF；`git diff --ignore-cr-at-eol` 的实质改动仅 `ensure_built` 10 行。`ppe_exemption_policy.py` 等其余文件未改行尾。
