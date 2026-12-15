# 安全分析报告：synth_food_or_drink_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_food_or_drink_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 21:15:34
- 处理耗时：25057 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：confirmed 1，rejected 2，uncertain 2
- 等级分布：medium 1，uncertain 4
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：前景中央 / unknown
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
- 位置 / 来源帧：第 2 人 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 结论不是逐人专用预检查，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要 visible、身体部位可见性和 PPE 布尔值，不接受自由文本 VLM 结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.00
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 预检查置信度不足，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：置信度 0.00 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 饮料杯 | 其他仪器 | 0.80 | 前景中央 | synth_food_or_drink_04.jpg | 塑料材质，圆形，内有吸管和珍珠状物质 |
| conical_flask | 其他仪器 | 0.68 | 画面(36%,32%) | synth_food_or_drink_04.jpg | YOLO 检测到 conical_flask |
| 试管 | 玻璃与塑料器皿 | 0.99 | 右侧竖直排列 | synth_food_or_drink_04.jpg | 透明玻璃材质，细长圆柱形，整齐排列 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.99 | 背景中间偏左 | synth_food_or_drink_04.jpg | 透明玻璃材质，底部宽大，顶部狭窄，有刻度线 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.57｜来源帧：synth_food_or_drink_04.jpg
- **Empty**｜置信度 0.28｜来源帧：synth_food_or_drink_04.jpg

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
- **场景感知 Agent**（18480 ms）：5 次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜
  - 结构化预检查补漏：ppe
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 2 个，不确定 2 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_food_or_drink_04.jpg",
      "facts": {
        "items": [
          {
            "name": "conical_flask",
            "category": "其他仪器",
            "confidence": 0.68,
            "location": "画面(36%,32%)",
            "evidence": "YOLO 检测到 conical_flask",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              224.2,
              214.2,
              435.5,
              612.6
            ],
            "bbox_norm_xyxy": [
              0.2471885336273429,
              0.16734374999999999,
              0.480154355016538,
              0.47859375000000004
            ],
            "instance_id": "inst_5ee8c4a0c6c9f111",
            "id": "inst_5ee8c4a0c6c9f111",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              224.2,
              214.2,
              435.5,
              612.6
            ],
            "observation": "YOLO 检测到 conical_flask",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "背景中间偏左",
            "evidence": "透明玻璃材质，底部宽大，顶部狭窄，有刻度线",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              400.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.1171875,
              0.4410143329658214,
              0.2734375
            ],
            "instance_id": "inst_c96839b6ca6d9bc4",
            "id": "inst_c96839b6ca6d9bc4",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              150.0,
              400.0,
              350.0
            ],
            "observation": "透明玻璃材质，底部宽大，顶部狭窄，有刻度线",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右侧竖直排列",
            "evidence": "透明玻璃材质，细长圆柱形，整齐排列",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              50.0,
              600.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.0390625,
              0.6615214994487321,
              0.234375
            ],
            "instance_id": "inst_c5589896641cb88d",
            "id": "inst_c5589896641cb88d",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              450.0,
              50.0,
              600.0,
              300.0
            ],
            "observation": "透明玻璃材质，细长圆柱形，整齐排列",
            "inference": ""
          },
          {
            "name": "饮料杯",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "前景中央",
            "evidence": "塑料材质，圆形，内有吸管和珍珠状物质",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              300.0,
              350.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.234375,
              0.38588754134509373,
              0.3515625
            ],
            "instance_id": "inst_b371c8b2659b7ae2",
            "id": "inst_b371c8b2659b7ae2",
            "is_drink": true,
            "class_id": "",
            "kind": "drink",
            "bbox": [
              250.0,
              300.0,
              350.0,
              450.0
            ],
            "observation": "塑料材质，圆形，内有吸管和珍珠状物质",
            "inference": ""
          },
          {
            "name": "饮料杯",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "前景中央",
            "evidence": "塑料材质，圆形，内有吸管和珍珠状物质",
            "source": "vlm",
            "is_drink": true,
            "id": "饮料杯",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "塑料材质，圆形，内有吸管和珍珠状物质",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "test tube rack",
            "location": "right side of the image",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "beaker with liquid",
            "location": "center left of the image",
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "左侧",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": false,
            "goggles": null,
            "gloves": null,
            "coat": null,
            "confidence": 0.0,
            "task_type": "unknown",
            "chemical_handling": false,
            "check_type": "ppe",
            "source": "ppe_precheck",
            "validation_error": "invalid_confidence"
          },
          {
            "person_id": "person_1",
            "gloves": false,
            "lab_coat": true,
            "safety_glasses": true,
            "confidence": 0.6,
            "check_type": "invalid",
            "source": "vlm_free_text",
            "validation_error": "invalid_check_type"
          }
        ],
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有各种实验器具和一个装有饮料的杯子。",
        "reagent_rechecked": false,
        "source_image": "synth_food_or_drink_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_04.jpg",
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
              "source": "vlm",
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
          "location": "前景中央",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg",
          "bbox_xyxy": [
            250.0,
            300.0,
            350.0,
            450.0
          ],
          "instance_id": "inst_b371c8b2659b7ae2",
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
              "location": "前景中央",
              "uncertainty": "",
              "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
              "evidence_chain": [
                {
                  "fact": "食品或饮料",
                  "source": "vlm",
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
              "source_image": "synth_food_or_drink_04.jpg"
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
              "source": "vlm",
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
          "location": "前景中央",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg",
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
              "location": "前景中央",
              "uncertainty": "",
              "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
              "evidence_chain": [
                {
                  "fact": "食品或饮料",
                  "source": "vlm",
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
              "source_image": "synth_food_or_drink_04.jpg"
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
          "confidence": 0.0,
          "status": "uncertain",
          "evidence": "PPE 预检查置信度不足，不能确认缺失",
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
                "body_visible": false,
                "goggles": null,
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
          "location": "左侧",
          "uncertainty": "置信度 0.00 低于阈值",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg",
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
              "confidence": 0.0,
              "evidence": "PPE 预检查置信度不足，不能确认缺失",
              "location": "左侧",
              "uncertainty": "置信度 0.00 低于阈值",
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
                    "body_visible": false,
                    "goggles": null,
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
              "source_image": "synth_food_or_drink_04.jpg"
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
          "evidence": "PPE 结论不是逐人专用预检查，不能确认缺失",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "vlm_free_text",
              "value": {
                "source": "vlm_free_text",
                "check_type": "invalid",
                "visible": null,
                "face_visible": null,
                "hands_visible": null,
                "body_visible": null,
                "goggles": null,
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "任务上下文",
              "source": "vlm_free_text",
              "value": {
                "task_type": null,
                "chemical_handling": null,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "第 2 人",
          "uncertainty": "需要 visible、身体部位可见性和 PPE 布尔值，不接受自由文本 VLM 结论",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg",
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
              "evidence": "PPE 结论不是逐人专用预检查，不能确认缺失",
              "location": "第 2 人",
              "uncertainty": "需要 visible、身体部位可见性和 PPE 布尔值，不接受自由文本 VLM 结论",
              "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
              "evidence_chain": [
                {
                  "fact": "逐人 PPE 预检查",
                  "source": "vlm_free_text",
                  "value": {
                    "source": "vlm_free_text",
                    "check_type": "invalid",
                    "visible": null,
                    "face_visible": null,
                    "hands_visible": null,
                    "body_visible": null,
                    "goggles": null,
                    "gloves": null,
                    "coat": null
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "vlm_free_text",
                  "value": {
                    "task_type": null,
                    "chemical_handling": null,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "synth_food_or_drink_04.jpg"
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
                "id": "2",
                "kind": "beaker with liquid",
                "location": "center left of the image",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center left of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg",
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
              "location": "center left of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "beaker with liquid",
                    "location": "center left of the image",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_food_or_drink_04.jpg"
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
                "kind": "test tube rack",
                "location": "right side of the image",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "right side of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg",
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
              "location": "right side of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "test tube rack",
                    "location": "right side of the image",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_food_or_drink_04.jpg"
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
