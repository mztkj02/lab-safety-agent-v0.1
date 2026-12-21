# FIX_FUSION_r896 — TW-01 / TW-02 / TR-01 修复

- 修复人：audit-fusion　时间：2026-12-21
- 范围：只改 `src/twin.py`、`src/tracking.py`，新增 `tests/test_fusion_audit_r896.py`；未动 `src/bbox_fusion.py`、app/ui、数据；未 commit、未重启服务、未联网/调模型、未打印 key。
- 产物：本报告；原始 pytest 输出 `reports/fusion/qa/fix_fusion_r896_pytest.txt`。

## 一、结论

三条 P1 已修，先写失败回归、再最小改：

| ID | 修法一句话 | 回归 |
|---|---|---|
| TW-01 | 窗口内未触发不再直接叫 avoided；延长到足够覆盖人员走完/停下的时间复算，真延迟则给 `delayed_trigger_at_s`，延长后仍未触发才 `avoided=True` | demo 2s 窗口：减速×0.5 改为「窗口内未触发；延长推演后 2.50s 触发（推迟 1.20s）」；8s 仍为「推迟 1.20s」 |
| TW-02 | 先把每个人与其目标危险源配对（目标最近的，同目标取半径最大），再从配对路线里选最危险的中点 | 两 finding 场景现为 P2→H2 中点 `(3.5,1.3)`，不再跨配成 `(6.55,0.95)`；隔离栏下 P2|H2 `first_entry_s is None` |
| TR-01 | `_ZoneState` 增 `entry_reported`，`restricted_area_entry` 不再只在首帧判定；各门槛首次全部满足时尝试一次并记账，停留/离开状态按原语义 | 默认口径 conf `.4→.8` 会在第二帧补发；`min_duration=1` 在 1s 时发；被 cooldown 抑制的重入不在停留中补发 |

## 二、改法细节

### TW-01 有限窗口 ≠ 避免（`src/twin.py`）

- `_rows_from_results`（现 1075 起）：不再用 `avoided = base.triggered and not res.triggered` 直接下避免结论；窗口内未触发的行先写「在 X s 推演窗口内未触发（是否避免待确认）」，`avoided=False`。新增每行字段 `delayed_trigger_at_s`（初值 None）与 `avoidance_horizon_s`。
- 新增 `_avoidance_horizon`（1115 起）：按 `_init_state` 后的起点/终点/步速算出足够走完、反应、减速停下的时长（`distance / speed + REACTION_TIME + speed / BRAKE_DECEL + 2*dt`，向上取整到 dt 的整数倍）；detour 用平移后的起点/终点，slow_down 用实际步速。
- 新增 `_confirm_avoidance`（1136 起），由 `counterfactual`（1160 起）在 `_rows_from_results` 之后调用：只对「基线已触发、该干预窗口内未触发」的行，用上述 horizon 重跑 `simulate`。
  - 延长后发现触发：`avoided=False`、`delayed_trigger_at_s=extended.triggered_at_s`、`delay_s` 用延长触发时刻减基线，verdict 写「在 X s 推演窗口内未触发；延长推演后在 Y s 触发（推迟 Z s）」。
  - 延长后仍未触发：才置 `avoided=True`，verdict 写「避免了触发（延长推演至 H s 确认）」。
  - 基线本来未触发：保持原来的「不干预本身就没触发，对照无意义」，不扩算。
- 这样 `avoided` 的语义从「窗口内没看到」收紧为「延长确认后仍未触发」；summary 用的是更新后的 verdict。原有 8s 的 demo 结果（减速仍触发、隔离栏仍避免）不变。

### TW-02 隔离栏配对（`src/twin.py:1020`）

- 原实现 `for p: for h: if h.danger_radius > best` 会把先遍历到的 person 和后面更大半径的 hazard 拼在一起。
- 现对每个 person 先取离 `p.dest_x/p.dest_y` 最近的危险源（同距离取 `danger_radius` 最大，保持稳定），得到各自自己的路线，再在这些人-危险源对里按 `danger_radius` 取最危险的一对，最后用该对的中点。
- 复现场景（`food_drink`/右侧实验台 H1=.70，`chemical_spill`/地面通道 H2=1.15）：修复前是 `(6.55,0.95)`（P1×H2 跨配）；修复后是 P2→H2 的 `(3.5,1.3)`。
- **审计文本书的一处口径纠正**：原 `code_audit_r896_fusion.md` 的测试建议写「断言 barrier 中点等于 P1→H1 的 (8.1,2.1)」，那与「最危险路径」矛盾——H2 半径更大，正确选中的应是 **P2→H2 的 (3.5,1.3)**。发现本身（P1 与 H2 错误跨配）不变；修复以 `report` 的「最危险路径」定义为准，新增测试也按 (3.5,1.3) 写。
- 说明：多危险源时 `triggered` 是任意一对触发；挡最危险路径不等于全场景不再触发。该语义未改。本测试只断言 P2|H2 被挡（`first_entry_s is None`）；P1 仍可能自己触发。

