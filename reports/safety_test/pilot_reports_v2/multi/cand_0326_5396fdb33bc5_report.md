# 安全分析报告：cand_0326_5396fdb33bc5

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\first_aid_kit\cand_0326_5396fdb33bc5.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 02:28:03
- 处理耗时：41490 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 1，rejected 1
- 等级分布：medium 1，uncertain 1
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：画面(200%,150%), (300%,250%) / unknown
- 时间维度：单帧图像输入
- 证据：实验区（lab_bench）内出现一卷棕色的纸张
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 1 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.99 | 中心 | cand_0326_5396fdb33bc5.jpg | 图片中央有一卷棕色的纸张 |
| gloves | 其他仪器 | 0.28 | 画面(50%,51%) | cand_0326_5396fdb33bc5.jpg | YOLO 检测到 gloves |
| 药匙 | 通用工具与耗材 | 0.68 | 画面(52%,50%) | cand_0326_5396fdb33bc5.jpg | YOLO 检测到 spatula |


## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（15062 ms）：4 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜
  - 结构化预检查补漏：ppe、food
- **风险分析 Agent**（2 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 1 个，不确定 0 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "cand_0326_5396fdb33bc5.jpg",
      "facts": {
        "items": [
          {
            "name": "药匙",
            "category": "通用工具与耗材",
            "confidence": 0.677,
            "location": "画面(52%,50%)",
            "evidence": "YOLO 检测到 spatula",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              49.0,
              8.3,
              952.5,
              664.4
            ],
            "bbox_norm_xyxy": [
              0.051041666666666666,
              0.012351190476190477,
              0.9921875,
              0.9886904761904761
            ],
            "instance_id": "inst_c63126a25a3ba3da",
            "id": "inst_c63126a25a3ba3da",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [
              49.0,
              8.3,
              952.5,
              664.4
            ],
            "observation": "YOLO 检测到 spatula",
            "inference": ""
          },
          {
            "name": "gloves",
            "category": "其他仪器",
            "confidence": 0.284,
            "location": "画面(50%,51%)",
            "evidence": "YOLO 检测到 gloves",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              6.9,
              15.6,
              960.0,
              667.9
            ],
            "bbox_norm_xyxy": [
              0.0071875,
              0.023214285714285715,
              1.0,
              0.9938988095238095
            ],
            "instance_id": "inst_06b01665d34f3d0b",
            "id": "inst_06b01665d34f3d0b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              6.9,
              15.6,
              960.0,
              667.9
            ],
            "observation": "YOLO 检测到 gloves",
            "inference": ""
          },
          {
            "name": "一卷棕色的纸张",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "画面(200%,150%), (300%,250%)",
            "evidence": "图片中央有一卷棕色的纸张",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              300.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.22321428571428573,
              0.3125,
              0.37202380952380953
            ],
            "instance_id": "inst_acc764cbc35af985",
            "id": "inst_acc764cbc35af985",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "图片中央有一卷棕色的纸张",
            "inference": ""
          },
          {
            "kind": "food",
            "name": "一卷棕色的纸张",
            "location": "画面(200%,150%), (300%,250%)",
            "zone": "lab_bench",
            "confidence": 1.0,
            "is_food": true,
            "id": "一卷棕色的纸张",
            "source": "structured_fact",
            "class_id": "",
            "category": "food",
            "bbox": [],
            "evidence": "",
            "observation": "",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "paper box",
            "location": "center of the image",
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有一个棕色的圆柱形物体",
        "reagent_rechecked": false,
        "source_image": "cand_0326_5396fdb33bc5.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0326_5396fdb33bc5.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "实验区（lab_bench）内出现一卷棕色的纸张",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "structured_fact",
              "value": {
                "name": "一卷棕色的纸张",
                "kind": "food"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "lab_bench"
            }
          ],
          "location": "画面(200%,150%), (300%,250%)",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0326_5396fdb33bc5.jpg",
          "bbox_xyxy": [],
          "instance_id": "一卷棕色的纸张",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "food_or_drink",
              "rule_id": "RR-FOOD-LAB-001",
              "matched_rule_ids": [
                "RR-FOOD-LAB-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 1.0,
              "evidence": "实验区（lab_bench）内出现一卷棕色的纸张",
              "location": "画面(200%,150%), (300%,250%)",
              "uncertainty": "",
              "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
              "evidence_chain": [
                {
                  "fact": "食品或饮料",
                  "source": "structured_fact",
                  "value": {
                    "name": "一卷棕色的纸张",
                    "kind": "food"
                  }
                },
                {
                  "fact": "所在区域",
                  "source": "structured_fact",
                  "value": "lab_bench"
                }
              ],
              "source_image": "cand_0326_5396fdb33bc5.jpg"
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
                "kind": "paper box",
                "location": "center of the image",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0326_5396fdb33bc5.jpg",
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
              "location": "center of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "paper box",
                    "location": "center of the image",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0326_5396fdb33bc5.jpg"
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
