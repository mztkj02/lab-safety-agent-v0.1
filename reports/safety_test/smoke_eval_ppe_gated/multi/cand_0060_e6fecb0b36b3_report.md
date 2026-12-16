# 安全分析报告：cand_0060_e6fecb0b36b3

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\gloves\cand_0060_e6fecb0b36b3.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:20:44
- 处理耗时：61065 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：confirmed 1
- 等级分布：medium 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0060_e6fecb0b36b3.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：左侧操作电脑者戴蓝色手套，穿蓝色实验服，未见护目镜。；中部站立操作仪器者戴蓝色手套，穿蓝色实验服，未见护目镜。；右前方坐着操作电脑者戴蓝色手套，穿蓝色实验服，未见护目镜。；后方站立操作仪器者戴蓝色手套，穿蓝色实验服，未见护目镜。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-PPE_MISSING']；案例 无
- 规则 ID：FOCUSED-DS-PPE_MISSING

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 6 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 冰箱 | 其他仪器 | 0.99 | 右侧靠墙处 | cand_0060_e6fecb0b36b3.jpg | 白色设备，门上有把手 |
| 电脑 | 其他仪器 | 0.99 | 左侧靠墙处 | cand_0060_e6fecb0b36b3.jpg | 黑色显示器和主机 |
| 笔记本电脑 | 其他仪器 | 0.99 | 右侧桌面上 | cand_0060_e6fecb0b36b3.jpg | 银色设备，打开着 |
| 自动生化分析仪 | 其他仪器 | 0.99 | 左侧靠墙处 | cand_0060_e6fecb0b36b3.jpg | 大型白色设备，带有蓝色盖子和显示屏 |
| 酶标仪 | 其他仪器 | 0.99 | 中间偏左 | cand_0060_e6fecb0b36b3.jpg | 带透明盖子的白色设备，前面有操作面板 |
| 离心机 | 混合与分离 | 0.99 | 右侧靠墙处 | cand_0060_e6fecb0b36b3.jpg | 白色设备，顶部有透明盖子 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.71｜来源帧：cand_0060_e6fecb0b36b3.jpg
- **Empty**｜置信度 0.42｜来源帧：cand_0060_e6fecb0b36b3.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（32186 ms）：2 次 VLM 获取结构化事实，规则候选 0 个，工具调用 0 次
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
      "frame": "cand_0060_e6fecb0b36b3.jpg",
      "facts": {
        "items": [
          {
            "name": "自动生化分析仪",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧靠墙处",
            "evidence": "大型白色设备，带有蓝色盖子和显示屏",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_165bfa60c5bb275b",
            "id": "inst_165bfa60c5bb275b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "大型白色设备，带有蓝色盖子和显示屏",
            "inference": ""
          },
          {
            "name": "酶标仪",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏左",
            "evidence": "带透明盖子的白色设备，前面有操作面板",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_eb2dde6a1cbf560a",
            "id": "inst_eb2dde6a1cbf560a",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "带透明盖子的白色设备，前面有操作面板",
            "inference": ""
          },
          {
            "name": "离心机",
            "category": "混合与分离",
            "confidence": 0.99,
            "location": "右侧靠墙处",
            "evidence": "白色设备，顶部有透明盖子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_5e4c6a6ff425c2c8",
            "id": "inst_5e4c6a6ff425c2c8",
            "class_id": "",
            "kind": "混合与分离",
            "bbox": [],
            "observation": "白色设备，顶部有透明盖子",
            "inference": ""
          },
          {
            "name": "冰箱",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右侧靠墙处",
            "evidence": "白色设备，门上有把手",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_a36ab93cd50451bd",
            "id": "inst_a36ab93cd50451bd",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色设备，门上有把手",
            "inference": ""
          },
          {
            "name": "电脑",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧靠墙处",
            "evidence": "黑色显示器和主机",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_920e72d3d46eae49",
            "id": "inst_920e72d3d46eae49",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色显示器和主机",
            "inference": ""
          },
          {
            "name": "笔记本电脑",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右侧桌面上",
            "evidence": "银色设备，打开着",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_f6095dda4d88433b",
            "id": "inst_f6095dda4d88433b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "银色设备，打开着",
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
        "ppe_checks": [
          {
            "person_id": 1,
            "location": "左前方",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 1.0,
            "task_type": "data_recording",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": 2,
            "location": "中间偏右",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "chemical_handling": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": 3,
            "location": "右侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "chemical_handling": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "cand_0060_e6fecb0b36b3.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0060_e6fecb0b36b3.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
