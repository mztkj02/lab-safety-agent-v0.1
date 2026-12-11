# 安全分析报告：synth_ppe_missing_05

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_ppe_missing_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-11 18:08:01
- 处理耗时：35068 ms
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
- 置信度：1.00
- 位置 / 来源帧：chemistry_lab / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 6 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 棕色瓶子 | 其他仪器 | 0.99 | 设备顶部 | synth_ppe_missing_05.jpg | 几个棕色的瓶子排列在设备的顶部 |
| 白色瓶子 | 其他仪器 | 0.99 | 设备右侧 | synth_ppe_missing_05.jpg | 几个白色的瓶子排列在设备的右侧 |
| 白色瓶子 | 其他仪器 | 0.99 | 设备顶部 | synth_ppe_missing_05.jpg | 几个白色的瓶子排列在设备的顶部 |
| 透明瓶子 | 其他仪器 | 0.99 | 设备顶部 | synth_ppe_missing_05.jpg | 几个透明的瓶子排列在设备的顶部 |
| 透明瓶子 | 其他仪器 | 0.99 | 设备右侧 | synth_ppe_missing_05.jpg | 几个透明的瓶子排列在设备的右侧 |
| screw_top_glass_bottle | 其他仪器 | 0.48 | 画面(72%,52%) | synth_ppe_missing_05.jpg | YOLO 检测到 screw_top_glass_bottle |
| 移液枪 | 玻璃与塑料器皿 | 0.99 | 人物手中 | synth_ppe_missing_05.jpg | 人物手持移液枪进行操作 |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（27861 ms）：2 次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
- **风险分析 Agent**：保留规则状态与等级 1 个
- **证据复核 Agent**：确认 1 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_ppe_missing_05.jpg",
      "facts": {
        "items": [
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.481,
            "location": "画面(72%,52%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              626.8,
              618.0,
              672.5,
              725.5
            ],
            "bbox_norm_xyxy": [
              0.691069459757442,
              0.4828125,
              0.7414553472987873,
              0.566796875
            ],
            "instance_id": "inst_6505e7a926ecac0a",
            "id": "inst_6505e7a926ecac0a",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              626.8,
              618.0,
              672.5,
              725.5
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "人物手中",
            "evidence": "人物手持移液枪进行操作",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_4d0271384da2dc7d",
            "id": "inst_4d0271384da2dc7d",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "人物手持移液枪进行操作",
            "inference": ""
          },
          {
            "name": "透明瓶子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "设备顶部",
            "evidence": "几个透明的瓶子排列在设备的顶部",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_1af2507526783cda",
            "id": "inst_1af2507526783cda",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "几个透明的瓶子排列在设备的顶部",
            "inference": ""
          },
          {
            "name": "棕色瓶子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "设备顶部",
            "evidence": "几个棕色的瓶子排列在设备的顶部",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_4955012855276a08",
            "id": "inst_4955012855276a08",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "几个棕色的瓶子排列在设备的顶部",
            "inference": ""
          },
          {
            "name": "白色瓶子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "设备顶部",
            "evidence": "几个白色的瓶子排列在设备的顶部",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_d7544402cb4313fc",
            "id": "inst_d7544402cb4313fc",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "几个白色的瓶子排列在设备的顶部",
            "inference": ""
          },
          {
            "name": "透明瓶子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "设备右侧",
            "evidence": "几个透明的瓶子排列在设备的右侧",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_23ff5c8e6bc5c131",
            "id": "inst_23ff5c8e6bc5c131",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "几个透明的瓶子排列在设备的右侧",
            "inference": ""
          },
          {
            "name": "白色瓶子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "设备右侧",
            "evidence": "几个白色的瓶子排列在设备的右侧",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_b66c9a3085d0258b",
            "id": "inst_b66c9a3085d0258b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "几个白色的瓶子排列在设备的右侧",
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
            "person_id": "1",
            "location": "chemistry_lab",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_shelf",
            "confidence": 1.0
          },
          {
            "item_id": "2",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "detached",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_shelf",
            "confidence": 1.0
          },
          {
            "item_id": "3",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_shelf",
            "confidence": 1.0
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "source_image": "synth_ppe_missing_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_05.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴护目镜、手套、实验服",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": true,
                "hands_visible": true,
                "body_visible": true,
                "goggles": false,
                "gloves": false,
                "coat": false
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "chemical_handling",
                "chemical_handling": null,
                "context": "chemical"
              }
            }
          ],
          "location": "chemistry_lab",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_05.jpg",
          "bbox_xyxy": [],
          "instance_id": "1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "ppe_missing",
              "rule_id": "RR-PPE-MISSING-001",
              "matched_rule_ids": [
                "RR-PPE-MISSING-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 1.0,
              "evidence": "第 1 人清晰可见，未戴护目镜、手套、实验服",
              "location": "chemistry_lab",
              "uncertainty": "",
              "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
              "evidence_chain": [
                {
                  "fact": "逐人 PPE 预检查",
                  "source": "ppe_precheck",
                  "value": {
                    "source": "ppe_precheck",
                    "check_type": "ppe",
                    "visible": true,
                    "face_visible": true,
                    "hands_visible": true,
                    "body_visible": true,
                    "goggles": false,
                    "gloves": false,
                    "coat": false
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "chemical_handling",
                    "chemical_handling": null,
                    "context": "chemical"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
            },
            "review_opinion": {
              "verdict": "confirmed",
              "reason": "通过阈值复核",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "复核未改变规则结论，调度保留确定性规则状态与等级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
