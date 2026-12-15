# 安全分析报告：synth_flammable_near_heat_02

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 01:33:18
- 处理耗时：87765 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 1）
- 状态分布：confirmed 1
- 等级分布：high 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：synth_flammable_near_heat_02.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：画面中央量筒口有明火，右侧紧邻一卷白色纸巾，左侧有塑料瓶，均靠近热源。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FLAMMABLE_NEAR_HEAT']；案例 无
- 规则 ID：FOCUSED-DS-FLAMMABLE_NEAR_HEAT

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
| vessel | 其他仪器 | 0.94 | 画面(17%,50%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.91 | 画面(52%,50%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.67 | 画面(50%,60%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| vessel | 其他仪器 | 0.57 | 画面(33%,73%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.43｜来源帧：synth_flammable_near_heat_02.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（57388 ms）：2 次 VLM 获取结构化事实，规则候选 0 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
  - 规则引擎未产生候选（可能画面正常，也可能结构化事实不足）
- **风险分析 Agent**：保留规则状态与等级 0 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
            "confidence": 0.943,
            "location": "画面(17%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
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
            "bbox": [
              16.9,
              396.7,
              289.0,
              887.3
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.906,
            "location": "画面(52%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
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
            "bbox": [
              398.3,
              465.2,
              545.9,
              821.8
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.672,
            "location": "画面(50%,60%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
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
            "bbox": [
              299.7,
              627.8,
              614.3,
              900.6
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.568,
            "location": "画面(33%,73%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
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
            "bbox": [
              216.6,
              860.8,
              377.4,
              1011.5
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
            "source": "vlm",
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
            "bbox": [
              50.0,
              300.0,
              200.0,
              400.0
            ],
            "observation": "透明瓶子内有白色液体残留",
            "inference": ""
          },
          {
            "name": "玻璃盖",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "透明的圆形盖子",
            "source": "vlm",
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
            "bbox": [
              250.0,
              350.0,
              280.0,
              380.0
            ],
            "observation": "透明的圆形盖子",
            "inference": ""
          },
          {
            "name": "玻璃量筒",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "有刻度的圆柱形容器内有黄色液体",
            "source": "vlm",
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
            "bbox": [
              300.0,
              150.0,
              370.0,
              300.0
            ],
            "observation": "有刻度的圆柱形容器内有黄色液体",
            "inference": ""
          },
          {
            "name": "玻璃托盘",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "圆形玻璃盘子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              320.0,
              220.0,
              420.0,
              270.0
            ],
            "bbox_norm_xyxy": [
              0.3528114663726571,
              0.171875,
              0.46306504961411243,
              0.2109375
            ],
            "instance_id": "inst_4ff0ff10815614a5",
            "id": "inst_4ff0ff10815614a5",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              320.0,
              220.0,
              420.0,
              270.0
            ],
            "observation": "圆形玻璃盘子",
            "inference": ""
          },
          {
            "name": "卫生纸卷",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右上角",
            "evidence": "白色卷状物",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              50.0,
              500.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.0390625,
              0.5512679162072768,
              0.1953125
            ],
            "instance_id": "inst_69e514d22018add9",
            "id": "inst_69e514d22018add9",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              450.0,
              50.0,
              500.0,
              250.0
            ],
            "observation": "白色卷状物",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [],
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "synth_flammable_near_heat_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_02.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
