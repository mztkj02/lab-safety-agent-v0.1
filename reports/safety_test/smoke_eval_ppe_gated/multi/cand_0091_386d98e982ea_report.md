# 安全分析报告：cand_0091_386d98e982ea

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\goggles\cand_0091_386d98e982ea.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:26:46
- 处理耗时：73114 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：uncertain 2
- 等级分布：uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：图片上方 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling、非化学任务类型或实验区事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：图片下方 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling、非化学任务类型或实验区事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 2 项物品；OCR 完成，读取 28 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 拐杖 | 其他仪器 | 0.99 | 图片下方 | cand_0091_386d98e982ea.jpg | 图中人物手持的拐杖 |
| 眼镜 | 其他仪器 | 0.99 | 图片上方和下方 | cand_0091_386d98e982ea.jpg | 图中人物佩戴的眼镜 |
| fire_blanket | 其他仪器 | 0.49 | 画面(52%,51%) | cand_0091_386d98e982ea.jpg | YOLO 检测到 fire_blanket |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.94｜来源帧：cand_0091_386d98e982ea.jpg
- **Residue**｜置信度 0.92｜来源帧：cand_0091_386d98e982ea.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（23440 ms）：4 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核：2 人，未见明确未佩戴护目镜
  - 结构化预检查补漏：ppe、food
- **风险分析 Agent**（2 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 3 个，驳回误报 0 个，无意见分歧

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
      "frame": "cand_0091_386d98e982ea.jpg",
      "facts": {
        "items": [
          {
            "name": "fire_blanket",
            "category": "其他仪器",
            "confidence": 0.487,
            "location": "画面(52%,51%)",
            "evidence": "YOLO 检测到 fire_blanket",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              56.4,
              948.6,
              1471.1
            ],
            "bbox_norm_xyxy": [
              0.052083333333333336,
              0.0377257525083612,
              0.988125,
              0.9840133779264213
            ],
            "instance_id": "inst_43ffeaf7699a716c",
            "id": "inst_43ffeaf7699a716c",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              50.0,
              56.4,
              948.6,
              1471.1
            ],
            "observation": "YOLO 检测到 fire_blanket",
            "inference": ""
          },
          {
            "name": "眼镜",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "图片上方和下方",
            "evidence": "图中人物佩戴的眼镜",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              250.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.10033444816053512,
              0.2604166666666667,
              0.13377926421404682
            ],
            "instance_id": "inst_c1c17c54c66421b9",
            "id": "inst_c1c17c54c66421b9",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              200.0,
              150.0,
              250.0,
              200.0
            ],
            "observation": "图中人物佩戴的眼镜",
            "inference": ""
          },
          {
            "name": "拐杖",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "图片下方",
            "evidence": "图中人物手持的拐杖",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              350.0,
              330.0,
              380.0
            ],
            "bbox_norm_xyxy": [
              0.3125,
              0.23411371237458195,
              0.34375,
              0.25418060200668896
            ],
            "instance_id": "inst_ba078749f63459f9",
            "id": "inst_ba078749f63459f9",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              300.0,
              350.0,
              330.0,
              380.0
            ],
            "observation": "图中人物手持的拐杖",
            "inference": ""
          },
          {
            "name": "火毯",
            "category": "其他仪器",
            "confidence": 0.487,
            "location": "画面(52%,51%)",
            "evidence": "YOLO 检测到 fire_blanket",
            "id": "火毯",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 fire_blanket",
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
            "location": "图片上方",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": null,
            "coat": null,
            "confidence": 1.0,
            "task_type": "unknown",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "2",
            "location": "图片上方",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": null,
            "coat": null,
            "confidence": 1.0,
            "task_type": "unknown",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "3",
            "location": "图片下方",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": null,
            "coat": null,
            "confidence": 1.0,
            "task_type": "unknown",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "这是一张关于实验室安全的宣传海报，展示了佩戴和不佩戴护目镜的不同后果。",
        "reagent_rechecked": false,
        "source_image": "cand_0091_386d98e982ea.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0091_386d98e982ea.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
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
                "goggles": true,
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": false,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "图片上方",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0091_386d98e982ea.jpg",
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
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "图片上方",
              "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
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
                    "goggles": true,
                    "gloves": null,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": false,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0091_386d98e982ea.jpg"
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
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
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
                "goggles": true,
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": false,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "图片上方",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0091_386d98e982ea.jpg",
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
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "图片上方",
              "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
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
                    "goggles": true,
                    "gloves": null,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": false,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0091_386d98e982ea.jpg"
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
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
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
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": false,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "图片下方",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0091_386d98e982ea.jpg",
          "bbox_xyxy": [],
          "instance_id": "3",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "ppe_missing",
              "rule_id": "RR-PPE-MISSING-001",
              "matched_rule_ids": [
                "RR-PPE-MISSING-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "图片下方",
              "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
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
                    "gloves": null,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": false,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0091_386d98e982ea.jpg"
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
