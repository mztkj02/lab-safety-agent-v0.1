# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 09:53:37
- 处理耗时：36466 ms
- 模型调用：4 次｜工具调用：0 次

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
- 置信度：0.90
- 位置 / 来源帧：右侧桌面上 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的未确认试剂与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 文件 | 其他仪器 | 0.90 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 堆叠的纸张 |
| 塑料瓶 | 其他仪器 | 0.80 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 白色塑料瓶，可能用于存放液体 |
| volumetric_pipette | 其他仪器 | 0.51 | 画面(49%,51%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 volumetric_pipette |
| 紧急洗眼器 | 安全与应急 | 0.45 | 画面(49%,47%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 eyewash |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 左侧玻璃箱内 | synth_flammable_near_heat_04.jpg | 蓝色液体 |

### 未确认试剂容器

- 左侧玻璃箱内：试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（29479 ms）：4 次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**（1 ms）：确认 2 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
            "name": "volumetric_pipette",
            "category": "其他仪器",
            "confidence": 0.514,
            "location": "画面(49%,51%)",
            "evidence": "YOLO 检测到 volumetric_pipette",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              40.3,
              30.3,
              857.0,
              1270.0
            ],
            "bbox_norm_xyxy": [
              0.0444321940463065,
              0.023671875000000002,
              0.9448732083792724,
              0.9921875
            ],
            "instance_id": "inst_97a21aafe0af9836",
            "id": "inst_97a21aafe0af9836",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.453,
            "location": "画面(49%,47%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              38.0,
              2.1,
              844.8,
              1200.2
            ],
            "bbox_norm_xyxy": [
              0.04189636163175303,
              0.0016406250000000002,
              0.9314222712238147,
              0.9376562500000001
            ],
            "instance_id": "inst_cdfccd2a3279c705",
            "id": "inst_cdfccd2a3279c705",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "YOLO 检测到 eyewash",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左侧玻璃箱内",
            "evidence": "蓝色液体",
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
            "instance_id": "inst_63ef1a2aaaebaea3",
            "id": "inst_63ef1a2aaaebaea3",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "蓝色液体",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "左侧玻璃箱内",
            "evidence": "点燃的火焰",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              250.0,
              250.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.1953125,
              0.2756339581036384,
              0.2734375
            ],
            "instance_id": "inst_fd79a99ed1afce03",
            "id": "inst_fd79a99ed1afce03",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "点燃的火焰",
            "inference": "",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "vlm_unconfirmed",
            "validation_error": "missing_confidence"
          },
          {
            "name": "文件",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "右侧桌面上",
            "evidence": "堆叠的纸张",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              550.0,
              300.0,
              650.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.6063947078280044,
              0.234375,
              0.7166482910694597,
              0.3125
            ],
            "instance_id": "inst_b09aecd3fd17f8fa",
            "id": "inst_b09aecd3fd17f8fa",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "堆叠的纸张",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "塑料瓶",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "右侧桌面上",
            "evidence": "白色塑料瓶，可能用于存放液体",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              300.0,
              500.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.234375,
              0.5512679162072768,
              0.3125
            ],
            "instance_id": "inst_ea94fa673bbed8b0",
            "id": "inst_ea94fa673bbed8b0",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料瓶，可能用于存放液体",
            "inference": "",
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_fd79a99ed1afce03",
            "right_id": "inst_ea94fa673bbed8b0",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_fd79a99ed1afce03",
            "right_id": "inst_b09aecd3fd17f8fa",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_fd79a99ed1afce03",
            "right_id": "inst_b09aecd3fd17f8fa",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
          },
          {
            "left_id": "inst_fd79a99ed1afce03",
            "right_id": "inst_ea94fa673bbed8b0",
            "distance_cm": 15,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 1.0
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
            "location": "右侧桌子边缘",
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
            "item_id": "inst_63ef1a2aaaebaea3",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "glass_box",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "实验室内有各种化学设备和材料，包括玻璃器皿、文件、塑料瓶和一个燃烧的火焰。",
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
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "工作中的未确认试剂与已确认易燃/可燃物塑料瓶相距 15 cm，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "塑料瓶",
                "kind": "其他仪器"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 15.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": true,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "structured_fact",
              "value": {
                "name": "塑料瓶",
                "hazard_class": "combustible",
                "source": "structured_fact",
                "verified": true
              }
            }
          ],
          "location": "右侧桌面上",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [
            450.0,
            300.0,
            500.0,
            400.0
          ],
          "instance_id": "inst_ea94fa673bbed8b0",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "confirmed",
              "severity": "high",
              "confidence": 0.8,
              "evidence": "工作中的未确认试剂与已确认易燃/可燃物塑料瓶相距 15 cm，同台面且无有效防火隔挡",
              "location": "右侧桌面上",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "塑料瓶",
                    "kind": "其他仪器"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 15.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": true,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "structured_fact",
                  "value": {
                    "name": "塑料瓶",
                    "hazard_class": "combustible",
                    "source": "structured_fact",
                    "verified": true
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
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
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "工作中的未确认试剂与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "文件",
                "kind": "其他仪器"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 10.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": true,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "structured_fact",
              "value": {
                "name": "文件",
                "hazard_class": "combustible",
                "source": "structured_fact",
                "verified": true
              }
            }
          ],
          "location": "右侧桌面上",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [
            550.0,
            300.0,
            650.0,
            400.0
          ],
          "instance_id": "inst_b09aecd3fd17f8fa",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "confirmed",
              "severity": "high",
              "confidence": 0.9,
              "evidence": "工作中的未确认试剂与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡",
              "location": "右侧桌面上",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "文件",
                    "kind": "其他仪器"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 10.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": true,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "structured_fact",
                  "value": {
                    "name": "文件",
                    "hazard_class": "combustible",
                    "source": "structured_fact",
                    "verified": true
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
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
                "id": "2",
                "kind": "文件和笔",
                "location": "右侧桌子边缘",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右侧桌子边缘",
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
              "location": "右侧桌子边缘",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "文件和笔",
                    "location": "右侧桌子边缘",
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
