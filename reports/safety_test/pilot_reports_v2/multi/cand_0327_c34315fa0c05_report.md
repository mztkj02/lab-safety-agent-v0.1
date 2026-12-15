# 安全分析报告：cand_0327_c34315fa0c05

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\first_aid_kit\cand_0327_c34315fa0c05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 02:28:07
- 处理耗时：45293 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：confirmed 1
- 等级分布：medium 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. packaging_damage
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0327_c34315fa0c05.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：包装左下角及左侧边缘有明显撕裂、缺损和起皱，纸袋封口/屏障完整性受损，可能破坏无菌屏障。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-PACKAGING_DAMAGE']；案例 无
- 规则 ID：FOCUSED-DS-PACKAGING_DAMAGE

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 1 项物品；OCR 完成，读取 6 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 纱布 | 其他仪器 | 0.99 | 中心 | cand_0327_c34315fa0c05.jpg | 包装上有红色文字和标志 |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（13920 ms）：5 次 VLM 获取结构化事实，规则候选 0 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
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
      "frame": "cand_0327_c34315fa0c05.jpg",
      "facts": {
        "items": [
          {
            "name": "纱布",
            "category": "heat_source",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "包装上有红色文字和标志",
            "source": "label",
            "label_text": "Hospital Plain Gauze Sterilized 3 x 3 Distributed by The American White Cross Labs., Inc.",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              50.0,
              150.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.052083333333333336,
              0.078125,
              0.15625,
              0.234375
            ],
            "instance_id": "inst_4ebe519eb92e99a0",
            "id": "inst_4ebe519eb92e99a0",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "包装上有红色文字和标志",
            "inference": "",
            "active": false,
            "hazard_class": "flammable",
            "identity_source": "label",
            "material": "gauze",
            "near_heat": false,
            "touching": [],
            "validation_error": "missing_confidence"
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
        "reagent_checks": [
          {
            "item_id": "inst_4ebe519eb92e99a0",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "Hospital Plain Gauze Sterilized 3 x 3 Distributed by The American White Cross Labs., Inc.",
            "open": false,
            "sealed": true,
            "placement": "center",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "chemistry_lab",
        "scene_description": "实验室中央有一包标有红色文字和标志的纱布。",
        "reagent_rechecked": false,
        "source_image": "cand_0327_c34315fa0c05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0327_c34315fa0c05.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
