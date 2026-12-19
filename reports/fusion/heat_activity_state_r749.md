# 热活动 / 15s余热状态机（用户口径3B；r749）

- 模块：`src/heat_activity_state.py`；测试：`tests/test_heat_activity_state.py` **17 passed**；读取：`config/risk_policy_r746.json`（flammable_near_heat: active_option=B, residual_heat_active_window_s=15，可调0–300）。
- **Shadow原型；未接默认/未接流式runtime；不产生confirmed finding；不是验收/真实视频准确率证明。**

## 语义（用户3B：active含刚熄仍烫；时间限制15s）
- 观测：带时间戳（`timestamp_s` 或 `ts_ms`/`timestamp`）的序列；字段`heat_observed`/`active_indicator`/`heat_active`任一显式为True→active（明火/通电加热/发热指示），记录`last_heat_seen_ts`并重置余热计时。
- 最后热指示后，显式熄灭/无热活动：
  - `age = ts - last_heat_seen_ts ≤ window(默认15s)` → **active（residual_heat=True）**，reason `residual_heat_within_15s`；
  - `>15s` → **inactive**，reason `residual_heat_expired_after_15s`；
  - 重燃/新的热指示→重新active并重置。
- 尚无任何热指示且明确negative→inactive；信号缺失/None/非bool/无有效时间戳/时间倒退/状态机异常→**unclear fail-closed**，不自动清空、不自动确认；时间倒退不更新last_ts、不破坏此前状态。
- 窗口从policy读取；`set_param(...,"residual_heat_active_window_s",30)`后同一序列由inactive→active（实测）；也可显式`window_s=`覆盖并校验0–300；原policy不被修改；输出带policy_hash。
- `to_gate_fields(state)` → `{heat_active, residual_heat, last_heat_off_age_s, evidence}` 可送入`risk_policy_gate.evaluate_candidate`：
  * 可见热活动→heat_active=True；
  * 余热≤window→heat_active=False, residual_heat=True, age；
  * inactive→False/False；unclear→None（→gate human_review）。

## 测试（17 passed, ~0.35s）
- 可见热；初次negative inactive；无信号unclear；熄后10s active、边界15s active、15.1s inactive；重激活重置；热后unknown→unclear；缺失/坏时间戳/非mapping/非bool值→unclear；时间倒退fail-closed且状态可继续；ts_ms支持；policy override15→30改变状态且原policy不变；显式window覆盖/范围校验；to_gate_fields四种状态；与policy_gate集成（余热active+独立明确易燃物同台≤50cm无隔挡→risk_candidate；超窗→suppressed；unknown→human_review）；输入与policy不变/确定性/confirmed0/shadow_only。

## 边界与下一步
- 仅单轨状态机（无跟踪ID/多热源合并）；多条track需外面按track_id实例化。
- 单张静帧不能测15s，必须时序视频时间戳；当前streaming benchmark未接本状态机/未在真实视频上校准。
- 未接默认/未写finding；`commons035`/active静帧等仍走human review；需预注册真实视频测试+证据审计。
