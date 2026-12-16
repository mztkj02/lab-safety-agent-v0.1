# 安全分析报告：cand_0050_efeaddf8bf7d

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\flame\cand_0050_efeaddf8bf7d.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 15:52:12
- 处理耗时：98238 ms
- 模型调用：7 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 1）
- 状态分布：confirmed 1，rejected 2
- 等级分布：high 1，uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0050_efeaddf8bf7d.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：画面中央的本生灯正在燃烧，其右上方实验台面上紧邻放置着一台打开的笔记本电脑和一个黑色拉链收纳包，属于热源附近的可燃物。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FLAMMABLE_NEAR_HEAT']；案例 无
- 规则 ID：FOCUSED-DS-FLAMMABLE_NEAR_HEAT

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 2 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 金属支架 | 其他仪器 | 0.80 | 图片中央 | cand_0050_efeaddf8bf7d.jpg | 支撑本生灯的金属部件 |
| vessel | 其他仪器 | 0.79 | 画面(55%,36%) | cand_0050_efeaddf8bf7d.jpg | YOLO 检测到 vessel |
| volumetric_pipette | 其他仪器 | 0.43 | 画面(51%,49%) | cand_0050_efeaddf8bf7d.jpg | YOLO 检测到 volumetric_pipette |
| 本生灯 | 加热与温控 | 0.99 | 图片中央 | cand_0050_efeaddf8bf7d.jpg | 有明显的火焰 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.31｜来源帧：cand_0050_efeaddf8bf7d.jpg

## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（44625 ms）：6 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
      "frame": "cand_0050_efeaddf8bf7d.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.79,
            "location": "画面(55%,36%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              477.9,
              416.5,
              582.9,
              494.8
            ],
            "bbox_norm_xyxy": [
              0.4978125,
              0.325390625,
              0.6071875,
              0.38656250000000003
            ],
            "instance_id": "inst_d8bd50ed3df19e87",
            "id": "inst_d8bd50ed3df19e87",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              477.9,
              416.5,
              582.9,
              494.8
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "volumetric_pipette",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面(51%,49%)",
            "evidence": "YOLO 检测到 volumetric_pipette",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              15.1,
              19.4,
              960.0,
              1235.7
            ],
            "bbox_norm_xyxy": [
              0.015729166666666666,
              0.01515625,
              1.0,
              0.9653906250000001
            ],
            "instance_id": "inst_a5b7eb5172b48359",
            "id": "inst_a5b7eb5172b48359",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "本生灯",
            "category": "加热与温控",
            "confidence": 0.9,
            "location": "图片中央",
            "evidence": "有明显的火焰",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              300.0,
              400.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.234375,
              0.4166666666666667,
              0.390625
            ],
            "instance_id": "inst_6f10c44cd46d9bca",
            "id": "inst_6f10c44cd46d9bca",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "有明显的火焰",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "金属支架",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "图片中央",
            "evidence": "支撑本生灯的金属部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              350.0,
              250.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.15625,
              0.2734375,
              0.2604166666666667,
              0.3515625
            ],
            "instance_id": "inst_74a344122ba8c451",
            "id": "inst_74a344122ba8c451",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              150.0,
              350.0,
              250.0,
              450.0
            ],
            "observation": "支撑本生灯的金属部件",
            "inference": ""
          },
          {
            "id": "flammable",
            "name": "flammable",
            "kind": "hazardous_material",
            "evidence": "YOLO 检测到 flammable",
            "confidence": 0.7,
            "source": "label",
            "class_id": "",
            "category": "hazardous_material",
            "bbox": [],
            "location": "画面(55%,36%)",
            "observation": "YOLO 检测到 flammable",
            "inference": "",
            "hazard_class": "flammable",
            "identity_source": "label",
            "material": "unknown",
            "validation_error": "missing_confidence"
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.79,
            "location": "画面(55%,36%)",
            "evidence": "YOLO 检测到 vessel",
            "id": "vessel",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "volumetric_pipette",
            "category": "其他仪器",
            "confidence": 0.428,
            "location": "画面(51%,49%)",
            "evidence": "YOLO 检测到 volumetric_pipette",
            "id": "volumetric_pipette",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": ""
          },
          {
            "name": "本生灯",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "图片中央",
            "evidence": "有明显的火焰",
            "id": "本生灯",
            "source": "structured_fact",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "有明显的火焰",
            "inference": ""
          },
          {
            "name": "金属支架",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "图片中央",
            "evidence": "支撑本生灯的金属部件",
            "id": "金属支架",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "支撑本生灯的金属部件",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "inst_a5b7eb5172b48359",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "flammable",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": false,
            "confidence": 1.0
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "仪器箱",
            "location": "右上角",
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有本生灯、金属支架和其他仪器。",
        "reagent_rechecked": false,
        "source_image": "cand_0050_efeaddf8bf7d.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0050_efeaddf8bf7d.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "热源与候选易燃物明确不在同一台面",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "本生灯",
                "active": null
              }
            },
            {
              "fact": "候选易燃物",
              "source": "label",
              "value": {
                "name": "flammable",
                "kind": "hazardous_material"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 0.0,
                "distance_verified": true,
                "same_surface": false,
                "protective_barrier": false,
                "touching": true,
                "directly_adjacent": false,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "label",
              "value": {
                "name": "flammable",
                "hazard_class": "flammable",
                "source": "label",
                "verified": false
              }
            }
          ],
          "location": "画面(55%,36%)",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0050_efeaddf8bf7d.jpg",
          "bbox_xyxy": [],
          "instance_id": "flammable",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "热源与候选易燃物明确不在同一台面",
              "location": "画面(55%,36%)",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "本生灯",
                    "active": null
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "label",
                  "value": {
                    "name": "flammable",
                    "kind": "hazardous_material"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 0.0,
                    "distance_verified": true,
                    "same_surface": false,
                    "protective_barrier": false,
                    "touching": true,
                    "directly_adjacent": false,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "label",
                  "value": {
                    "name": "flammable",
                    "hazard_class": "flammable",
                    "source": "label",
                    "verified": false
                  }
                }
              ],
              "source_image": "cand_0050_efeaddf8bf7d.jpg"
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
                "kind": "仪器箱",
                "location": "右上角",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右上角",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0050_efeaddf8bf7d.jpg",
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
              "location": "右上角",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "仪器箱",
                    "location": "右上角",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0050_efeaddf8bf7d.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
