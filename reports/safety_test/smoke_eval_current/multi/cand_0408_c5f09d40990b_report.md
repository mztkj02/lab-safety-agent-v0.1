# 安全分析报告：cand_0408_c5f09d40990b

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\respirator\cand_0408_c5f09d40990b.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:06:06
- 处理耗时：46048 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 2
- 等级分布：medium 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.99
- 位置 / 来源帧：右侧 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，实验区内未戴护目镜，且未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：实验服；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.99
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，实验区内未戴护目镜
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：实验服；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 3 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 口罩 | 其他仪器 | 0.99 | 左侧人物面部 | cand_0408_c5f09d40990b.jpg | 绿色医用口罩 |
| 宇航服 | 其他仪器 | 0.99 | 中间 | cand_0408_c5f09d40990b.jpg | 白色带有红色和蓝色条纹的宇航服 |
| 手套 | 其他仪器 | 0.99 | 左侧人物手部 | cand_0408_c5f09d40990b.jpg | 蓝色一次性手套 |
| 防毒面具 | 安全与应急 | 0.29 | 画面(89%,45%) | cand_0408_c5f09d40990b.jpg | YOLO 检测到 respirator |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.69｜来源帧：cand_0408_c5f09d40990b.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（16758 ms）：2 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 2 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "cand_0408_c5f09d40990b.jpg",
      "facts": {
        "items": [
          {
            "name": "防毒面具",
            "category": "安全与应急",
            "confidence": 0.289,
            "location": "画面(89%,45%)",
            "evidence": "YOLO 检测到 respirator",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              755.5,
              177.4,
              953.7,
              399.6
            ],
            "bbox_norm_xyxy": [
              0.7869791666666667,
              0.27718750000000003,
              0.9934375000000001,
              0.624375
            ],
            "instance_id": "inst_5994d41dd2820d16",
            "id": "inst_5994d41dd2820d16",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              755.5,
              177.4,
              953.7,
              399.6
            ],
            "observation": "YOLO 检测到 respirator",
            "inference": ""
          },
          {
            "name": "宇航服",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "白色带有红色和蓝色条纹的宇航服",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              500.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.234375,
              0.5208333333333334,
              0.9375
            ],
            "instance_id": "inst_031d14d363a0322e",
            "id": "inst_031d14d363a0322e",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              200.0,
              150.0,
              500.0,
              600.0
            ],
            "observation": "白色带有红色和蓝色条纹的宇航服",
            "inference": ""
          },
          {
            "name": "口罩",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧人物面部",
            "evidence": "绿色医用口罩",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              300.0,
              150.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.052083333333333336,
              0.46875,
              0.15625,
              0.625
            ],
            "instance_id": "inst_1f2c2eb74eb82f64",
            "id": "inst_1f2c2eb74eb82f64",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              50.0,
              300.0,
              150.0,
              400.0
            ],
            "observation": "绿色医用口罩",
            "inference": ""
          },
          {
            "name": "手套",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧人物手部",
            "evidence": "蓝色一次性手套",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              350.0,
              200.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.10416666666666667,
              0.546875,
              0.20833333333333334,
              0.703125
            ],
            "instance_id": "inst_6be98b9ee8d1f738",
            "id": "inst_6be98b9ee8d1f738",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              100.0,
              350.0,
              200.0,
              450.0
            ],
            "observation": "蓝色一次性手套",
            "inference": ""
          },
          {
            "name": "防毒面具",
            "category": "安全与应急",
            "confidence": 0.289,
            "location": "画面(89%,45%)",
            "evidence": "YOLO 检测到 respirator",
            "source": "yolo",
            "id": "防毒面具",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "YOLO 检测到 respirator",
            "inference": ""
          },
          {
            "name": "宇航服",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间",
            "evidence": "白色带有红色和蓝色条纹的宇航服",
            "source": "vlm",
            "id": "宇航服",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色带有红色和蓝色条纹的宇航服",
            "inference": ""
          },
          {
            "name": "口罩",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧人物面部",
            "evidence": "绿色医用口罩",
            "source": "vlm",
            "id": "口罩",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "绿色医用口罩",
            "inference": ""
          },
          {
            "name": "手套",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧人物手部",
            "evidence": "蓝色一次性手套",
            "source": "vlm",
            "id": "手套",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "蓝色一次性手套",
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
            "person_id": "person_1",
            "location": "左侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": false,
            "goggles": false,
            "gloves": true,
            "coat": false,
            "confidence": 0.99,
            "task_type": "unknown",
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "右侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": false,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.99,
            "task_type": "unknown",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "两名穿着太空服的人员正在进行某种活动。",
        "reagent_rechecked": false,
        "source_image": "cand_0408_c5f09d40990b.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0408_c5f09d40990b.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.99,
          "status": "confirmed",
          "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套",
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
                "body_visible": false,
                "goggles": false,
                "gloves": false,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": null,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "右侧",
          "uncertainty": "其余 PPE 项看不清：实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0408_c5f09d40990b.jpg",
          "bbox_xyxy": [],
          "instance_id": "person_2",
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
              "confidence": 0.99,
              "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套",
              "location": "右侧",
              "uncertainty": "其余 PPE 项看不清：实验服",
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
                    "body_visible": false,
                    "goggles": false,
                    "gloves": false,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": null,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0408_c5f09d40990b.jpg"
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
          "confidence": 0.99,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，实验区内未戴护目镜",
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
                "body_visible": false,
                "goggles": false,
                "gloves": true,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": null,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "其余 PPE 项看不清：实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0408_c5f09d40990b.jpg",
          "bbox_xyxy": [],
          "instance_id": "person_1",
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
              "confidence": 0.99,
              "evidence": "第 1 人清晰可见，实验区内未戴护目镜",
              "location": "左侧",
              "uncertainty": "其余 PPE 项看不清：实验服",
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
                    "body_visible": false,
                    "goggles": false,
                    "gloves": true,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": null,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0408_c5f09d40990b.jpg"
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