### TR-01 restricted_area_entry 首帧门槛（`src/tracking.py`）

- `_ZoneState`（457 行）增 `entry_reported: bool = False`。
- 移除只服务旧 gate 的局部 `entered_zones`；原 824 行 `zone_name not in entered_zones` 改为 `zone_state.entry_reported`。
- 现在 `restricted_area_entry` 在「已在区内」的每一帧都会走到启用/class/confidence/min_area/min_duration 等判定；任一门槛未过只 `continue`，不记账，之后仍可补发。首次全部满足时构造事件并调用 `_emit`，随后即置 `entry_reported=True`（无论 `_emit` 是否因 dedup/cooldown 返回 None），保证是边沿事件，不会在同一段停留中冷却结束后又补发。离开区域时 `_ZoneState` 被删、新进入得到新的 flag。
- 因此默认口径（全局 .35、规则 .5）下首帧 conf .4、后续 .8 可在 .8 帧发；`min_duration_seconds=1` 会在第 1s 发；cooldown/dedup 原有抑制和重新进入后再发仍由 `_emit` 负责。

## 三、测试

新增 `tests/test_fusion_audit_r896.py` 共 6 个测试（合成场景+FakeTracker，不依赖模型/网络）：

1. `test_tw01_untriggered_in_window_is_not_reported_as_avoided` — 2s 窗口下 avoided=False、delayed_trigger_at_s=2.5、delay_s=1.2、verdict 不含「避免」；8s 下仍触发/推迟 1.20s。
2. `test_tw01_barrier_still_true_avoid_when_extended_confirmation_finds_none` — 隔离栏延长确认仍 avoided=True。
3. `test_tw02_barrier_midpoint_uses_the_persons_own_target_hazard` — 中点=(3.5,1.3)，且挡住 P2|H2。
4. `test_tr01_restricted_entry_retries_after_low_first_frame_confidence` — `.4,.8,.8` 第二帧补发且 entered_at 仍是 0s、duration=1.0。
5. `test_tr01_restricted_entry_min_duration_emits_later_not_never` — `min_duration=1` 第 1s 发一次。
6. `test_tr01_suppressed_reentry_does_not_fire_mid_stay_when_window_expires` — 被 cooldown 抑制的重入不中途补发，离开再进入可发。

原始命令与输出（全文在 `reports/fusion/qa/fix_fusion_r896_pytest.txt`）：

```
修前：.venv\Scripts\python.exe -m pytest tests\test_fusion_audit_r896.py -q -p no:cacheprovider
      5 failed, 1 passed in 0.17s
修后：同一命令 -> 6 passed in 0.09s
相关回归：tests/test_fusion_audit_r896.py + test_twin.py + test_tracking.py +
          test_bbox_fusion_r816.py + test_video_tracking.py + test_zone_registry.py +
          test_streaming.py + test_acceptance_runner.py + test_benchmark_streaming.py +
          test_risk_registry.py
      -> 154 passed in 2.79s
```

修前 5 个失败分别是 TW-01（`slow["avoided"]` True）、TW-02（中点 6.55,0.95 非 3.5,1.3）、TR-01 三例（首帧低 conf 不补发 / min_duration 不发 / 被抑制重入后在停留中补发）；1 个通过是 TW-01 的隔离栏真避免对照（修复前后均通过）。

## 四、变更文件与检查

- `src/twin.py`：`_suggest_barrier`、`_rows_from_results`、新增 `_avoidance_horizon`/`_confirm_avoidance`、`counterfactual` 调用确认。
- `src/tracking.py`：`_ZoneState.entry_reported`、进入判定 gate 与记账。
- `tests/test_fusion_audit_r896.py`：新增。
- 未改 `src/bbox_fusion.py`、app/ui、既有测试、配置、数据；未跑全仓 pytest（只跑上述相关 10 个文件 154 项）；未 commit、未重启。
- `git diff --check` 通过。
