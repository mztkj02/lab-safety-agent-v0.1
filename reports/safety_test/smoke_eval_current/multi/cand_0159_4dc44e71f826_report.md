# 安全分析报告：cand_0159_4dc44e71f826

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\person\cand_0159_4dc44e71f826.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:05:50
- 处理耗时：70304 ms
- 模型调用：7 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 1）
- 状态分布：confirmed 3，rejected 1
- 等级分布：high 1，medium 2，uncertain 1
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0159_4dc44e71f826.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：画面右侧可见点燃的本生灯（酒精灯/本生灯类热源），其附近台面上放置有纸张/文件，属于可燃物靠近热源。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FLAMMABLE_NEAR_HEAT']；案例 无
- 规则 ID：FOCUSED-DS-FLAMMABLE_NEAR_HEAT

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：右侧 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，实验区内未戴护目镜，且未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 3. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，实验区内未戴护目镜，且未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 玻璃器皿 | 其他仪器 | 0.80 | 中央偏右 | cand_0159_4dc44e71f826.jpg | 透明圆柱形容器，可能用于盛放液体 |
| lab_coat | 其他仪器 | 0.41 | 画面(76%,76%) | cand_0159_4dc44e71f826.jpg | YOLO 检测到 lab_coat |
| 烘箱 | 加热与温控 | 0.99 | 左侧 | cand_0159_4dc44e71f826.jpg | 白色设备，带圆形观察窗和控制面板 |

### 未确认试剂容器

- 中央偏右：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.78｜来源帧：cand_0159_4dc44e71f826.jpg
- **Empty**｜置信度 0.62｜来源帧：cand_0159_4dc44e71f826.jpg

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
- **场景感知 Agent**（45063 ms）：5 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - 结构化预检查补漏：flammable、spill、food
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**（1 ms）：确认 2 个，不确定 0 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "cand_0159_4dc44e71f826.jpg",
      "facts": {
        "items": [
          {
            "name": "lab_coat",
            "category": "其他仪器",
            "confidence": 0.407,
            "location": "画面(76%,76%)",
            "evidence": "YOLO 检测到 lab_coat",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              501.7,
              341.5,
              959.6,
              626.1
            ],
            "bbox_norm_xyxy": [
              0.5226041666666666,
              0.53359375,
              0.9995833333333334,
              0.97828125
            ],
            "instance_id": "inst_f0162723563009d5",
            "id": "inst_f0162723563009d5",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              501.7,
              341.5,
              959.6,
              626.1
            ],
            "observation": "YOLO 检测到 lab_coat",
            "inference": ""
          },
          {
            "name": "烘箱",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "左侧",
            "evidence": "白色设备，带圆形观察窗和控制面板",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_1189ad1017158265",
            "id": "inst_1189ad1017158265",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "白色设备，带圆形观察窗和控制面板",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.7,
            "location": "中央偏右",
            "evidence": "火焰正在燃烧",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_d8739d9d0abd9d8a",
            "id": "inst_d8739d9d0abd9d8a",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "火焰正在燃烧",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "玻璃器皿",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "中央偏右",
            "evidence": "透明圆柱形容器，可能用于盛放液体",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_d5ab5269b43b6438",
            "id": "inst_d5ab5269b43b6438",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明圆柱形容器，可能用于盛放液体",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "酒精灯",
            "category": "heat_source",
            "confidence": 0.99,
            "location": "中央偏右",
            "evidence": "火焰正在燃烧",
            "active": true,
            "id": "酒精灯",
            "source": "structured_fact",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "火焰正在燃烧",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "inst_f0162723563009d5",
            "right_id": "inst_d8739d9d0abd9d8a",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_d8739d9d0abd9d8a",
            "right_id": "inst_d5ab5269b43b6438",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "酒精灯",
            "right_id": "inst_d8739d9d0abd9d8a",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "酒精灯",
            "right_id": "inst_d5ab5269b43b6438",
            "distance_cm": 20,
            "distance_verified": true,
            "same_surface": true,
            "protective Barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "inst_1189ad1017158265",
            "right_id": "inst_d8739d9d0abd9d8a",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "inst_1189ad1017158265",
            "right_id": "inst_d5ab5269b43b6438",
            "distance_cm": 20,
            "distance_verified": true,
            "same_surface": false,
            "protective Barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "烤箱",
            "location": "左侧",
            "confidence": 0.9,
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
            "location": "左侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 0.8,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "右侧",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 0.8,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "inst_d8739d9d0abd9d8a",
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
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "两名穿着白大褂的人在一个实验室环境中进行实验。",
        "reagent_rechecked": false,
        "source_image": "cand_0159_4dc44e71f826.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0159_4dc44e71f826.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套",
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
                "coat": true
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
          "location": "右侧",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0159_4dc44e71f826.jpg",
          "bbox_xyxy": [],
          "instance_id": "person_2",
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
              "confidence": 0.8,
              "evidence": "第 2 人清晰可见，实验区内未戴护目镜，且未戴手套",
              "location": "右侧",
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
                    "coat": true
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
              "source_image": "cand_0159_4dc44e71f826.jpg"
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
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，实验区内未戴护目镜，且未戴手套",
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
                "coat": true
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
          "location": "左侧",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0159_4dc44e71f826.jpg",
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
              "confidence": 0.8,
              "evidence": "第 1 人清晰可见，实验区内未戴护目镜，且未戴手套",
              "location": "左侧",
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
                    "coat": true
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
              "source_image": "cand_0159_4dc44e71f826.jpg"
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
                "kind": "烤箱",
                "location": "左侧",
                "confidence": 0.9,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0159_4dc44e71f826.jpg",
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
              "location": "左侧",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "烤箱",
                    "location": "左侧",
                    "confidence": 0.9,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0159_4dc44e71f826.jpg"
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
