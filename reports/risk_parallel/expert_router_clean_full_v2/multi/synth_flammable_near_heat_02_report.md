# 安全分析报告：synth_flammable_near_heat_02

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 21:14:46
- 处理耗时：71704 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：7（其中高风险 1）
- 状态分布：confirmed 1，rejected 4，uncertain 2
- 等级分布：high 1，uncertain 6
- 需人工优先复核：4 条
- Agent 意见分歧：4 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：右上角 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的玻璃量筒与已确认易燃/可燃物卫生纸卷相距 15 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左下角 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：未确认该物品为易燃/可燃物；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左下角 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：与易燃近热风险合并复核，标签问题不单独升级为 reagent positive；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 4 个目标；视觉模型返回 5 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 卫生纸卷 | 其他仪器 | 0.99 | 右上角 | synth_flammable_near_heat_02.jpg | 白色卷状物 |
| 玻璃瓶 | 其他仪器 | 0.99 | 左下角 | synth_flammable_near_heat_02.jpg | 透明瓶子内有白色液体残留 |
| 玻璃盖 | 其他仪器 | 0.99 | 左下角 | synth_flammable_near_heat_02.jpg | 透明的圆形盖子 |
| 玻璃碟 | 其他仪器 | 0.99 | 中间 | synth_flammable_near_heat_02.jpg | 浅盘状玻璃器皿 |
| 玻璃量筒 | 其他仪器 | 0.99 | 中间 | synth_flammable_near_heat_02.jpg | 有刻度的圆柱形容器内装有黄色液体并有火焰 |
| vessel | 其他仪器 | 0.94 | 画面(17%,50%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.91 | 画面(52%,50%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.67 | 画面(50%,60%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.57 | 画面(33%,73%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.43｜来源帧：synth_flammable_near_heat_02.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（63219 ms）：6 次 VLM 获取结构化事实，规则候选 7 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：ppe、flammable、spill
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 7 个
- **证据复核 Agent**（1 ms）：确认 1 个，不确定 2 个，驳回误报 4 个，与风险分析 Agent 存在 4 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

## 运行配置

```json
{
  "ablation": {
    "use_rules": true,
    "use_memory": true,
    "use_review_agent": true,
    "use_agent_tools": true,
    "use_risk_rules": true
  },
  "max_video_frames": 4,
  "model": "glm-4v-flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_flammable_near_heat_02.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "画面(17%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              16.9,
              396.7,
              289.0,
              887.3
            ],
            "bbox_norm_xyxy": [
              0.018632855567805952,
              0.309921875,
              0.31863285556780596,
              0.6932031249999999
            ],
            "instance_id": "inst_80078354d7babf49",
            "id": "inst_80078354d7babf49",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "画面(52%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              398.3,
              465.2,
              545.9,
              821.8
            ],
            "bbox_norm_xyxy": [
              0.43914002205071667,
              0.36343749999999997,
              0.6018743109151047,
              0.6420312499999999
            ],
            "instance_id": "inst_af193460e2db0776",
            "id": "inst_af193460e2db0776",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "画面(50%,60%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              299.7,
              627.8,
              614.3,
              900.6
            ],
            "bbox_norm_xyxy": [
              0.33042998897464165,
              0.49046874999999995,
              0.6772877618522601,
              0.70359375
            ],
            "instance_id": "inst_1e8dabb08cecd337",
            "id": "inst_1e8dabb08cecd337",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "画面(33%,73%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              216.6,
              860.8,
              377.4,
              1011.5
            ],
            "bbox_norm_xyxy": [
              0.23880926130099228,
              0.6725,
              0.4160970231532525,
              0.790234375
            ],
            "instance_id": "inst_cb57458cf364f00b",
            "id": "inst_cb57458cf364f00b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "玻璃瓶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "透明瓶子内有白色液体残留",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              300.0,
              200.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.234375,
              0.2205071664829107,
              0.3125
            ],
            "instance_id": "inst_25fc5327b02796b0",
            "id": "inst_25fc5327b02796b0",
            "class_id": "",
            "kind": "玻璃瓶",
            "bbox": [],
            "observation": "透明瓶子内有白色液体残留",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "玻璃盖",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "透明的圆形盖子",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              350.0,
              280.0,
              380.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.2734375,
              0.308710033076075,
              0.296875
            ],
            "instance_id": "inst_dac620b4df972c21",
            "id": "inst_dac620b4df972c21",
            "class_id": "",
            "kind": "玻璃盖",
            "bbox": [],
            "observation": "透明的圆形盖子",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "玻璃量筒",
            "category": "heat_source",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "有刻度的圆柱形容器内装有黄色液体并有火焰",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              150.0,
              370.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.1171875,
              0.4079382579933848,
              0.1953125
            ],
            "instance_id": "inst_fbcf224797b3f4d0",
            "id": "inst_fbcf224797b3f4d0",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "有刻度的圆柱形容器内装有黄色液体并有火焰",
            "inference": "",
            "validation_error": "missing_confidence",
            "active": true,
            "hazard_class": "flammable",
            "material": "yellow liquid"
          },
          {
            "name": "玻璃碟",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "浅盘状玻璃器皿",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              320.0,
              220.0,
              360.0,
              260.0
            ],
            "bbox_norm_xyxy": [
              0.3528114663726571,
              0.171875,
              0.39691289966923926,
              0.203125
            ],
            "instance_id": "inst_54312d5e05649ea7",
            "id": "inst_54312d5e05649ea7",
            "class_id": "",
            "kind": "玻璃碟",
            "bbox": [],
            "observation": "浅盘状玻璃器皿",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "卫生纸卷",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右上角",
            "evidence": "白色卷状物",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              100.0,
              500.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.078125,
              0.5512679162072768,
              0.15625
            ],
            "instance_id": "inst_396cd7c7dbc6d59f",
            "id": "inst_396cd7c7dbc6d59f",
            "class_id": "",
            "kind": "卫生纸卷",
            "bbox": [],
            "observation": "白色卷状物",
            "inference": "",
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_fbcf224797b3f4d0",
            "right_id": "inst_54312d5e05649ea7",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_fbcf224797b3f4d0",
            "right_id": "inst_25fc5327b02796b0",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.9
          },
          {
            "left_id": "inst_fbcf224797b3f4d0",
            "right_id": "inst_396cd7c7dbc6d59f",
            "distance_cm": 15,
            "distance_verified": true,
            "same_surface": true,
            "protective Barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.8
          }
        ],
        "spills": [
          {
            "id": "inst_25fc5327b02796b0",
            "kind": "glass_bottle",
            "location": "左下角",
            "confidence": 0.9,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": true,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": true,
            "warning_sign": false
          }
        ],
        "obstructions": [
          {
            "id": "1",
            "kind": "bottle",
            "location": "left side of the image",
            "confidence": 1.0,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "candle",
            "location": "center of the image",
            "confidence": 1.0,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "3",
            "kind": "paper roll",
            "location": "right side of the image",
            "confidence": 1.0,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          }
        ],
        "inventory": [
          {
            "item_id": "item_001",
            "name": "乙醇",
            "aliases": [
              "酒精",
              "ethanol"
            ],
            "hazard_class": "flammable",
            "state": "liquid",
            "container": "棕色玻璃瓶",
            "storage": "试剂柜A-1",
            "hazard": "易燃，闪点约 13 ℃，易挥发",
            "risk_types": [
              "flammable_near_heat"
            ],
            "annotated_by": "示例数据",
            "annotated_at": "2026-11-29 15:52:00",
            "notes": "常配 75% 消毒液；废液单独收集",
            "times_updated": 1
          },
          {
            "item_id": "item_002",
            "name": "丙酮",
            "aliases": [
              "acetone"
            ],
            "hazard_class": "flammable",
            "state": "liquid",
            "container": "棕色玻璃瓶",
            "storage": "试剂柜A-1",
            "hazard": "极易燃，闪点约 -20 ℃，久置可能生成过氧化物",
            "risk_types": [
              "flammable_near_heat"
            ],
            "annotated_by": "示例数据",
            "annotated_at": "2026-11-29 15:52:00",
            "notes": "与氧化剂严禁同柜",
            "times_updated": 1
          },
          {
            "item_id": "item_003",
            "name": "高锰酸钾",
            "aliases": [
              "potassium permanganate"
            ],
            "hazard_class": "oxidizer",
            "state": "solid",
            "container": "广口塑料瓶",
            "storage": "试剂柜B-2",
            "hazard": "强氧化剂，与有机物/还原剂接触可自燃",
            "risk_types": [
              "reagent_management"
            ],
            "annotated_by": "示例数据",
            "annotated_at": "2026-11-29 15:52:00",
            "notes": "溶液现配现用",
            "times_updated": 1
          },
          {
            "item_id": "item_004",
            "name": "盐酸",
            "aliases": [
              "hydrochloric acid",
              "HCl"
            ],
            "hazard_class": "acid",
            "state": "liquid",
            "container": "耐酸塑料瓶",
            "storage": "试剂柜B-1",
            "hazard": "强酸，挥发刺激；与氰化物/硫化物接触释放剧毒气体",
            "risk_types": [
              "reagent_management"
            ],
            "annotated_by": "示例数据",
            "annotated_at": "2026-11-29 15:52:00",
            "notes": "稀释时酸入水，不可反向",
            "times_updated": 1
          },
          {
            "item_id": "item_005",
            "name": "甘油",
            "aliases": [
              "丙三醇",
              "glycerol",
              "glycerin"
            ],
            "hazard_class": "organic",
            "state": "liquid",
            "container": "塑料瓶",
            "storage": "试剂柜C",
            "hazard": "可燃有机物，与高锰酸钾接触会自燃",
            "risk_types": [
              "flammable_near_heat"
            ],
            "annotated_by": "示例数据",
            "annotated_at": "2026-11-29 15:52:00",
            "notes": "",
            "times_updated": 1
          }
        ],
        "chemical_equalities": [],
        "ppe_checks": [],
        "reagent_checks": [
          {
            "item_id": "inst_25fc5327b02796b0",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验室台面",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "实验室台面上有一个带有白色液体残液的透明瓶子、一个带黄色液体的玻璃量筒和一个点燃的蜡烛。",
        "reagent_rechecked": false,
        "source_image": "synth_flammable_near_heat_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_02.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "工作中的玻璃量筒与已确认易燃/可燃物卫生纸卷相距 15 cm，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "玻璃量筒",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "卫生纸卷",
                "kind": "卫生纸卷"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 15.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": true,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "structured_fact",
              "value": {
                "name": "卫生纸卷",
                "hazard_class": "combustible",
                "source": "structured_fact",
                "verified": true
              }
            }
          ],
          "location": "右上角",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [
            450.0,
            100.0,
            500.0,
            200.0
          ],
          "instance_id": "inst_396cd7c7dbc6d59f",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "confirmed",
              "severity": "high",
              "confidence": 0.8,
              "evidence": "工作中的玻璃量筒与已确认易燃/可燃物卫生纸卷相距 15 cm，同台面且无有效防火隔挡",
              "location": "右上角",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃量筒",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "卫生纸卷",
                    "kind": "卫生纸卷"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 15.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": true,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "structured_fact",
                  "value": {
                    "name": "卫生纸卷",
                    "hazard_class": "combustible",
                    "source": "structured_fact",
                    "verified": true
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "confirmed",
              "reason": "通过阈值复核",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "复核未改变规则结论，调度保留确定性规则状态与等级"
          }
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "玻璃量筒",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "玻璃瓶",
                "kind": "玻璃瓶"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 10.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": true,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "structured_fact",
              "value": {
                "name": "玻璃瓶",
                "hazard_class": "",
                "source": "structured_fact",
                "verified": true
              }
            }
          ],
          "location": "左下角",
          "uncertainty": "未确认该物品为易燃/可燃物",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [
            50.0,
            300.0,
            200.0,
            400.0
          ],
          "instance_id": "inst_25fc5327b02796b0",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
              "location": "左下角",
              "uncertainty": "未确认该物品为易燃/可燃物",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃量筒",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃瓶",
                    "kind": "玻璃瓶"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 10.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": true,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃瓶",
                    "hazard_class": "",
                    "source": "structured_fact",
                    "verified": true
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "structured_fact",
              "value": {
                "name": "玻璃瓶",
                "location": "左下角"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "missing",
                "label_check_complete": true,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "左下角",
          "uncertainty": "与易燃近热风险合并复核，标签问题不单独升级为 reagent positive",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [
            50.0,
            300.0,
            200.0,
            400.0
          ],
          "instance_id": "inst_25fc5327b02796b0",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核",
              "location": "左下角",
              "uncertainty": "与易燃近热风险合并复核，标签问题不单独升级为 reagent positive",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃瓶",
                    "location": "左下角"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "missing",
                    "label_check_complete": true,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "2",
                "kind": "candle",
                "location": "center of the image",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "该物品明确不构成通道阻塞",
              "location": "center of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "candle",
                    "location": "center of the image",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "bottle",
                "location": "left side of the image",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "left side of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "该物品明确不构成通道阻塞",
              "location": "left side of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "bottle",
                    "location": "left side of the image",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "3",
                "kind": "paper roll",
                "location": "right side of the image",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "right side of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "3",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "该物品明确不构成通道阻塞",
              "location": "right side of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "3",
                    "kind": "paper roll",
                    "location": "right side of the image",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "液体在接液容器内且未泄漏，不构成洒漏",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "inst_25fc5327b02796b0",
                "kind": "glass_bottle",
                "location": "左下角",
                "confidence": 0.9,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": true,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": true,
                "warning_sign": false
              }
            }
          ],
          "location": "左下角",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_25fc5327b02796b0",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "液体在接液容器内且未泄漏，不构成洒漏",
              "location": "左下角",
              "uncertainty": "",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "inst_25fc5327b02796b0",
                    "kind": "glass_bottle",
                    "location": "左下角",
                    "confidence": 0.9,
                    "liquid_visible": true,
                    "bounded": true,
                    "reflection_only": false,
                    "contained": true,
                    "leaking": false,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolated": true,
                    "warning_sign": false
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_02.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
