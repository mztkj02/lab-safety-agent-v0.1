# 安全分析报告：synth_food_or_drink_05

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_food_or_drink_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 10:54:58
- 处理耗时：42979 ms
- 模型调用：8 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 1，rejected 1，uncertain 2
- 等级分布：medium 1，uncertain 3
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：画面(30%,70%) / unknown
- 时间维度：单帧图像输入
- 证据：实验区（wet_lab）内出现饮料杯
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面(30%,70%) / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling、非化学任务类型或实验区事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：on table / unknown
- 时间维度：单帧图像输入
- 证据：没有可见标签或字迹证据，不能据容器外观认定标签无法辨认
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要标签/字迹的可见证据或二次裁剪复核；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| narrow_mouth_bottle | 其他仪器 | 0.53 | 画面(15%,53%) | synth_food_or_drink_05.jpg | YOLO 检测到 narrow_mouth_bottle |
| fume_hood | 其他仪器 | 0.40 | 画面(49%,49%) | synth_food_or_drink_05.jpg | YOLO 检测到 fume_hood |
| 磁力搅拌加热板 | 加热与温控 | 0.99 | 桌面上 | synth_food_or_drink_05.jpg | 圆形设备，中央有转盘，周围有控制旋钮 |
| 烧杯 | 玻璃与塑料器皿 | 0.99 | 磁力搅拌加热板上 | synth_food_or_drink_05.jpg | 透明圆柱形容器，带刻度 |

### 未确认试剂容器

