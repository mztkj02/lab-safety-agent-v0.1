# R3 逐行复审 · src-fusion（6 文件）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；分支 `1221night`。
- 基线：开工时 HEAD `31b872a`；复审期间上游又落了 4 个 R2 修复提交，当前 HEAD `047b664`。
  `git diff 31b872a 047b664 -- src/twin.py src/stream_ingest_r876.py src/tracking.py src/sensor_fusion.py src/bbox_fusion.py src/video_analyzer_r876.py` **为空**（6 个目标文件逐字节未变，SHA256 见下表）；其它文件的变化（`zone_registry.py` 否定词正则）不影响本报告探针，探针在 `047b664` 上实跑。
- 只读：未改 `src/`、`app/`、`ui/`、`tests/`；只新增本报告与 `probes/repro_r3_src_fusion_probe.py` / `.out.txt`。
- 结论：**新增 5 条 — P0 0 / P1 0 / P2 4 / P3 1**。
- 去重：已读 `R2_CLOSURE_r896.md`、`reaudit2_src-stream.md`（stream_ingest / video_analyzer）、`reaudit2_src-core.md`、`reaudit2_audit-server-2.md` 中 bbox_fusion 相关段、`code_audit_r896_fusion.md`（TW/TR/BF）、`code_audit_r896_w3_shadow.md`（sensor_fusion W3-SH-04/05）及 `RETRO_P2_ADDENDUM_r896.md`。本报告 5 条均不在这些已记录条目里；R2 已修项未重报，R2 仍存在的条目只在 §4 备注、不另计新 ID。

## 覆盖

| 文件 | 行数（read 工具） | SHA256 前 16 | 已读分段 |
|---|---:|---|---|
| `src/twin.py` | 1691 | `BF27E0EC03F4A2CC` | 1–250 / 251–500 / 501–750 / 751–1000 / 1001–1250 / 1251–1500 / 1501–1691 |
| `src/stream_ingest_r876.py` | 1690 | `35886628AE475DA7` | 1–220 / 221–460 / 461–700 / 701–940 / 941–1180 / 1181–1420 / 1421–1690 |
| `src/tracking.py` | 906 | `158A2C2DB06ED06B` | 1–240 / 241–480 / 481–720 / 721–906 |
| `src/sensor_fusion.py` | 738 | `D2557175D1ABC14B` | 1–250 / 251–500 / 501–738 |
| `src/bbox_fusion.py` | 1317 | `A6B170A5E131E349` | 1–250 / 251–500 / 501–750 / 751–1000 / 1001–1250 / 1251–1317 |
| `src/video_analyzer_r876.py` | 792 | `FAFB23F7446CF98C` | 1–250 / 251–500 / 501–792 |

**已读 7134 / 7134 行，无跳段，未读 0 行。** 另只读核对了调用/被调语义：`src/video_tracking.py:80-149`、`src/streaming.py:530-560,780-860`、`src/pipeline.py:150-240,757-787`、`src/zone_registry.py:219-275`、`configs/zones.json`、`tests/test_tracking.py`、`tests/test_twin.py`、`tests/test_video_tracking.py`、`tests/test_bbox_fusion_r816.py`、`tests/test_sensor_fusion.py`、`tests/test_video_analyzer_r876.py`。

**验证**
- `.venv\Scripts\python.exe -m pytest tests/test_tracking.py tests/test_fusion_audit_r896.py tests/test_sensor_fusion.py tests/test_sensor_fusion_integration.py tests/test_bbox_fusion_r816.py tests/test_bbox_expand_r844.py tests/test_stream_ingest_r876.py tests/test_video_analyzer_r876.py tests/test_twin.py tests/test_video_tracking.py -q` → **243 passed in 24.98s**（现有用例全绿，以下均为其未覆盖的缺口）。
- 探针：`.venv\Scripts\python.exe -X utf8 reports\fusion\qa\reaudit3\probes\repro_r3_src_fusion_probe.py`；输出 `probes/repro_r3_src_fusion_probe.out.txt`（F1–F6，UTF-8）。F1 用到真实 `supervision 0.33.2` + `trackers.ByteTrackTracker`；其余纯标准库 / fake event。
- 6 个目标文件 `git status --porcelain` 为空；未联网、未调模型。

