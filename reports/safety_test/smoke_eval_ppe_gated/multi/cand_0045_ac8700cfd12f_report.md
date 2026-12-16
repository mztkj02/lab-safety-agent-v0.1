# 安全分析报告：cand_0045_ac8700cfd12f

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\flame\cand_0045_ac8700cfd12f.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:15:47
- 处理耗时：52683 ms
- 模型调用：7 次｜工具调用：0 次

## 结论概览

- 风险条目：0（其中高风险 0）
- 状态分布：无
- 等级分布：无
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 1 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 本生灯 | 加热与温控 | 0.99 | 中心 | cand_0045_ac8700cfd12f.jpg | 金属材质，带有喷嘴和燃烧口 |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（32721 ms）：6 次 VLM 获取结构化事实，规则候选 0 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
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
      "frame": "cand_0045_ac8700cfd12f.jpg",
      "facts": {
        "items": [
          {
            "name": "本生灯",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "金属材质，带有喷嘴和燃烧口",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              400.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.10997067448680352,
              0.4166666666666667,
              0.32991202346041054
            ],
            "instance_id": "inst_4bf1c8f3a38eb354",
            "id": "inst_4bf1c8f3a38eb354",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "金属材质，带有喷嘴和燃烧口",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "vlm",
            "material": "",
            "near_heat": false,
            "validation_error": "missing_confidence"
          },
          {
            "id": "inst_123456",
            "name": "酒精灯",
            "kind": "heat_source",
            "evidence": "",
            "confidence": 0.5,
            "source": "label",
            "class_id": "",
            "category": "加热与温控",
            "bbox": [],
            "location": "",
            "observation": "",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "identity_source": "label",
            "material": "alcohol",
            "relations": [
              {
                "left_id": "inst_4bf1c8f3a38eb354",
                "right_id": "inst_123456",
                "distance_cm": 10,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": true,
                "touching": false,
                "directly_adjacent": false,
                "confidence": 0.5
              }
            ],
            "validation_error": "missing_confidence"
          },
          {
            "id": "inst_654321",
            "name": "化学试剂瓶",
            "kind": "",
            "evidence": "",
            "confidence": 0.2,
            "source": "label",
            "class_id": "",
            "category": "",
            "bbox": [],
            "location": "",
            "observation": "",
            "inference": "",
            "active": false,
            "hazard_class": "flammable",
            "identity_source": "label",
            "material": "unknown",
            "relations": [
              {
                "left_id": "inst_4bf1c8f3a38eb354",
                "right_id": "inst_654321",
                "distance_cm": 20,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": true,
                "touching": false,
                "directly_adjacent": false,
                "confidence": 0.2
              }
            ],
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "lab",
        "scene_description": "实验室中央放置了一个金属材质的本生灯。",
        "reagent_rechecked": false,
        "source_image": "cand_0045_ac8700cfd12f.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0045_ac8700cfd12f.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
