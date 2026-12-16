# 安全分析报告：cand_0154_aacb99fbd2e3

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\person\cand_0154_aacb99fbd2e3.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:27:49
- 处理耗时：62796 ms
- 模型调用：4 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，rejected 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0154_aacb99fbd2e3.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：前景人员正在用移液器操作，双手戴白色手套，穿白色实验服，戴蓝色口罩，未见护目镜。；后方人员站在操作者旁观看，穿白色实验服，戴蓝色口罩，未见护目镜；手部未露出，无法判断是否戴手套。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-PPE_MISSING']；案例 无
- 规则 ID：FOCUSED-DS-PPE_MISSING

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 5 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.80 | 桌面上 | cand_0154_aacb99fbd2e3.jpg | 白色设备，带有多孔接口，可能为气体发生器或加湿器 |
| 其他仪器 | 其他仪器 | 0.70 | 桌面上 | cand_0154_aacb99fbd2e3.jpg | 透明瓶子，带盖子，可能为试剂瓶 |
| biosafety_cabinet | 其他仪器 | 0.30 | 画面(94%,75%) | cand_0154_aacb99fbd2e3.jpg | YOLO 检测到 biosafety_cabinet |
| biosafety_cabinet | 其他仪器 | 0.27 | 画面(50%,51%) | cand_0154_aacb99fbd2e3.jpg | YOLO 检测到 biosafety_cabinet |
| 移液枪 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0154_aacb99fbd2e3.jpg | 手持设备，用于精确液体转移 |
| 移液管 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0154_aacb99fbd2e3.jpg | 细长玻璃管，带有胶帽，用于吸取和转移少量液体 |
| 试管 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0154_aacb99fbd2e3.jpg | 圆柱形容器，用于盛装和反应小量液体或固体 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.26｜来源帧：cand_0154_aacb99fbd2e3.jpg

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
- **场景感知 Agent**（24687 ms）：3 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：flammable、spill、food
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "cand_0154_aacb99fbd2e3.jpg",
      "facts": {
        "items": [
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.296,
            "location": "画面(94%,75%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              841.8,
              388.5,
              959.5,
              567.8
            ],
            "bbox_norm_xyxy": [
              0.876875,
              0.60703125,
              0.9994791666666667,
              0.8871874999999999
            ],
            "instance_id": "inst_bef5e4a96aa08a45",
            "id": "inst_bef5e4a96aa08a45",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              841.8,
              388.5,
              959.5,
              567.8
            ],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          },
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.267,
            "location": "画面(50%,51%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              10.4,
              26.0,
              958.5,
              624.3
            ],
            "bbox_norm_xyxy": [
              0.010833333333333334,
              0.040625,
              0.9984375,
              0.9754687499999999
            ],
            "instance_id": "inst_59249096e593857c",
            "id": "inst_59249096e593857c",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              10.4,
              26.0,
              958.5,
              624.3
            ],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "手持设备，用于精确液体转移",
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
              0.20833333333333334,
              0.46875,
              0.2604166666666667,
              0.546875
            ],
            "instance_id": "inst_9d8f539360fafad3",
            "id": "inst_9d8f539360fafad3",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              300.0,
              250.0,
              350.0
            ],
            "observation": "手持设备，用于精确液体转移",
            "inference": ""
          },
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "细长玻璃管，带有胶帽，用于吸取和转移少量液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              400.0,
              180.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.15625,
              0.625,
              0.1875,
              0.703125
            ],
            "instance_id": "inst_2cc29c47e63a951a",
            "id": "inst_2cc29c47e63a951a",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              150.0,
              400.0,
              180.0,
              450.0
            ],
            "observation": "细长玻璃管，带有胶帽，用于吸取和转移少量液体",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "圆柱形容器，用于盛装和反应小量液体或固体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              500.0,
              330.0,
              550.0
            ],
            "bbox_norm_xyxy": [
              0.3125,
              0.78125,
              0.34375,
              0.859375
            ],
            "instance_id": "inst_a9d4c6d005b39adf",
            "id": "inst_a9d4c6d005b39adf",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              300.0,
              500.0,
              330.0,
              550.0
            ],
            "observation": "圆柱形容器，用于盛装和反应小量液体或固体",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "桌面上",
            "evidence": "白色设备，带有多孔接口，可能为气体发生器或加湿器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              600.0,
              150.0,
              650.0
            ],
            "bbox_norm_xyxy": [
              0.10416666666666667,
              0.9375,
              0.15625,
              1.0
            ],
            "instance_id": "inst_508551368c5dd853",
            "id": "inst_508551368c5dd853",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              100.0,
              600.0,
              150.0,
              650.0
            ],
            "observation": "白色设备，带有多孔接口，可能为气体发生器或加湿器",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "桌面上",
            "evidence": "透明瓶子，带盖子，可能为试剂瓶",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              700.0,
              450.0,
              750.0
            ],
            "bbox_norm_xyxy": [
              0.4166666666666667,
              1.0,
              0.46875,
              1.0
            ],
            "instance_id": "inst_f80de9cdf6de01a2",
            "id": "inst_f80de9cdf6de01a2",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              400.0,
              700.0,
              450.0,
              750.0
            ],
            "observation": "透明瓶子，带盖子，可能为试剂瓶",
            "inference": ""
          },
          {
            "id": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.267,
            "location": "画面(50%,51%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "class_id": "",
            "name": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "paper box",
            "location": "on the right side of the table near the window",
            "confidence": 1.0,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "bottle",
            "location": "on the left side of the table near the computer",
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面(30%,50%)",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 0.8,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "画面(20%,60%)",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 0.8,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "inst_9d8f539360fafad3",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.99
          },
          {
            "item_id": "inst_2cc29c47e63a951a",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.99
          },
          {
            "item_id": "inst_a9d4c6d005b39adf",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.99
          },
          {
            "item_id": "inst_508551368c5dd853",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.8
          },
          {
            "item_id": "inst_f80de9cdf6de01a2",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.7
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "两名穿着白大褂、戴着口罩和手套的人在实验室工作。",
        "reagent_rechecked": false,
        "source_image": "cand_0154_aacb99fbd2e3.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0154_aacb99fbd2e3.jpg",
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
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "2",
                "kind": "bottle",
                "location": "on the left side of the table near the computer",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "on the left side of the table near the computer",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0154_aacb99fbd2e3.jpg",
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
              "evidence": "该物品明确不构成通道阻塞",
              "location": "on the left side of the table near the computer",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "bottle",
                    "location": "on the left side of the table near the computer",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0154_aacb99fbd2e3.jpg"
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
                "kind": "paper box",
                "location": "on the right side of the table near the window",
                "confidence": 1.0,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "on the right side of the table near the window",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0154_aacb99fbd2e3.jpg",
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
              "location": "on the right side of the table near the window",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "paper box",
                    "location": "on the right side of the table near the window",
                    "confidence": 1.0,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0154_aacb99fbd2e3.jpg"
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