## 总表

| ID | 级别 | 位置 | 问题 |
|---|---|---|---|
| R3-FUS-01 | **P2** | `src/tracking.py:505-530,699-711,725-730` | `TrackingEngine.reset()` 不清默认 ByteTrack 后端：`_SupervisionByteTrack` 没有 `reset()`，内部 tracker 的 `_last_timestamp`/tracks/ID 分配器全部保留；reset 后新视频（时间戳从 0 起）的 update 被 ByteTrack 以「timestamp 早于上一次」整段跳过 |
| R3-FUS-02 | **P2** | `src/sensor_fusion.py:282-288,594-597,497-508` | 数值超限温度（severity≠high）不算 `_is_alarm` → 全部进 `risk_sensors`，绕过 `alarm_cooldown_seconds` 去重：同一传感器 3 个超限读数生成 3 条 `overheating` |
| R3-FUS-03 | **P3** | `src/sensor_fusion.py:670-677` | 「区域配置为应有气体监测但未提供气体传感器事件」的 missing_evidence 只遍历 **visual** 出现的区域；纯传感器输入（pipeline 的预融合 `fuse_events([], sensor_rows)` 正是这种）永远不报 |
| R3-FUS-04 | **P2** | `src/stream_ingest_r876.py:184-187,247-260,296-318` | `redact_url` 兜底正则把 `?`/`#` 当终止符：密码里含未编码 `?` 或 `#` 的畸形 URL 原样泄露明文，`_sanitize_error` 同样不打码 |
| R3-FUS-05 | **P2** | `src/bbox_fusion.py:1108-1156` | `add_user_model` 的「原地更新」是整条替换：只传 weight 去更新一个 api 型 user model，会把它降级成 `local_weights` 并丢掉 `api_key_env/base_url/model/provider` |

---

### R3-FUS-01 · P2 · BUG · `TrackingEngine.reset()` 不清默认 ByteTrack 后端，reset 后新视频整段无跟踪

**位置**
- `src/tracking.py:505-530`：`class _SupervisionByteTrack` 只有 `__init__` / `update`，**没有 `reset`**。
- `src/tracking.py:699-711`：默认后端 `self._tracker = _SupervisionByteTrack(supervision, tracker_class(**self._tracker_options))`（真实 `trackers.ByteTrackTracker` 被包在里面）。
- `src/tracking.py:725-730`：`reset()` 只做 `self._states.clear(); self._last_emitted.clear(); reset = getattr(self._tracker, "reset", None); if callable(reset): reset()` → 外层 wrapper 没有 reset → 什么也没调。

**证据原文**
```python
725     def reset(self) -> None:
726         self._states.clear()
727         self._last_emitted.clear()
728         reset = getattr(self._tracker, "reset", None)
729         if callable(reset):
730             reset()
```
实测 `getattr(engine._tracker, "reset", None) is None`，而 `engine._tracker.tracker.reset` 是 `trackers.core.bytetrack.tracker.ByteTrackTracker.reset`（源码：`self.tracks=[]; self._last_timestamp=None; self._reset_id_allocator()`，docstring 明说「Call this method when switching to a new video or scene」）。上层 `video_tracking.py:100,136` 与 `streaming.py:555` 都在调用 `tracking_engine.reset()`，以为已清零。

