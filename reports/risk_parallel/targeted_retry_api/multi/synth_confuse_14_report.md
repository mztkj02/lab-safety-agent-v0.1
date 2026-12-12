# 安全分析报告：synth_confuse_14

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_confuse_14.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-12 18:39:47
- 处理耗时：45586 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：uncertain 2
- 等级分布：uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：墙角 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 2. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：化学实验室走廊角落 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 2 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料桶 | 其他仪器 | 0.99 | 墙角 | synth_confuse_14.jpg | 白色塑料桶，带盖子和手柄 |
| 木凳 | 其他仪器 | 0.99 | 墙边 | synth_confuse_14.jpg | 棕色木制折叠凳 |
| 紧急洗眼器 | 安全与应急 | 0.30 | 画面(51%,50%) | synth_confuse_14.jpg | YOLO 检测到 eyewash |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（31118 ms）：4 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**：保留规则状态与等级 3 个
- **证据复核 Agent**（2 ms）：确认 0 个，不确定 2 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_confuse_14.jpg",
      "facts": {
        "items": [
          {
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.303,
            "location": "画面(51%,50%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              44.1,
              0.0,
              877.5,
              1275.9
            ],
            "bbox_norm_xyxy": [
              0.04862183020948181,
              0.0,
              0.9674751929437707,
              0.996796875
            ],
            "instance_id": "inst_20dbc63cf4eff2a2",
            "id": "inst_20dbc63cf4eff2a2",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              44.1,
              0.0,
              877.5,
              1275.9
            ],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "塑料桶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙角",
            "evidence": "白色塑料桶，带盖子和手柄",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              400.0,
              450.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.3125,
              0.4961411245865491,
              0.46875
            ],
            "instance_id": "inst_47077fa30c1f36c0",
            "id": "inst_47077fa30c1f36c0",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料桶，带盖子和手柄",
            "inference": ""
          },
          {
            "name": "木凳",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙边",
            "evidence": "棕色木制折叠凳",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              350.0,
              250.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.2734375,
              0.2756339581036384,
              0.390625
            ],
            "instance_id": "inst_fec71a0857cc5a2e",
            "id": "inst_fec71a0857cc5a2e",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "棕色木制折叠凳",
            "inference": ""
          },
          {
            "id": "heat_source",
            "name": "热源",
            "kind": "heat_source",
            "confidence": 0.0,
            "validation_error": "missing_confidence",
            "source": "structured_fact",
            "class_id": "",
            "category": "heat_source",
            "bbox": [],
            "location": "",
            "evidence": "",
            "observation": "",
            "inference": "",
            "active": false,
            "hazard_class": "flammable",
            "identity_source": "",
            "material": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "bucket",
            "kind": "桶",
            "location": "化学实验室走廊角落",
            "confidence": 1.0,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "stool",
            "kind": "凳子",
            "location": "化学实验室走廊角落",
            "confidence": 1.0,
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
            "item_id": "inst_47077fa30c1f36c0",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_floor",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室内部一角，有一个白色塑料桶、一个木凳和一个紧急洗眼器。",
        "reagent_rechecked": false,
        "source_image": "synth_confuse_14.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_14.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm",
              "value": {
                "name": "塑料桶",
                "location": "墙角"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": false,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "墙角",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [
            300.0,
            400.0,
            450.0,
            600.0
          ],
          "instance_id": "inst_47077fa30c1f36c0",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "墙角",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm",
                  "value": {
                    "name": "塑料桶",
                    "location": "墙角"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": false,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
                "id": "bucket",
                "kind": "桶",
                "location": "化学实验室走廊角落",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "化学实验室走廊角落",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [],
          "instance_id": "bucket",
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
              "location": "化学实验室走廊角落",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "bucket",
                    "kind": "桶",
                    "location": "化学实验室走廊角落",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "障碍物声明缺少场景或物品清单交叉印证",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "stool",
                "kind": "凳子",
                "location": "化学实验室走廊角落",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "化学实验室走廊角落",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [],
          "instance_id": "stool",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "障碍物声明缺少场景或物品清单交叉印证",
              "location": "化学实验室走廊角落",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "stool",
                    "kind": "凳子",
                    "location": "化学实验室走廊角落",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
