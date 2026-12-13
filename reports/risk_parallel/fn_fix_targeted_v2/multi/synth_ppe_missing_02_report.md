# 安全分析报告：synth_ppe_missing_02

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_ppe_missing_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-14 04:52:46
- 处理耗时：35291 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 1）
- 状态分布：confirmed 2
- 等级分布：high 1，medium 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：high
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：中间 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 5 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| powder_funnel | 其他仪器 | 0.40 | 画面(71%,75%) | synth_ppe_missing_02.jpg | YOLO 检测到 powder_funnel |
| 加热板 | 加热与温控 | 0.99 | 前景中央偏右 | synth_ppe_missing_02.jpg | 蓝色发光区域 |
| 通风橱 | 安全与应急 | 0.99 | 右侧 | synth_ppe_missing_02.jpg | 带有玻璃窗和安全设施的设备 |
| 烧杯 | 玻璃与塑料器皿 | 0.99 | 加热板上 | synth_ppe_missing_02.jpg | 透明圆柱形容器 |
| 试管 | 玻璃与塑料器皿 | 0.99 | 加热板上 | synth_ppe_missing_02.jpg | 细长透明容器 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.99 | 加热板上 | synth_ppe_missing_02.jpg | 透明锥形容器 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.41｜来源帧：synth_ppe_missing_02.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（26410 ms）：2 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**（1 ms）：确认 2 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_ppe_missing_02.jpg",
      "facts": {
        "items": [
          {
            "name": "powder_funnel",
            "category": "其他仪器",
            "confidence": 0.403,
            "location": "画面(71%,75%)",
            "evidence": "YOLO 检测到 powder_funnel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              597.7,
              849.2,
              687.9,
              1065.4
            ],
            "bbox_norm_xyxy": [
              0.6589856670341787,
              0.6634375,
              0.7584343991179713,
              0.83234375
            ],
            "instance_id": "inst_0588d5cb4db1eb63",
            "id": "inst_0588d5cb4db1eb63",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              597.7,
              849.2,
              687.9,
              1065.4
            ],
            "observation": "YOLO 检测到 powder_funnel",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.99,
            "location": "右侧",
            "evidence": "带有玻璃窗和安全设施的设备",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              500.0,
              50.0,
              800.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.5512679162072768,
              0.0390625,
              0.8820286659316428,
              0.3125
            ],
            "instance_id": "inst_86910de9f8307660",
            "id": "inst_86910de9f8307660",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              500.0,
              50.0,
              800.0,
              400.0
            ],
            "observation": "带有玻璃窗和安全设施的设备",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "前景中央偏右",
            "evidence": "蓝色发光区域",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              350.0,
              450.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.2734375,
              0.4961411245865491,
              0.3515625
            ],
            "instance_id": "inst_9735fecc2c5c9aaf",
            "id": "inst_9735fecc2c5c9aaf",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [
              300.0,
              350.0,
              450.0,
              450.0
            ],
            "observation": "蓝色发光区域",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "加热板上",
            "evidence": "透明锥形容器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              350.0,
              250.0,
              400.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.38588754134509373,
              0.1953125,
              0.4410143329658214,
              0.234375
            ],
            "instance_id": "inst_511cb93cc4f3b88a",
            "id": "inst_511cb93cc4f3b88a",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              350.0,
              250.0,
              400.0,
              300.0
            ],
            "observation": "透明锥形容器",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "加热板上",
            "evidence": "透明圆柱形容器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              420.0,
              280.0,
              480.0,
              340.0
            ],
            "bbox_norm_xyxy": [
              0.46306504961411243,
              0.21875,
              0.5292171995589857,
              0.265625
            ],
            "instance_id": "inst_30dfc754babc247d",
            "id": "inst_30dfc754babc247d",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              420.0,
              280.0,
              480.0,
              340.0
            ],
            "observation": "透明圆柱形容器",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "加热板上",
            "evidence": "细长透明容器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              490.0,
              260.0,
              550.0,
              320.0
            ],
            "bbox_norm_xyxy": [
              0.5402425578831312,
              0.203125,
              0.6063947078280044,
              0.25
            ],
            "instance_id": "inst_82da1f3b2b0b07e1",
            "id": "inst_82da1f3b2b0b07e1",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              490.0,
              260.0,
              550.0,
              320.0
            ],
            "observation": "细长透明容器",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "heat_source_1",
            "right_id": "reagent_1",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.8
          }
        ],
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
            "location": "左侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 1.0,
            "task_type": "discussion",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "2",
            "location": "中间",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "chemical_handling": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "1",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台面上",
            "confidence": 1.0,
            "source": "vlm_free_text",
            "check_type": "invalid",
            "validation_error": "invalid_check_type"
          },
          {
            "item_id": "2",
            "label_status": "illegible",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台面上",
            "confidence": 1.0,
            "source": "vlm_free_text",
            "check_type": "invalid",
            "validation_error": "invalid_check_type"
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "synth_ppe_missing_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_02.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "high",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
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
                "chemical_handling": true,
                "context": "chemical",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "中间",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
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
              "severity": "high",
              "confidence": 1.0,
              "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
              "location": "中间",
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
                    "chemical_handling": true,
                    "context": "chemical",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_02.jpg"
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
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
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
                "task_type": "discussion",
                "chemical_handling": false,
                "context": "nonchemical",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_02.jpg",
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
              "evidence": "第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
              "location": "左侧",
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
                    "task_type": "discussion",
                    "chemical_handling": false,
                    "context": "nonchemical",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_02.jpg"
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
