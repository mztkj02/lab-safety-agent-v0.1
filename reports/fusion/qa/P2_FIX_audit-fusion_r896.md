# P2_FIX_audit-fusion_r896 — audit-fusion 13 条 P2 清零

- owner：audit-fusion　日期：2026-12-22
- 写范围：`src/twin.py`、`src/tracking.py`、`src/bbox_fusion.py` + `tests/test_fusion_audit_r896.py`（只追加该测试文件）。未 commit、未重启、未联网、未改其他 owner 文件。
- 依据：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-fusion` 13 条（TW-03/04/05、BF-01..06、TR-02/03/04/05），逐条有名录，未静默丢。
- 结论：**13/13 已处置**——**fixed 11、wontfix 2、already_fixed 0、handoff 0**。JSON：`p2_status_audit-fusion.json`；原始测试：`p2_tests_audit-fusion.txt`。
- 本轮不追准确率分数；BF-01 的换口径会改 r813 anchor，因此不改（见下）。

## 一、总表（13/13）

| ID | 结论 | 说明 |
|---|---|---|
| TW-03 | fixed | BOM 报告不再被 JSONDecodeError 拒绝 |
| TW-04 | fixed | 步数 ceil+最后短步，仿真结束精确等于 duration_s |
| TW-05 | fixed | 绕行实际偏移写进 row/label/verdict（0.65m 不再被藏） |
| BF-01 | **wontfix** | r813 明确“按每个成员框计数”旧约定，改口径使 anchor 0.7411→0.7433；需 accuracy owner 重冻，不在本轮静默改 |
| BF-02 | fixed | 裁剪后负宽/零面积框丢弃 |
| BF-03 | fixed | fuse_sources 未知 method 抛 ValueError，不再静默 WBF |
| BF-04 | fixed | add_user_model 线程+进程锁、唯一 tmp、原子替换，12 线程并发全部保留 |
| BF-05 | fixed | `_as_bool` 取代 bool()，”false“/”0“等字符串正确为 False |
| BF-06 | fixed | expand_boxes 同步更新 bbox 别名，坐标不再一份新一份旧 |
| TR-02 | fixed | PPE bbox overlap 单独集合，不再污染中心点/area 事件 |
| TR-03 | **wontfix** | 全局 min_confidence 是明确的 tracker 前硬下限，既有测试断言此行为；规则只能提高，不能降低 override |
| TR-04 | fixed | 超范围时间戳捕获 OverflowError/OSError，返回 unavailable |
| TR-05 | fixed | tracking 配置读取改 utf-8-sig |

## 二、已修 11 条的实改与测试

### TW-03 — `src/twin.py:451`

`_read_text` 的编码顺序从 `utf-8, utf-8-sig, gb18030, gbk` 改为 `utf-8-sig, utf-8, gb18030, gbk`。UTF-8 BOM 文件此前 utf-8 解码成功但留下 U+FEFF，`json.loads` 再抛 Unexpected UTF-8 BOM，utf-8-sig 永远轮不到。现在 BOM 正常加载、`meta.report_encoding == "utf-8-sig"`；非 BOM 仍兼容。测试：`test_tw03_bom_report_is_loaded_not_rejected`。

### TW-04 — `src/twin.py:917-932`

步数不再 `round(duration_s/dt)`，改为 `max(1, ceil(duration_s/dt - 1e-9))`；最后一步的步长用 `duration_s - (n_steps-1)*dt` 的剩余量推进，最后一步的 `t` 写 `round(duration_s,6)`。这样 1.0/.3→最后 1.0（旧 .9）、1.1/.4→1.1（旧 1.2）、8/.3→8.0（旧 8.1），且 `steps` 全部 `t<=duration`、`SimResult.duration_s` 与最后时刻一致。测试：`test_tw04_last_step_ends_exactly_at_duration`（三参数）。

### TW-05 — `src/twin.py:991-1000,1088-1129`

- `simulate` 在绕行实际偏移与请求不同时，把 `SimResult.label/label_en` 标成「绕行（实际偏移 0.65 m）」等；不再只显示名义 1.30 m。
- `_rows_from_results` 每个 detour row 增 `applied_detour_m`（列表，实际每人偏移）和 `detour_requested_m`，verdict 追加「场地边界把实际绕行偏移缩为 0.65 m（请求 1.30 m）」。row 会进 `counterfactual()["rows"]`、summary 与 `run_twin_demo` 的 twin.json，不再只藏在 SimResult.params。
- 测试：`test_tw05_clipped_detour_reports_actual_offset_in_row_and_label`（sink 场景实际 .65/请求 1.30）。

### BF-02 — `src/bbox_fusion.py:253-262`

`expand_boxes` 裁剪 width/height 后，若 `nx2 <= nx1 or ny2 <= ny1` 则 continue 丢弃，避免完全出界的 [200,200,220,220] 变成 [200,200,100,100] 负宽框、再被 `_clean_box` 交换后当合法框。测试：`test_bf02_expand_boxes_drops_boxes_clipped_to_negative_area`。

### BF-03 — `src/bbox_fusion.py:1262-1265`

`fuse_sources` 规范化 method 后先校验白名单（wbf/weighted_boxes_fusion/weighted/union_nms/unionnms/nms 之外一律 ValueError），与 `fuse()` 一致；原实现未知值无条件走 WBF。测试：`test_bf03_fuse_sources_rejects_unknown_method_like_fuse`。

### BF-04 — `src/bbox_fusion.py:991-1079,1164-1175`

- 新线程/进程锁（`_config_write_mutex` + `_config_mutation_lock`，threading.RLock 按真实路径、Windows msvcrt / POSIX flock 的 tempdir 进程锁），用 `@_serialized_config_write` 包住 `add_user_model` 的完整读改写（签名不变，`register_user_model` 别名仍工作）。
- tmp 改为 `p.name.<pid>.<uuid>.tmp`，在 try/finally 里 replace 并清理异常残留；不再与其他写者争同一个 `.tmp`。
- 动态：12 线程并发 add 不同名字，在 `_load_raw_config` 注入 30ms 延迟放大竞争；修前出现 PermissionError 且丢更新，修后 12 个全在、无 `.tmp` 残留。测试：`test_bf04_concurrent_add_user_model_does_not_lose_updates`。

### BF-05 — `src/bbox_fusion.py:725-744` + 调用点

新增 `_as_bool(value,name)`：接受 bool、数字 0/1、字符串 true/false/yes/no/on/off（大小写不敏感），其余抛 ValueError。用于 `_normalise_entry` 的 `enabled`、`tested`、`excluded`、`local`、`user_added`；registry 的 `fusion_source`；`fuse_sources` 的 `enabled`、`excluded`、`count_norm`。因此 `"false"` 不再 `bool("false")==True`。测试：`test_bf05_false_strings_are_false_for_enabled_tested_excluded_local`（entry + count_norm）。

### BF-06 — `src/bbox_fusion.py:261-263`

expand_boxes 以 `bbox` 别名输入时，更新 `xyxy` 后同步 `nb["bbox"]=list(nb["xyxy"])`，两套坐标一致；只含 xyxy 的输入不新增多余 bbox。测试：`test_bf06_expand_boxes_keeps_supported_bbox_alias_in_sync`。

### TR-02 — `src/tracking.py:793-820,829-835`

原实现把 PPE 区 bbox overlap 直接 add 到 `center_inside`，后续该集合被所有 zone.rules 共用。现在分成 `ppe_overlap_inside`、`area_inside` 两个集合：主 inside 集合仍把 pure bbox overlap 的 PPE 区纳入状态，但事件循环按规则检查几何来源——`persistent_ppe_missing` 才允许 center∪overlap，其他规则只允许 center∪area。复现：zone 同时有 PPE+restricted、bbox 的 15px 进区而中心在线外，修前发两个事件，修后只发 PPE。测试：`test_tr02_ppe_bbox_overlap_does_not_trigger_other_zone_rules`，既有 `test_ppe_zone_uses_bbox_overlap_for_full_body_boxes` 仍过。

### TR-04 — `src/tracking.py:740-743`

`update` 的 timestamp 转换 except 加 `(OverflowError, OSError)`；1e300/1e20（OverflowError）、1e12（OSError）现均返回 `TrackingResult(status="unavailable", reason="invalid timestamp: ...")`。测试：`test_tr04_out_of_range_timestamp_returns_unavailable`（4 参数，含 inf 原有路径）。

### TR-05 — `src/tracking.py:469-474`

`load_tracking_config` 用 `read_text(encoding="utf-8-sig")`；BOM config 不再 JSONDecodeError，普通 UTF-8 兼容。测试：`test_tr05_tracking_config_with_utf8_bom_loads`。

## 三、wontfix 2 条（有据，不是漏项）

### BF-01 — 不是本轮可改的 bug，是已冻结的 r813 计分约定

- 证据原文：`src/bbox_fusion.py:486-487` 的 `fuse_wbf` docstring 明写 “`n_boxes` counts every member box (same convention as r813)”；模块头 30-32 也写 `min(n_boxes_in_cluster, n_sources) / n_sources`。
- 既有测试 `tests/test_bbox_fusion_r816.py:779-799` 用真实 pilot15 数据锁定 `wbf_row["ap50"] == 0.7411 ± 1e-4`。我按 finding 先写 distinct-source 红测试并尝试改：AP50 变 **.7433**，该既有 anchor 测试立刻失败。
- 因此回退 factor 为 `min(n_boxes,K)/K`（源内重复框仍算 count_norm 成员，这是记录在案的旧约定），保留一条名为 `test_bf01_count_norm_keeps_documented_r813_box_count_contract` 的守卫测试，防止无意改掉。若 lead/accuracy owner 认为必须换语义，需另开协议变更：改 doc + 重算所有 r813/r785 锚点 + 重冻比较基线；本轮按“不追准确率、不改已冻结口径”不做。

### TR-03 — 全局 min_confidence 是已约定并测试的硬下限

- `tests/test_tracking.py::test_unconfigured_classes_and_low_confidence_are_filtered_before_tracker` 明确：全局 .5 时，conf .4 的 person 行不得进 tracker（`fake.calls[0][0]` 只有 1 行 .8）。`make_config` 的规则默认 min_confidence=0.0 就是低于全局的配置；现有契约是规则阈值只能提高门槛，不能降低全局硬下限。
- 试把 prefilter 改为 `min(global, enabled rules)` 后，该既有测试立即失败（2 行进 tracker 而非1）。已回退；保留守卫测试 `test_tr03_global_min_confidence_is_preserved_as_hard_prefilter`。建议后续在文档/配置说明写 `effective = max(global_min_confidence, rule.min_confidence)`，避免使用者误以为规则能下调；不属于本轮代码修复。

## 四、测试与回归（原始记录 `p2_tests_audit-fusion.txt`）

- **先红**：P2 回归加入后同一测试文件：`17 failed, 7 passed in 3.00s`。其中 17 个失败对应要修的 11 条（多条参数化），2 个 wontfix 最初也为红测试（BF-01 distinct 期望、TR-03 lower-rule 期望）；深查既有文档/测试约定后回退代码并把这两个测试改成明确 legacy 守卫。
- **修后**：`tests/test_fusion_audit_r896.py` **24 passed in 0.59s**（含既有 P1 6 个 + 本轮 18 个测试/参数例）。
- **相关 10 文件**：`172 passed in 3.92s`（test_fusion_audit_r896/test_twin/test_tracking/test_bbox_fusion_r816/test_video_tracking/test_zone_registry/test_streaming/test_acceptance_runner/test_benchmark_streaming/test_risk_registry）。
- **再扩 importer/consumer**：`test_bbox_expand_r844/test_gui_controls_r855/test_usermodel_flow_r839` → **36 passed in 5.64s**；`test_gui_model_accuracy_r816/test_gui_refresh_r838/test_model_gateway_r816/test_profiles_gateway_p2_r896/test_profiles_security_r896/test_router_fallback_r839` → **107 passed in 5.82s**。合计本轮相关 **315 passed**（19 文件；含 24 个新例）。
- **一条与本轮无关的环境失败**：额外跑 `tests/test_cleanroom_r864.py` 时 `test_expert_router_relative_weights_resolve_against_project_root` 失败，因为当前工作树缺 `weights/expert_router/_r864_stub.pt`；同文件其余13通过。该失败涉及同时被别 owner 修改的 `src/lab_yolo.py` 与缺失权重文件，与本轮 3 文件改动无关，未改它。未做全仓 pytest。

## 五、文件与状态

- 修改：`src/twin.py`（TW-03/04/05）、`src/tracking.py`（TR-02/04/05；TR-03 回退无净变）、`src/bbox_fusion.py`（BF-02/03/04/05/06；BF-01 回退无净变）。
- 测试：`tests/test_fusion_audit_r896.py` 追加 P2 回归；未改其他既有测试；`git diff --check` 通过。
- 产物：`p2_status_audit-fusion.json`（13 条逐条）、`P2_FIX_audit-fusion_r896.md`（本文件）、`p2_tests_audit-fusion.txt`。
- 未 commit、未重启、未联网/调模型、未改配置/数据、未删数据。