**复现（F1，已实跑）**
```python
cfg = {"enabled": True, "classes": ["person"], "min_confidence": 0.0,
       "state_ttl_seconds": 2.0, "tracker": {"algorithm": "bytetrack"}, "rules": {}, "zones": []}
e = TrackingEngine(config=cfg)          # 不注入 tracker → 走默认 ByteTrack
det = lambda: [{"class_name": "person", "bbox": [10, 10, 60, 60],
                "confidence": 0.9, "ppe_missing": ()}]
for i in range(41): e.update(det(), timestamp=i * 0.1)   # 0.0..4.0s → track_id 0
e.reset()
for i in range(6): e.update(det(), timestamp=i * 0.1)    # 新视频时间戳又从 0.0 起
```
```
before reset: last track_ids = [0] | last ts = 4.0
wrapper has reset attr: False | inner has reset: True
after reset 6 frames (t=0.0..0.5): tracks per frame = [[], [], [], [], [], []]
ByteTrack warnings 'earlier than previous timestamp': 6
```
warning 原文：`ByteTrackTracker: timestamp 0.0 is earlier than the previous timestamp 4.0. Skipping update; pass capture times in non-decreasing order.`

**触发条件 / 影响**
- 任何「同一个 `TrackingEngine` 处理第二个视频」的用法：`run_video_tracking(video, detector, out, engine=engine)` 支持外部传入 engine（`tests/test_video_tracking.py:84,118` 就是这么用的，只是用了 fake tracker 不暴露此问题）。
- 第一个视频最后时间戳若是 60 s，第二个视频的 `0..60 s` 所有 update 都被 ByteTrack 跳过 → 该段 `tracks=[]`、`events=[]`，区域进入/滞留/PPE 全部漏报，且不报错、状态仍是 `ok`。
- 即使第二段的时间戳更大：track_id 从旧 ID 分配器继续、旧 tracks 仍在 `lost_track_buffer` 里，可能把新视频的人匹配到上一段的人；`reset()` 的「清空」语义不成立。
- 备注：`streaming.py` 的时间戳是 epoch 秒（跨流递增），不会触发时间倒退，但 track_id/旧 tracks 不重置的问题仍在；视频线（时间从 0 起）是主要触发路径。

**最小修法**
- 给 `_SupervisionByteTrack` 加：
  ```python
  def reset(self) -> None:
      reset = getattr(self.tracker, "reset", None)
      if callable(reset):
          reset()
  ```
  （或在 `TrackingEngine.reset` 里对 `getattr(self._tracker, "tracker", None)` 也调 reset）。
- 回归：真实 backend 下「video1 t=0..4 → reset → video2 t=0..0.5」必须出 tracks，且 reset 后 track_id 从 0 重新分配；注入 fake 双层 tracker 也能验证内层 reset 被调用。

---

### R3-FUS-02 · P2 · BUG · 数值超限温度绕过告警去重，重复 `overheating`

**位置**
- `src/sensor_fusion.py:282-288` `_is_alarm`：`severity == "high"` 或 `value` 在 `_ALARM_VALUES`（字符串集合）里才为 True；`85.0` 不是 alarm。
- `src/sensor_fusion.py:594-597` `_select_alarm_sensors`：`if not _is_alarm(sensor): selected.append(sensor); continue` → 所有非 alarm 读数原样全进 `risk_sensors`。
- `src/sensor_fusion.py:497-508` `_temperature_risk`：`over_limit = value_c is not None and value_c >= limit_c` 独立于 `_is_alarm`，因此每条超限读数都会产出一条 risk。

**复现（F2，已实跑）**
```python
from sensor_fusion import SensorEvent, fuse_events
def t(sec, sev):
    return SensorEvent(sensor_id="temp-1", type="temperature", value=85.0, unit="°C",
                       timestamp="2026-12-11T06:00:%02d+00:00" % sec,
                       zone="bench", severity=sev, quality=0.95)
r = fuse_events([], [t(0, "medium"), t(10, "medium"), t(20, "medium")],
                alarm_cooldown_seconds=60.0)
len(r["inferred_risks"])   # 3
```
```
severity=medium, 85°C × 3 (t=0/10/20s, cooldown=60s) -> 3 risks:
  [('overheating','uncertain',['sensor_1:temp-1']),
   ('overheating','uncertain',['sensor_2:temp-1']),
   ('overheating','uncertain',['sensor_3:temp-1'])]
severity=high   (对照，_is_alarm=True) -> 1 risks
```
bench 默认 `temperature_limit_c=70`，85°C 超限。把 severity 改成 high（或 value="alarm"）后同 cooldown 只剩 1 条，说明去重只对 `_is_alarm` 生效。

