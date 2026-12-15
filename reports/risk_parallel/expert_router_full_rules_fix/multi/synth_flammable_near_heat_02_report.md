# 安全分析报告：synth_flammable_near_heat_02

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 10:53:53
- 处理耗时：51979 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：6（其中高风险 0）
- 状态分布：rejected 3，uncertain 3
- 等级分布：uncertain 6
- 需人工优先复核：3 条
- Agent 意见分歧：3 处

## 风险明细

### 1. flammable_near_heat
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

### 2. reagent_management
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

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左下角 / unknown
- 时间维度：单帧图像输入
- 证据：有液体线索，但边界或反光排除事实不足
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：缺少 liquid_visible/bounded/reflection_only 关键事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 4 个目标；视觉模型返回 5 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 卫生纸卷 | 其他仪器 | 0.99 | 右上角 | synth_flammable_near_heat_02.jpg | 白色卷状物 |
| 玻璃托盘 | 其他仪器 | 0.99 | 中间 | synth_flammable_near_heat_02.jpg | 圆形玻璃盘子 |
| 玻璃瓶 | 其他仪器 | 0.99 | 左下角 | synth_flammable_near_heat_02.jpg | 透明瓶子内有白色液体残留 |
| 玻璃盖 | 其他仪器 | 0.99 | 左下角 | synth_flammable_near_heat_02.jpg | 透明的圆形盖子 |
| 玻璃量筒 | 其他仪器 | 0.99 | 中间 | synth_flammable_near_heat_02.jpg | 有刻度的圆柱形容器内有黄色液体 |
| vessel | 其他仪器 | 0.96 | 画面(17%,50%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.83 | 画面(52%,51%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.79 | 画面(51%,60%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.75 | 画面(33%,73%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.43｜来源帧：synth_flammable_near_heat_02.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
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
- **场景感知 Agent**（40731 ms）：6 次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：ppe、flammable、spill
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 3 个，驳回误报 3 个，与风险分析 Agent 存在 3 处分歧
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
            "name": "热源",
            "category": "heat_source",
            "confidence": 0.9,
            "location": "画面(17%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              17.0,
              396.5,
              288.0,
              887.9
            ],
            "bbox_norm_xyxy": [
              0.018743109151047408,
              0.309765625,
              0.3175303197353914,
              0.6936718749999999
            ],
            "instance_id": "inst_c007ce3f7001d83c",
            "id": "inst_c007ce3f7001d83c",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "material": "未知",
            "validation_error": "missing_confidence"
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.827,
            "location": "画面(52%,51%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              398.6,
              471.0,
              545.2,
              822.7
            ],
            "bbox_norm_xyxy": [
              0.43947078280044105,
              0.36796875,
              0.6011025358324146,
              0.6427343750000001
            ],
            "instance_id": "inst_f29ab2638fc90507",
            "id": "inst_f29ab2638fc90507",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              398.6,
              471.0,
              545.2,
              822.7
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.787,
            "location": "画面(51%,60%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              302.8,
              634.8,
              615.0,
              899.5
            ],
            "bbox_norm_xyxy": [
              0.3338478500551268,
              0.4959375,
              0.6780595369349504,
              0.702734375
            ],
            "instance_id": "inst_c1c4a3bf0664f042",
            "id": "inst_c1c4a3bf0664f042",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              302.8,
              634.8,
              615.0,
              899.5
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.753,
            "location": "画面(33%,73%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              218.3,
              859.9,
              378.4,
              1011.3
            ],
            "bbox_norm_xyxy": [
              0.24068357221609704,
              0.671796875,
              0.417199558985667,
              0.790078125
            ],
            "instance_id": "inst_4433fa0d527fbed2",
            "id": "inst_4433fa0d527fbed2",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              218.3,
              859.9,
              378.4,
              1011.3
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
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
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明瓶子内有白色液体残留",
            "inference": ""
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
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明的圆形盖子",
            "inference": ""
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
              300.0,
              150.0,
              370.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.1171875,
              0.4079382579933848,
              0.234375
            ],
            "instance_id": "inst_df11fbcd5497f5c3",
            "id": "inst_df11fbcd5497f5c3",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明的圆形盖子",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "玻璃托盘",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "圆形玻璃盘子",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              320.0,
              220.0,
              420.0,
              320.0
            ],
            "bbox_norm_xyxy": [
              0.3528114663726571,
              0.171875,
              0.46306504961411243,
              0.25
            ],
            "instance_id": "inst_5b7086be78b953b5",
            "id": "inst_5b7086be78b953b5",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "圆形玻璃盘子",
            "inference": ""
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
              50.0,
              500.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.0390625,
              0.5512679162072768,
              0.15625
            ],
            "instance_id": "inst_374540934f4312b8",
            "id": "inst_374540934f4312b8",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色卷状物",
            "inference": "",
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_df11fbcd5497f5c3",
            "right_id": "inst_5b7086be78b953b5",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_df11fbcd5497f5c3",
            "right_id": "inst_df11fbcd5497f5c3",
            "distance_cm": null,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 1.0
          },
          {
            "left_id": "inst_374540934f4312b8",
            "right_id": "inst_374540934f4312b8",
            "distance_cm": null,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 1.0
          },
          {
            "left_id": "inst_c007ce3f7001d83c",
            "right_id": "inst_25fc5327b02796b0",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "inst_c007ce3f7001d83c",
            "right_id": "inst_5b7086be78b953b5",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 1.0
          }
        ],
        "spills": [
          {
            "id": "spill_1",
            "kind": "液体泄漏",
            "location": "左下角",
            "confidence": 1.0,
            "liquid_visible": true,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": true,
            "in_walkway": false,
            "maintenance": false,
            "isolated": false,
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
            "kind": "beaker with fire",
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
            "kind": "roll of paper towels",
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
        "scene_description": "实验室台面上有一个装有白色液体残渣的玻璃瓶、一个带有刻度的玻璃量筒中有黄色液体、一个燃烧着的蜡烛放在玻璃托盘上，旁边有一卷卫生纸。",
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
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "热源",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "玻璃瓶",
                "kind": "其他仪器"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 0.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": true,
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
                    "name": "热源",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "玻璃瓶",
                    "kind": "其他仪器"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 0.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": true,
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
                "kind": "beaker with fire",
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
                    "kind": "beaker with fire",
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
                "kind": "roll of paper towels",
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
                    "kind": "roll of paper towels",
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
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "有液体线索，但边界或反光排除事实不足",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "液体泄漏",
                "location": "左下角",
                "confidence": 1.0,
                "liquid_visible": true,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": true,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "左下角",
          "uncertainty": "缺少 liquid_visible/bounded/reflection_only 关键事实",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "spill_1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "有液体线索，但边界或反光排除事实不足",
              "location": "左下角",
              "uncertainty": "缺少 liquid_visible/bounded/reflection_only 关键事实",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "spill_1",
                    "kind": "液体泄漏",
                    "location": "左下角",
                    "confidence": 1.0,
                    "liquid_visible": true,
                    "bounded": false,
                    "reflection_only": false,
                    "contained": false,
                    "leaking": true,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolated": false,
                    "warning_sign": false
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
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
