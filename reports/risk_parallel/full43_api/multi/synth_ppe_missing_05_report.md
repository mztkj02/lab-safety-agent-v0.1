# 安全分析报告：synth_ppe_missing_05

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_ppe_missing_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-12 19:04:10
- 处理耗时：33463 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 1，rejected 2，uncertain 1
- 等级分布：medium 1，uncertain 3
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：实验室中央 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：设备顶部 / unknown
- 时间维度：单帧图像输入
- 证据：没有可见标签或字迹证据，不能据容器外观认定标签无法辨认
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要标签/字迹的可见证据或二次裁剪复核；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 3 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| screw_top_glass_bottle | 其他仪器 | 0.48 | 画面(72%,52%) | synth_ppe_missing_05.jpg | YOLO 检测到 screw_top_glass_bottle |
| screw_top_glass_bottle | 其他仪器 | 0.36 | 画面(77%,53%) | synth_ppe_missing_05.jpg | YOLO 检测到 screw_top_glass_bottle |
| screw_top_glass_bottle | 其他仪器 | 0.33 | 画面(67%,52%) | synth_ppe_missing_05.jpg | YOLO 检测到 screw_top_glass_bottle |
| 移液枪 | 玻璃与塑料器皿 | 0.99 | 人物手中 | synth_ppe_missing_05.jpg | 人物手持移液枪进行操作 |

### 未确认试剂容器

- 设备顶部：标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认
- 设备顶部：标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认
- 设备顶部：标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（23026 ms）：2 次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
- **风险分析 Agent**：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 1 个，不确定 3 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_ppe_missing_05.jpg",
      "facts": {
        "items": [
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.481,
            "location": "画面(72%,52%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              626.8,
              618.0,
              672.5,
              725.5
            ],
            "bbox_norm_xyxy": [
              0.691069459757442,
              0.4828125,
              0.7414553472987873,
              0.566796875
            ],
            "instance_id": "inst_6505e7a926ecac0a",
            "id": "inst_6505e7a926ecac0a",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.358,
            "location": "画面(77%,53%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              671.0,
              616.2,
              724.3,
              730.9
            ],
            "bbox_norm_xyxy": [
              0.7398015435501654,
              0.48140625000000004,
              0.7985667034178611,
              0.571015625
            ],
            "instance_id": "inst_17933e1d3b1d0484",
            "id": "inst_17933e1d3b1d0484",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.325,
            "location": "画面(67%,52%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              587.9,
              617.0,
              628.8,
              721.4
            ],
            "bbox_norm_xyxy": [
              0.648180815876516,
              0.48203125,
              0.6932745314222711,
              0.56359375
            ],
            "instance_id": "inst_01f4565efc0e0d10",
            "id": "inst_01f4565efc0e0d10",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "人物手中",
            "evidence": "人物手持移液枪进行操作",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              300.0,
              250.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.234375,
              0.2756339581036384,
              0.2734375
            ],
            "instance_id": "inst_d6ce4eb7bedee3fb",
            "id": "inst_d6ce4eb7bedee3fb",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              300.0,
              250.0,
              350.0
            ],
            "observation": "人物手持移液枪进行操作",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.9,
            "location": "设备顶部",
            "evidence": "几个棕色的瓶子排列在设备的顶部",
            "source": "vlm_unconfirmed",
            "label_text": "标签不清晰",
            "inventory_id": "",
            "uncertainty": "标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              500.0,
              150.0,
              550.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.5512679162072768,
              0.1171875,
              0.6063947078280044,
              0.15625
            ],
            "instance_id": "inst_49b521515262c4ab",
            "id": "inst_49b521515262c4ab",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              500.0,
              150.0,
              550.0,
              200.0
            ],
            "observation": "几个棕色的瓶子排列在设备的顶部",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.8,
            "location": "设备顶部",
            "evidence": "几个透明的瓶子排列在设备的顶部",
            "source": "vlm_unconfirmed",
            "label_text": "标签不清晰",
            "inventory_id": "",
            "uncertainty": "标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              150.0,
              450.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.4410143329658214,
              0.1171875,
              0.4961411245865491,
              0.15625
            ],
            "instance_id": "inst_d26cf0baec816699",
            "id": "inst_d26cf0baec816699",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              400.0,
              150.0,
              450.0,
              200.0
            ],
            "observation": "几个透明的瓶子排列在设备的顶部",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.7,
            "location": "设备顶部",
            "evidence": "几个白色的瓶子排列在设备的顶部",
            "source": "vlm_unconfirmed",
            "label_text": "标签不清晰",
            "inventory_id": "",
            "uncertainty": "标签不清晰，无法确定具体内容；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              600.0,
              150.0,
              650.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.6615214994487321,
              0.1171875,
              0.7166482910694597,
              0.15625
            ],
            "instance_id": "inst_3ad256aa378c3898",
            "id": "inst_3ad256aa378c3898",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              600.0,
              150.0,
              650.0,
              200.0
            ],
            "observation": "几个白色的瓶子排列在设备的顶部",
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
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "roll of paper towels",
            "location": "right side of the image, next to the bench",
            "confidence": 1,
            "obstructs": true,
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
            "location": "实验室中央",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "inst_49b521515262c4ab",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "设备顶部",
            "confidence": 0.9
          },
          {
            "item_id": "inst_d26cf0baec816699",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "设备顶部",
            "confidence": 0.8
          },
          {
            "item_id": "inst_3ad256aa378c3898",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "设备顶部",
            "confidence": 0.7
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "一名男性在实验室中使用移液枪操作。",
        "reagent_rechecked": false,
        "source_image": "synth_ppe_missing_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_05.jpg",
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
                "task_type": "chemical_handling",
                "chemical_handling": null,
                "context": "chemical",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "实验室中央",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_05.jpg",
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
              "confidence": 1.0,
              "evidence": "第 1 人清晰可见，实验区内未戴护目镜，且未戴手套、实验服",
              "location": "实验室中央",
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
                    "chemical_handling": null,
                    "context": "chemical",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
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
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "设备顶部"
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
                "confidence": 0.9
              }
            }
          ],
          "location": "设备顶部",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_05.jpg",
          "bbox_xyxy": [
            500.0,
            150.0,
            550.0,
            200.0
          ],
          "instance_id": "inst_49b521515262c4ab",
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
              "location": "设备顶部",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "设备顶部"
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
                    "confidence": 0.9
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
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
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "设备顶部"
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
          "location": "设备顶部",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_05.jpg",
          "bbox_xyxy": [
            400.0,
            150.0,
            450.0,
            200.0
          ],
          "instance_id": "inst_d26cf0baec816699",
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
              "location": "设备顶部",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "设备顶部"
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
              "source_image": "synth_ppe_missing_05.jpg"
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
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "设备顶部"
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
                "confidence": 0.7
              }
            }
          ],
          "location": "设备顶部",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_05.jpg",
          "bbox_xyxy": [
            600.0,
            150.0,
            650.0,
            200.0
          ],
          "instance_id": "inst_3ad256aa378c3898",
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
              "location": "设备顶部",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "设备顶部"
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
                    "confidence": 0.7
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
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
                "id": "1",
                "kind": "bench",
                "location": "left side of the image",
                "confidence": 1,
                "obstructs": true,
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
          "source_image": "synth_ppe_missing_05.jpg",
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
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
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
                "id": "2",
                "kind": "roll of paper towels",
                "location": "right side of the image, next to the bench",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "right side of the image, next to the bench",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_05.jpg",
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
              "location": "right side of the image, next to the bench",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "roll of paper towels",
                    "location": "right side of the image, next to the bench",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_05.jpg"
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