**影响**
- `_select_alarm_sensors` 的契约（docstring：同一传感器/区域/类型的报警只生成一次，解除后冷却期内不重报）被绕过：持续超温时每来一条读数就多一条 `overheating`（severity=high、status=uncertain），`pipeline._fusion_risk_to_finding` 会为每条生成 finding → 报告/事件数虚高、重复告警。
- `alarm_cooldown_seconds` 对最常见的「medium 温度 + 数值超限」形态完全无效（真实传感器常只给数值和 severity=medium，见 tests 的 `temperature_event`）。

**最小修法**
- 让温度超限也走同一状态机：把 zone 的 `temperature_limit_c`（`_scene_profile` 已能算）传进 `_select_alarm_sensors`，或先按 (sensor_id, zone) 建 limit 表；判定 `alarm_like = _is_alarm(sensor) or (kind in _TEMP_TYPES and value_c is not None and value_c >= limit)`；alarm_like 用 `active/cooldown` 去重，非 alarm 读数仍 `selected.append` 供温升趋势使用。
- 或（更小改动）在 `fuse_events` 生成 risks 后按 `(sensor_id, zone, risk_type)` 应用与 `alarm_cooldown_seconds` 相同的去重。补回归：medium/85°C × 3 在 cooldown 内 → 1 条；high 路径不变。

---

### R3-FUS-03 · P3 · BUG · 「应有气体监测但未提供气体传感器」只查 visual 区域

**位置**：`src/sensor_fusion.py:670-677`
```python
670     for zone in dict.fromkeys(visual["zone"] for visual in visuals if visual["zone"] != "unknown"):
671         if _scene_profile(zone, scene_model, registry)["gas_monitoring_expected"]:
...
676             if not has_gas:
677                 missing.append(f"区域 {zone} 配置为应有气体监测，但未提供气体传感器事件")
```

**复现（F3，已实跑）**
```python
ev = SensorEvent(sensor_id="temp-1", type="temperature", value=85.0, unit="C",
                 timestamp="2026-12-11T06:00:00+00:00", zone="fume_hood",
                 severity="high", quality=0.95)
r = fuse_events([], [ev])      # fume_hood 默认 gas_monitoring_expected=True
```
```
visuals=[] + temp@fume_hood -> missing_evidence =
  ['同区域同时间窗内缺少工作热源佐证', '未提供视觉事件，传感器报警缺少现场视觉佐证']
contains gas-monitoring warning: False
加上同区 visual 后 missing_evidence = [..., '区域 fume_hood 配置为应有气体监测，但未提供气体传感器事件']
contains gas-monitoring warning: True
```
同一条「有没有气体传感器」的事实，只因为多了一条 visual 就出现/消失。

**影响**：`pipeline.py:175` 在视觉结果到达前就 `fuse_events([], sensor_rows)` 生成给 prompt 的传感器上下文；纯传感器输入时这条监测缺口提示永远缺失，`missing_evidence` 不完整 → 模型/人工看不到「该区本应有气体监测却没有任何气体传感器事件」。不改变已生成 risk 的 status，故 P3。

**最小修法**：把区域集合改成 visual 与 sensor 的并集（排除 `unknown`）：
```python
zones = {v["zone"] for v in visuals} | {s["zone"] for s in sensors}
for zone in dict.fromkeys(z for z in zones if z != "unknown"): ...
```
补测试：`fuse_events([], [temp@fume_hood])` 的 missing_evidence 含气体监测提示；同区有 gas 事件时不提示。

