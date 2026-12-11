# 视觉不可见风险融合模块设计

## 1. 目标与边界

本模块把视觉事件、传感器事件、区域场景配置和确定性规则放在一起，推断镜头未必能直接看到的危险，例如气体报警、设备过热和温度快速上升。

当前交付是**可独立调用的骨架**：只创建 [sensor_fusion.py](../src/sensor_fusion.py) 和对应测试，没有修改现有核心流程。模块不读取摄像头、不调用 VLM、不自动连接 MQTT、不安装或下载依赖。

核心安全约束：

1. **传感器高危报警不能被 VLM 降级。** 视觉正常、视觉缺失或视觉证据弱，都不能把传感器报警的 `severity=high` 改成低风险。
2. **证据不足保持 `status=uncertain`。** 高危传感器报警单独出现时，仍保留 `severity=high`，但状态是 `uncertain`，提示现场复核。
3. **观测与推断分离。** 原始事件进入 `observed_facts`；规则生成的判断进入 `inferred_risks`。
4. **时间或区域不匹配就不互证。** 事件仍保留为观测事实，但不能成为另一事件的融合证据。
5. **没有证据不等于安全。** 无传感器时，视觉推断明确标记为不确定，并列出缺失证据。

## 2. 接口

### 2.1 `SensorEvent`

```python
from sensor_fusion import SensorEvent

event = SensorEvent(
    sensor_id="gas-1",
    type="gas_detector",
    value="alarm",
    unit="status",
    timestamp="2026-12-11T06:00:00Z",
    zone="fume_hood",
    severity="high",
    source="mqtt:lab/fume_hood/gas-1",
    quality=0.95,
)
```

| 字段 | 含义 | 约束 |
|---|---|---|
| `sensor_id` | 传感器逻辑 ID | 非空；同 ID 用于温度时序聚合 |
| `type` | 传感器类型 | 非空；内置气体、温度别名归一化 |
| `value` | 读数或报警状态 | 保留标量、布尔值或字符串 |
| `unit` | 单位 | 温度支持 `°C/℃/C`、`K`、`°F/℉/F` |
| `timestamp` | 事件发生时间 | 带时区 ISO 8601、`datetime` 或 Unix 秒；构造后统一为 UTC ISO 8601 |
| `zone` | 区域 ID | 非空；`unknown` 不参与跨事件关联 |
| `severity` | 报警等级 | `low/medium/high/uncertain` |
| `source` | 来源 | 默认 `sensor`，MQTT 解码默认 `mqtt:<topic>` |
| `quality` | 数据质量 | `[0, 1]`；低于 `0.7` 不能确认融合风险 |

`SensorEvent.from_dict()` 忽略额外字段，缺少必填字段或时间/质量不合法时拒绝。`to_dict()` 返回稳定 schema。

### 2.2 `fuse_events()`

```python
from sensor_fusion import fuse_events

result = fuse_events(
    visual_events=[
        {
            "event_id": "v-1",
            "type": "visual_anomaly",
            "value": "可见白色雾气",
            "timestamp": "2026-12-11T06:00:05Z",
            "zone": "fume_hood",
            "severity": "high",
            "source": "vlm",
            "quality": 0.9,
            "status": "confirmed",
        }
    ],
    sensor_events=[event],
    time_window_seconds=30,
    scene_model={
        "fume_hood": {
            "temperature_limit_c": 60.0,
            "gas_monitoring_expected": True,
        }
    },
)
```

视觉事件接受 dict 或带 `to_dict()` 的对象。现有 `RiskFinding` 可直接读入，`location` 映射为 `zone`、`confidence` 映射为 `quality`；但现有核心类型没有 `timestamp`，实际接入时需由调用方附加帧时间，否则该视觉事件不参与时间关联。

关联条件：

- 区域归一化后完全相同，且都不是 `unknown`；
- 两个时间均可解析；
- 绝对时间差 `<= time_window_seconds`，默认 30 秒；
- 视觉事件不能是 `normal/safe/无异常` 或 `status=rejected`；
- 气体规则接受气体、泄漏、烟雾、雾气等视觉线索；温度规则接受热源、加热、过热、冒烟等线索；
- 通用 `visual_anomaly` 可作为现场异常线索，但它只增加佐证，不覆盖传感器报警。

