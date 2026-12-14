# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-14 19:07:12
- 处理耗时：54343 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：rejected 2
- 等级分布：uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 文件 | 其他仪器 | 0.90 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 纸质文档堆叠在一起 |
| 塑料瓶 | 其他仪器 | 0.80 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 白色塑料材质，带盖子 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 左侧玻璃箱内 | synth_flammable_near_heat_04.jpg | 透明玻璃材质，底部为圆形 |

### 未确认试剂容器

- 玻璃箱内右侧：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（45250 ms）：6 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**：保留规则状态与等级 2 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
      "frame": "synth_flammable_near_heat_04.jpg",
      "facts": {
        "items": [
          {
            "name": "biosafety_cabinet",
            "category": "other_instruments",
            "confidence": 0.532,
            "location": "center of the image",
            "evidence": "detected by YOLO",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              41.4,
              10.6,
              857.7,
              1260.3
            ],
            "bbox_norm_xyxy": [
              0.04564498346196251,
              0.00828125,
              0.9456449834619626,
              0.984609375
            ],
            "instance_id": "inst_d48f46de7d890248",
            "id": "inst_d48f46de7d890248",
            "class_id": "",
            "kind": "biosafety_cabinet",
            "bbox": [],
            "observation": "detected by YOLO",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "round_bottom_flask",
            "category": "glass_and_plastic_vessels",
            "confidence": 0.99,
            "location": "inside glass box on the left side",
            "evidence": "transparent glass material, bottom is round",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              300.0,
              150.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.234375,
              0.16538037486218302,
              0.3515625
            ],
            "instance_id": "inst_d9b674163e33fadf",
            "id": "inst_d9b674163e33fadf",
            "class_id": "",
            "kind": "glass_vessel",
            "bbox": [],
            "observation": "transparent glass material, bottom is round",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "unconfirmed_reagent",
            "category": "reagents",
            "confidence": 0.99,
            "location": "right side inside glass box",
            "evidence": "metal stand with a burning flame placed on it",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              350.0,
              250.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.2734375,
              0.2756339581036384,
              0.3125
            ],
            "instance_id": "inst_68ce7d98aa435822",
            "id": "inst_68ce7d98aa435822",
            "class_id": "",
            "kind": "unconfirmed_reagent",
            "bbox": [],
            "observation": "metal stand with a burning flame placed on it",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "file",
            "category": "other_instruments",
            "confidence": 0.9,
            "location": "on the right side table",
            "evidence": "stacked paper documents",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              450.0,
              500.0,
              550.0
            ],
            "bbox_norm_xyxy": [
              0.4410143329658214,
              0.3515625,
              0.5512679162072768,
              0.4296875
            ],
            "instance_id": "inst_dfa4cb3786a0a6a0",
            "id": "inst_dfa4cb3786a0a6a0",
            "class_id": "",
            "kind": "file",
            "bbox": [],
            "observation": "stacked paper documents",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "plastic_bottle",
            "category": "other_instruments",
            "confidence": 0.8,
            "location": "on the right side table",
            "evidence": "white plastic material with lid",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              350.0,
              400.0,
              450.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.38588754134509373,
              0.3125,
              0.4961411245865491,
              0.390625
            ],
            "instance_id": "inst_6bd8b75e85d24ef9",
            "id": "inst_6bd8b75e85d24ef9",
            "class_id": "",
            "kind": "plastic_bottle",
            "bbox": [],
            "observation": "white plastic material with lid",
            "inference": "",
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_68ce7d98aa435822",
            "right_id": "inst_d9b674163e33fadf",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "实验设备",
            "location": "左侧玻璃柜内",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "文件和笔",
            "location": "右侧桌面",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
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
        "reagent_checks": [
          {
            "item_id": "inst_d9b674163e33fadf",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "inside_biosafety_cabinet",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室内有各种化学实验设备和试剂。",
        "reagent_rechecked": false,
        "source_image": "synth_flammable_near_heat_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_04.jpg",
      "findings": [
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "2",
                "kind": "文件和笔",
                "location": "右侧桌面",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右侧桌面",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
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
              "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
              "location": "右侧桌面",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "文件和笔",
                    "location": "右侧桌面",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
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
          "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "实验设备",
                "location": "左侧玻璃柜内",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左侧玻璃柜内",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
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
              "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
              "location": "左侧玻璃柜内",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "实验设备",
                    "location": "左侧玻璃柜内",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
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