---

### R3-FUS-04 · P2 · SECURITY · `redact_url` 对密码含未编码 `?` / `#` 的畸形 URL 原样泄露明文

**位置**
- `src/stream_ingest_r876.py:184-187` `_SCHEME_USERINFO_RE`：secret 字符类 `[^\s?#]+` 遇到 `?` / `#` 就停，匹配不到后面的 `@`。
- `src/stream_ingest_r876.py:247-260` `_redact_fragments`：`scheme_userinfo=True` 时只做这一条正则 + `_USERINFO_RE`（同样排除 `? #`）。
- `src/stream_ingest_r876.py:296-318` `redact_url`：`urlsplit` 成功但 `parts.port` 抛 ValueError（端口被密码污染）→ `parts=None` → 走 318 的文本兜底。

**复现（F4，已实跑）**
```python
import stream_ingest_r876 as si
si.redact_url("rtsp://admin:p?ss@host/live")
# -> 'rtsp://admin:p?ss@host/live'   （明文全留）
si.redact_url("rtsp://admin:p#ss@host/live")
# -> 'rtsp://admin:p#ss@host/live'
si._sanitize_error("open rtsp://admin:p?ss@host/live failed")
# -> 'open rtsp://admin:p?ss@host/live failed'
```
对照：`rtsp://admin:pa/ss@host/live`、`rtsp://admin:pa ss@host/live` 都能打成 `admin:***@host`（`/` 走 `_SCHEME_USERINFO_RE`，空格被 `_USERINFO_RE` 截断后仍能匹配）；只有 `?` / `#` 两条路径漏。

**触发条件 / 影响**：调用方把含明文密码的 URL 原样传给 `redact_url`/`mask_url`/`_sanitize_error`（例如 `probe`/`grab_frames`/`pull_once` 的错误回显、`StreamSource.masked_url`、`to_dict()`、日志）而密码里含未编码 `?` 或 `#`（用户从浏览器/配置粘贴的密码常见）。URL 打码模块的承诺（docstring：「不假设输入是合法 URL」「拿不准时按敏感处理（宁可多打码）」）在这些串上失效 → 密码进入 API `error` 字段/日志/前端。`StreamSource.__repr__` 也走同一 `mask_url`，同样泄露。

**最小修法**：在 `_redact_fragments(..., scheme_userinfo=True)` 分支，先对 `scheme://...` 的 authority 段做一次「到最后一个 @ 为止」的兜底打码，不要用 `? #` 终止 secret：
```python
# 例：scheme://userinfo@host... 中 authority 先截到第一个 / 或空白
m = re.match(r"(?P<pre>[A-Za-z][A-Za-z0-9+.\-]*://)(?P<auth>[^\s/]+)", text)
# auth 里 rpartition('@')：有 @ 就把第一个 ':' 后到最后一个 '@' 前换成 ***
```
（或把 `_SCHEME_USERINFO_RE` 的 secret 改为「在 `@` 前允许 `?`/`#`」的贪婪式匹配，如 `(?P<secret>.+?)@` 并限定 authority 范围）。补测试：上述 4 条 URL 的 `redact_url` 与 `_sanitize_error` 输出都不含 `p?ss`/`p#ss`。

---

### R3-FUS-05 · P2 · BUG · `add_user_model`「原地更新」是整条替换，丢未传字段（api 型模型被降级）

**位置**：`src/bbox_fusion.py:1108-1156`
```python
1108     entry: dict[str, Any] = {k: v for k, v in extra.items() if k not in {...}}
1124     entry.update({... "kind": kind, "local": kind != "api", ...})
1150     user_models = [...]
1151     for i, existing in enumerate(user_models):
1152         if str(existing.get("name") or existing.get("id") or "") == nm:
1153             if existing.get("created_at"):
1154                 entry["created_at"] = existing["created_at"]
1155             user_models[i] = entry      # ← 整条覆盖，不合并 existing
```
docstring 写「Calling again with an existing user model name updates that entry in place」；参数默认 `kind="local_weights"`、`weights_paths=None` 等。