### 2.3 返回结构

```python
{
    "observed_facts": [...],       # 归一化后的视觉/传感器事件
    "inferred_risks": [...],       # 规则判断，含 rule_id/status/severity/evidence_ids
    "confidence": 0.9,             # 所有风险置信度的最大值；无风险为 0.0
    "missing_evidence": [...],     # 去重后的缺失证据
    "recommended_check": [...],    # 去重后的现场检查/处置建议
}
```

单条推断风险包含：

- `rule_id`、`risk_type`、`zone`；
- `severity` 与 `status` 分开表达；
- `confidence`；
- `evidence_ids`，回指 `observed_facts.event_id`；
- `missing_evidence`、`recommended_check`；
- 规则附加信息，如 `time_delta_seconds`、`observed_temperature_c`、`time_series`。

置信度口径：多源证据取参与证据的最低质量，不因“多模型一致”而拔高；`status=uncertain` 的置信度封顶 `0.49`。高危报警的紧急程度由 `severity=high` 表达，不靠置信度隐藏。

## 3. 场景模型

`scene_model` 是 `zone -> profile` 的映射：

```python
{
    "fume_hood": {"temperature_limit_c": 60.0, "gas_monitoring_expected": True},
    "bench": {"temperature_limit_c": 70.0, "gas_monitoring_expected": False},
    "storage": {"temperature_limit_c": 35.0, "gas_monitoring_expected": True},
}
```

自定义配置与内置配置按区域合并；未配置区域使用 60°C 默认温度阈值，且不默认要求气体监测。`gas_monitoring_expected=True` 时，如果该区域有视觉事件却没有气体传感器事件，会进入 `missing_evidence`，不会自动判定安全。

这些阈值只是骨架默认值，不是现场安全标准。正式使用必须由实验室安全员按设备、物料和 SDS 配置。

## 4. 规则示例

| 规则 ID | 触发条件 | 输出 |
|---|---|---|
| `HF-GAS-001` | 气体类型事件为高危报警，或 `value` 为 `alarm/triggered/报警/超限` 等 | `gas_exposure`，`severity=high`；同区同时窗有强视觉异常才 `confirmed`，否则 `uncertain` |
| `HF-TEMP-001` | 温度达到区域阈值，或温度传感器高危报警 | `overheating`，`severity=high`；同区同时窗有已确认工作热源才 `confirmed` |
| `HF-TEMP-TREND-001` | 同传感器、同区域过去 30 秒内温升速率 `>= 5°C/min`，且当前温度达到阈值的 80% | `temperature_rising`，`severity=medium`，保持 `uncertain` |
| `HF-SENSOR-HIGH-001` | 其他类型传感器高危报警 | `sensor_high_alarm`，`severity=high`，保持 `uncertain`，要求人工确认报警含义 |
| `HF-VISUAL-ONLY-001` | 完全没有传感器事件，但存在视觉异常 | `visual_inferred_risk`，保持 `uncertain`，缺失传感器证据 |

示例：气体报警 + 视觉异常

```text
gas-1  gas_detector alarm  high  fume_hood  06:00:00Z
v-1    visual_anomaly 白雾   high  fume_hood  06:00:05Z
→ HF-GAS-001 / gas_exposure / high / confirmed / confidence=0.90
```

示例：气体报警 + 视觉正常

```text
gas-1  gas_detector alarm  high  fume_hood  06:00:00Z
v-1    normal         无异常  high  fume_hood  06:00:05Z
→ HF-GAS-001 / gas_exposure / high / uncertain
  missing_evidence: 同区域同时间窗内缺少视觉异常佐证
```

示例：温度 + 工作热源

```text
temp-1  temperature 85°C  medium  bench  06:00:00Z
v-heat  heat_source 酒精灯正在燃烧/active=true  bench  06:00:04Z
→ HF-TEMP-001 / overheating / high / confirmed
```

