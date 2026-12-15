# 安全分析报告：synth_flammable_near_heat_03

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 10:53:57
- 处理耗时：43883 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，rejected 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.99
- 位置 / 来源帧：左上角 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 5 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| round_bottom_flask | 其他仪器 | 0.46 | 画面(48%,46%) | synth_flammable_near_heat_03.jpg | YOLO 检测到 round_bottom_flask |
| 加热板 | 加热与温控 | 0.99 | 圆底烧瓶下方 | synth_flammable_near_heat_03.jpg | 黑色平面，带有控制旋钮和电源线 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 中心 | synth_flammable_near_heat_03.jpg | 透明玻璃材质，底部为圆形，顶部有长颈和刻度 |
| 塑料离心管 | 玻璃与塑料器皿 | 0.99 | 右下角 | synth_flammable_near_heat_03.jpg | 透明塑料管，带盖子 |
| 量筒 | 玻璃与塑料器皿 | 0.99 | 左下角 | synth_flammable_near_heat_03.jpg | 白色圆柱形容器，带刻度和液体 |

### 未确认试剂容器

- 左上角：unidentified_reagent；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（34914 ms）：4 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_flammable_near_heat_03.jpg",
      "facts": {
        "items": [
          {
            "name": "round_bottom_flask",
            "category": "其他仪器",
            "confidence": 0.463,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 round_bottom_flask",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              325.0,
              403.9,
              552.5,
              766.0
            ],
            "bbox_norm_xyxy": [
              0.35832414553472985,
              0.315546875,
              0.6091510474090408,
              0.5984375
            ],
            "instance_id": "inst_70fc4bdda6ce53ba",
            "id": "inst_70fc4bdda6ce53ba",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 round_bottom_flask",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "source": "structured_fact",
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
            "instance_id": "inst_ab574ca307eabe58",
            "id": "inst_ab574ca307eabe58",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "圆底烧瓶下方",
            "evidence": "黑色平面，带有控制旋钮和电源线",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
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
            "instance_id": "inst_22e6878c78811128",
            "id": "inst_22e6878c78811128",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "黑色平面，带有控制旋钮和电源线",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "白色圆柱形容器，带刻度和液体",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              350.0,
              150.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.2734375,
              0.16538037486218302,
              0.390625
            ],
            "instance_id": "inst_33f7a3b4d0474c23",
            "id": "inst_33f7a3b4d0474c23",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色圆柱形容器，带刻度和液体",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "左上角",
            "evidence": "棕色瓶子，带盖子和标签",
            "source": "structured_fact",
            "label_text": "标签模糊不清",
            "inventory_id": "",
            "uncertainty": "unidentified_reagent；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              100.0,
              150.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.078125,
              0.16538037486218302,
              0.1953125
            ],
            "instance_id": "inst_4a3836cf510e3bf5",
            "id": "inst_4a3836cf510e3bf5",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "棕色瓶子，带盖子和标签",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "塑料离心管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右下角",
            "evidence": "透明塑料管，带盖子",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              450.0,
              450.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.4410143329658214,
              0.3515625,
              0.4961411245865491,
              0.390625
            ],
            "instance_id": "inst_ee05c1abea086086",
            "id": "inst_ee05c1abea086086",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明塑料管，带盖子",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "圆底烧瓶下方",
            "evidence": "黑色平面，带有控制旋钮和电源线",
            "id": "加热板",
            "source": "structured_fact",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "黑色平面，带有控制旋钮和电源线",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "白色圆柱形容器，带刻度和液体",
            "id": "量筒",
            "source": "structured_fact",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色圆柱形容器，带刻度和液体",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "inst_22e6878c78811128",
            "right_id": "inst_33f7a3b4d0474c23",
            "distance_cm": 10,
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
            "kind": "box",
            "location": "shelf",
            "confidence": 1,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "bottle",
            "location": "table",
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
        "ppe_checks": [],
        "reagent_checks": [
          {
            "item_id": "inst_4a3836cf510e3bf5",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "brown_bottle",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有各种化学实验设备和试剂。",
        "reagent_rechecked": false,
        "source_image": "synth_flammable_near_heat_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_03.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.99,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "structured_fact",
              "value": {
                "name": "未确认试剂",
                "location": "左上角"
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
                "confidence": 0.99
              }
            }
          ],
          "location": "左上角",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            50.0,
            100.0,
            150.0,
            250.0
          ],
          "instance_id": "inst_4a3836cf510e3bf5",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 0.99,
              "evidence": "逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整",
              "location": "左上角",
              "uncertainty": "",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "structured_fact",
                  "value": {
                    "name": "未确认试剂",
                    "location": "左上角"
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
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "box",
                "location": "shelf",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "shelf",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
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
              "location": "shelf",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "box",
                    "location": "shelf",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
                "id": "2",
                "kind": "bottle",
                "location": "table",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "table",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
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
              "location": "table",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "bottle",
                    "location": "table",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