**复现（F5，已实跑）**
```python
cfg = {"sources": [], "user_models": [{
    "name": "m", "kind": "api", "api_key_env": "MY_KEY",
    "base_url": "http://example.invalid/v1", "model": "mv", "provider": "prov",
    "weight": 0.4, "enabled": True, "user_added": True, "weights_paths": []}], "defaults": {}}
# 写临时 fusion_sources.json，再：
bbox_fusion.add_user_model("m", weight=0.6, config_path=p)
```
```
after add_user_model('m', weight=0.6):
  kind = 'local_weights'
  api_key_env = None
  base_url = None
  model = None
  provider = None
  weight = 0.6
  label = 'm'
```
调用方只改了权重，结果 `kind` 从 api 变 `local_weights`，`api_key_env/base_url/model/provider` 全丢，`label` 也被重置为 name。

**触发条件 / 影响**：任何对已存在 user model 的「只改几个字段」调用（CLI/脚本/后续路由；公开 API 且 docstring 承诺 in place）。对 api 型条目会静默变成没有权重路径的本地模型（`available_sources` 变 False / 无法走原 provider），属配置数据丢失；server 的 `/api/settings` 路由每次都传 `kind="api"` 等字段所以该路径暂时不触发，但库函数契约本身被破坏。

**最小修法**：更新已有条目时合并而非替换——`merged = {**existing, **entry}`（保留 existing 里未在本次显式给出的字段；`user_added/created_at` 强制保留），或只覆盖调用方实际提供的参数。补测试：api 型条目只传 `weight=` 更新后 `kind/base_url/api_key_env/model/provider` 仍在，`created_at` 不变。

---

## 4. 其他观察（未计入）

1. **（F6，已复现，语义待定）`sensor_fusion.scene_model` 用类型名只作用于同名区域实例**：`scene_model={"bench": {"temperature_limit_c": 40}}` → zone `bench` 的 risk `temperature_limit_c=40.0`，但 `bench_1` / `bench_2` 仍是 70.0（`src/sensor_fusion.py:366-379`；DEFAULT_SCENE_MODEL 用的正是类型名 `fume_hood/bench/storage`）。若 `scene_model` 的约定是「按类型给默认值」（与 DEFAULT_SCENE_MODEL 同形），这是 bug：实例 zone 只查 `profiles[zone_id]`，没有回退到 `profiles[registered.zone_type]`；若约定是「zone id 精确覆盖」，则只是文档没写清。建议至少明确约定/补文档或加类型回退。
2. **twin `format_table` 最后一列多两个空格**（`src/twin.py` 的 `format_table` 行）：数据行 verdict 前多了 `"  "` 前缀且 join 又加 `"  "`，表头与数据列错 2 字符。纯展示，不影响任何数值；未计入。
3. **R2 仍存在、未重计**：`stream_ingest` 超时回调跨线程 `capture.release()`（R2 src-stream §4 观察 5）；`video_analyzer.prompt_meta` 自定义 prompt 时 path 仍写默认文件（观察 2）；`sample_frames` 小数 `start_t` 的 `expected_frames` 偏差（观察 3）；`pull_once` 固定文件名并发撞名（R2-S4-01，server 侧修复待做）。
4. 已核对 R2 修过且当前仍生效的点（不重复报）：TW-01/02（`_confirm_avoidance` + 新 `_suggest_barrier`）、TW-03/04/05、TR-01..05、BF-01..06、W3-SH-04/05（`_STRONG_VISUAL_STATUSES` 仅 confirmed；`_visual_only_risk` 不再依赖 `not sensors`）。
