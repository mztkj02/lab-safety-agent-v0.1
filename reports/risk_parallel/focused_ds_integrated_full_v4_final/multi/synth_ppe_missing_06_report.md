# 安全分析报告：synth_ppe_missing_06

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_ppe_missing_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 22:44:54
- 处理耗时：69012 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 3
- 等级分布：medium 3
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：右 / unknown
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
- 位置 / 来源帧：左 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 3. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：synth_ppe_missing_06.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：实验台中央有一个带蓝色瓶盖的透明塑料瓶，内装透明液体，外观类似饮用水瓶；未见食物、餐盒或水杯。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FOOD_OR_DRINK']；案例 无
- 规则 ID：FOCUSED-DS-FOOD_OR_DRINK

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 玻璃烧瓶 | 其他仪器 | 0.80 | 桌子上 | synth_ppe_missing_06.jpg | 透明的玻璃器具，有长颈 |
| 红色漏斗 | 其他仪器 | 0.70 | 桌子上 | synth_ppe_missing_06.jpg | 红色的漏斗状器具 |
| volumetric_flask | 其他仪器 | 0.51 | 画面(72%,54%) | synth_ppe_missing_06.jpg | YOLO 检测到 volumetric_flask |
| screw_top_glass_bottle | 其他仪器 | 0.49 | 画面(60%,57%) | synth_ppe_missing_06.jpg | YOLO 检测到 screw_top_glass_bottle |

### 未确认试剂容器

- 桌子中央：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.54｜来源帧：synth_ppe_missing_06.jpg
- **Homo**｜置信度 0.26｜来源帧：synth_ppe_missing_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（37965 ms）：2 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
- **风险分析 Agent**：保留规则状态与等级 2 个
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
      "frame": "synth_ppe_missing_06.jpg",
      "facts": {
        "items": [
          {
            "name": "volumetric_flask",
            "category": "其他仪器",
            "confidence": 0.51,
            "location": "画面(72%,54%)",
            "evidence": "YOLO 检测到 volumetric_flask",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              605.4,
              517.4,
              704.1,
              875.8
            ],
            "bbox_norm_xyxy": [
              0.6674751929437707,
              0.40421874999999996,
              0.7762954796030871,
              0.68421875
            ],
            "instance_id": "inst_4be69f218d9535ee",
            "id": "inst_4be69f218d9535ee",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              605.4,
              517.4,
              704.1,
              875.8
            ],
            "observation": "YOLO 检测到 volumetric_flask",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.486,
            "location": "画面(60%,57%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              473.6,
              580.9,
              606.5,
              870.2
            ],
            "bbox_norm_xyxy": [
              0.5221609702315325,
              0.45382812499999997,
              0.6686879823594267,
              0.6798437500000001
            ],
            "instance_id": "inst_9c1adbc06bad61d5",
            "id": "inst_9c1adbc06bad61d5",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              473.6,
              580.9,
              606.5,
              870.2
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.9,
            "location": "桌子中央",
            "evidence": "蓝色盖子的透明塑料瓶，内有液体",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              300.0,
              400.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.234375,
              0.4410143329658214,
              0.390625
            ],
            "instance_id": "inst_89457e20c0818df1",
            "id": "inst_89457e20c0818df1",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              200.0,
              300.0,
              400.0,
              500.0
            ],
            "observation": "蓝色盖子的透明塑料瓶，内有液体",
            "inference": ""
          },
          {
            "name": "玻璃烧瓶",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "桌子上",
            "evidence": "透明的玻璃器具，有长颈",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              350.0,
              450.0,
              550.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.2734375,
              0.4961411245865491,
              0.4296875
            ],
            "instance_id": "inst_151408b8b0f94f75",
            "id": "inst_151408b8b0f94f75",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              250.0,
              350.0,
              450.0,
              550.0
            ],
            "observation": "透明的玻璃器具，有长颈",
            "inference": ""
          },
          {
            "name": "红色漏斗",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "桌子上",
            "evidence": "红色的漏斗状器具",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              280.0,
              380.0,
              320.0,
              420.0
            ],
            "bbox_norm_xyxy": [
              0.308710033076075,
              0.296875,
              0.3528114663726571,
              0.328125
            ],
            "instance_id": "inst_71aa416faa30ddc7",
            "id": "inst_71aa416faa30ddc7",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              280.0,
              380.0,
              320.0,
              420.0
            ],
            "observation": "红色的漏斗状器具",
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
            "location": "左",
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
            "location": "右",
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
          }
        ],
        "reagent_checks": [
          {
            "item_id": "1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 1.0
          },
          {
            "item_id": "2",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 1.0
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "synth_ppe_missing_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_06.jpg",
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
                "task_type": "discussion",
                "chemical_handling": false,
                "context": "nonchemical",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "右",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_06.jpg",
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
              "severity": "medium",
              "confidence": 1.0,
              "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
              "location": "右",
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
              "source_image": "synth_ppe_missing_06.jpg"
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
          "location": "左",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_06.jpg",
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
              "location": "左",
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
              "source_image": "synth_ppe_missing_06.jpg"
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