- 桌面上：无法确定具体成分；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.59｜来源帧：synth_food_or_drink_05.jpg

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
- **场景感知 Agent**（36625 ms）：6 次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜
  - 结构化预检查补漏：ppe、flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 1 个，不确定 2 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_food_or_drink_05.jpg",
      "facts": {
        "items": [
          {
            "name": "narrow_mouth_bottle",
            "category": "other_instrument",
            "confidence": 0.531,
            "location": "in frame (15%,53%)",
            "evidence": "detected by YOLO as narrow_mouth_bottle",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              83.9,
              541.6,
              196.7,
              827.1
            ],
            "bbox_norm_xyxy": [
              0.09250275633958105,
              0.42312500000000003,
              0.21686879823594266,
              0.6461718750000001
            ],
            "instance_id": "inst_b8e84c7759ed1298",
            "id": "inst_b8e84c7759ed1298",
            "class_id": "",
            "kind": "other_instrument",
            "bbox": [],
            "observation": "detected by YOLO as narrow_mouth_bottle",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "fume Hood",
            "category": "other_instrument",
            "confidence": 0.399,
            "location": "in frame (49%,49%)",
            "evidence": "detected by YOLO as fume hood",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              31.4,
              46.2,
              848.4,
              1198.0
            ],
            "bbox_norm_xyxy": [
              0.034619625137816974,
              0.03609375,
              0.9353914002205072,
              0.9359375
            ],
            "instance_id": "inst_c4bff3a61c1ef264",
            "id": "inst_c4bff3a61c1ef264",
            "class_id": "",
            "kind": "other_instrument",
            "bbox": [],
            "observation": "detected by YOLO as fume hood",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "magnetic_stirrer_heater",
            "category": "heating_and_control",
            "confidence": 0.99,
            "location": "on_table",
            "evidence": "circular device with central turntable and control knobs",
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
              400.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.234375,
              0.16538037486218302,
              0.3125
            ],
            "instance_id": "inst_5450d141c65aeded",
            "id": "inst_5450d141c65aeded",
            "class_id": "",
            "kind": "heating_and_control",
            "bbox": [],
            "observation": "circular device with central turntable and control knobs",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "beaker",
            "category": "glass_and_plastic_vessel",
            "confidence": 0.99,
            "location": "on magnetic stirrer heater",
            "evidence": "transparent cylindrical container with graduations",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              80.0,
              350.0,
              120.0,
              380.0
            ],
            "bbox_norm_xyxy": [
              0.08820286659316427,
              0.2734375,
              0.13230429988974643,
              0.296875
            ],
            "instance_id": "inst_4a8060b085ac7111",
            "id": "inst_4a8060b085ac7111",
            "class_id": "",
            "kind": "glass_and_plastic_vessel",
            "bbox": [],
            "observation": "transparent cylindrical container with graduations",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "unconfirmed_reagent",
            "category": "reagent",
            "confidence": 0.99,
            "location": "on table",
            "evidence": "two bottles of transparent liquid with blue labels",
            "source": "structured_fact",
            "label_text": "标签内容不清晰",
            "inventory_id": "",
            "uncertainty": "无法确定具体成分；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              20.0,
              200.0,
              60.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.022050716648291068,
              0.15625,
              0.06615214994487321,
              0.1953125
            ],
            "instance_id": "inst_0ea618538e4ee281",
            "id": "inst_0ea618538e4ee281",
            "class_id": "",
            "kind": "reagent",
            "bbox": [],
            "observation": "two bottles of transparent liquid with blue labels",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "饮料杯",
            "category": "drink/beverage",
            "confidence": 0.8,
            "location": "画面(30%,70%)",
            "evidence": "YOLO 检测到 drink/beverage",
            "is_drink": true,
            "id": "饮料杯",
            "source": "structured_fact",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "YOLO 检测到 drink/beverage",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "bench",
            "location": "left side of the image",
            "confidence": 1,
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面(30%,70%)",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 0.8,
            "task_type": "unknown",
            "source": "ppe_precheck",
            "check_type": "ppe"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "inst_0ea618538e4ee281",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.8
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "一名穿着白色实验服的人坐在实验室的桌子旁，正在喝一杯饮料。",
        "reagent_rechecked": false,
        "source_image": "synth_food_or_drink_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_05.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "实验区（wet_lab）内出现饮料杯",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "structured_fact",
              "value": {
                "name": "饮料杯",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "wet_lab"
            }
          ],
          "location": "画面(30%,70%)",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_05.jpg",
          "bbox_xyxy": [],
          "instance_id": "饮料杯",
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
              "confidence": 0.8,
              "evidence": "实验区（wet_lab）内出现饮料杯",
              "location": "画面(30%,70%)",
              "uncertainty": "",
              "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
              "evidence_chain": [
                {
                  "fact": "食品或饮料",
                  "source": "structured_fact",
                  "value": {
                    "name": "饮料杯",
                    "kind": "drink"
                  }
                },
                {
                  "fact": "所在区域",
                  "source": "structured_fact",
                  "value": "wet_lab"
                }
              ],
              "source_image": "synth_food_or_drink_05.jpg"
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
                "face_visible": false,
                "hands_visible": true,
                "body_visible": true,
                "goggles": null,
                "gloves": false,
                "coat": true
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
          "location": "画面(30%,70%)",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_05.jpg",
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
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "画面(30%,70%)",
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
                    "face_visible": false,
                    "hands_visible": true,
                    "body_visible": true,
                    "goggles": null,
                    "gloves": false,
                    "coat": true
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
              "source_image": "synth_food_or_drink_05.jpg"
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
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "structured_fact",
              "value": {
                "name": "unconfirmed_reagent",
                "location": "on table"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.8
              }
            }
          ],
          "location": "on table",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_05.jpg",
          "bbox_xyxy": [
            20.0,
            200.0,
            60.0,
            250.0
          ],
          "instance_id": "inst_0ea618538e4ee281",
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
              "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
              "location": "on table",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "structured_fact",
                  "value": {
                    "name": "unconfirmed_reagent",
                    "location": "on table"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "illegible",
                    "label_check_complete": true,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.8
                  }
                }
              ],
              "source_image": "synth_food_or_drink_05.jpg"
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
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "bench",
                "location": "left side of the image",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "left side of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_05.jpg",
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
              "location": "left side of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "bench",
                    "location": "left side of the image",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_food_or_drink_05.jpg"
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