## 5. MQTT 适配器

`MQTTAdapter` 只在显式调用 `availability()` 或 `connect()` 时导入可选包 `paho.mqtt.client`。构造适配器不会导入 paho、不会连接 broker、不会启动循环、不会订阅、不会下载。

```python
from sensor_fusion import MQTTAdapter

adapter = MQTTAdapter()
status = adapter.availability()
if status["available"]:
    # 只有调用方明确决定后才连接；骨架不自动订阅或启动 loop。
    adapter.connect("broker.example", port=1883)

event = MQTTAdapter.decode_message(
    "lab/fume_hood/gas-1",
    b'{"sensor_id":"gas-1","type":"gas_detector","value":"alarm",'
    b'"unit":"status","timestamp":"2026-12-11T06:00:00Z",'
    b'"zone":"fume_hood","severity":"high","quality":0.95}',
)
```

缺少 paho 时返回：

```python
{"available": False, "status": "unavailable", "reason": "缺少可选依赖 paho-mqtt"}
```

本交付没有把 `paho-mqtt` 加入运行依赖。`decode_message()` 可独立使用，不要求 paho 已安装。

## 6. 测试与证据

测试文件：[test_sensor_fusion.py](../tests/test_sensor_fusion.py)。全部使用 fake events，不调用模型、不连接 broker。

```bash
.venv/Scripts/python.exe -m pytest tests/test_sensor_fusion.py -q
```

结果：**17 passed**。追加仓库自检后，`tests/test_sensor_fusion.py tests/test_repo_sanity.py` 合计 **26 passed in 0.17s**。

覆盖场景：

- 气体报警 + 同区同时窗视觉异常；
- 视觉缺失或视觉正常时，高危气体报警仍为 `high + uncertain`；
- 其他类型高危报警同样不被视觉降级；
- 温度报警单位无效时保持 `high + uncertain`；
- 低质量视觉线索不能确认高风险；
- 温度 + 已确认工作热源；
- 无传感器时仅视觉推断，保持不确定；
- 时间不匹配、区域不匹配不互证；
- 温度时间序列快速上升；
- MQTT 懒加载缺依赖返回 `unavailable`；
- MQTT JSON 解码与缺失字段拒绝。

## 7. 后续接入建议

1. **事件入口**：在现有监控边界增加显式事件队列；MQTT 回调只做 `decode_message()` 入队，融合器按窗口消费。不要在主分析流程里自动连接 broker。
2. **时间与区域**：时间尽量由采集端生成并带时区；建立区域注册表，把相机帧、传感器 topic 和房间/通风橱/实验台映射到同一 `zone`。
3. **传感器校准**：为每类设备补校准时间、故障状态、量程、报警阈值和 `quality` 计算方式；不要把设备在线等同于读数可靠。
4. **规则配置化**：把气体种类、浓度阈值、温升速率和处置建议移到配置/知识库，由安全员审核；当前骨架只用报警状态和少量默认阈值。
5. **有状态融合**：下一步增加报警生命周期、去重、持续时长、确认/复位和冷却期，避免同一物理报警在滑窗中重复推送。
6. **审计与人工复核**：保留 `evidence_ids`、原始 payload 和规则版本；任何 `uncertain` 高风险都进入人工复核队列。
7. **核心接线**：在调度层把融合结果与现有 `RiskFinding` 并列展示；不要用 VLM 的“未见异常”覆盖传感器高危报警。

## 8. 已知限制

- 未连接真实 MQTT broker，未验证 TLS、认证、重连、QoS 和订阅回调。
- 未做传感器校准、误报率评估或真实告警回放；阈值仅为骨架默认值。
- 温度时序只做同传感器短窗趋势，没有跨传感器空间插值或设备热模型。
- 没有报警确认/复位状态机，重复事件可能生成重复风险条目。
- 现有 `RiskFinding` 没有时间戳字段，接入时需补充帧时间，不能猜测。
- 视觉“强线索”目前由质量、状态和关键词共同定义，正式使用前应结合项目现有结构化视觉事实规则收紧确认条件。
