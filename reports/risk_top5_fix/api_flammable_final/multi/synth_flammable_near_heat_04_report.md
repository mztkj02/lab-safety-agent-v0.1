# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-11 18:46:43
- 处理耗时：54246 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：rejected 5
- 等级分布：uncertain 5
- 需人工优先复核：5 条
- Agent 意见分歧：5 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 文件 | 其他仪器 | 0.90 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 一堆纸张和笔 |
| 塑料瓶 | 其他仪器 | 0.80 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 白色塑料瓶，可能用于存放液体 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 左侧玻璃箱内 | synth_flammable_near_heat_04.jpg | 蓝色液体装满底部呈圆形的透明瓶子 |

### 未确认试剂容器

- 左侧玻璃箱内：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（40438 ms）：4 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项补漏
  - 结构化预检查补漏：ppe、reagent、spill
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 0 个，驳回误报 5 个，与风险分析 Agent 存在 5 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
            "category": "其他仪器",
            "confidence": 0.532,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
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
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "yolo"
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左侧玻璃箱内",
            "evidence": "蓝色液体装满底部呈圆形的透明瓶子",
            "source": "vlm",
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
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "蓝色液体装满底部呈圆形的透明瓶子",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "vlm"
          },
          {
            "name": "未确认试剂",
            "category": "heat_source",
            "confidence": 1.0,
            "location": "左侧玻璃箱内",
            "evidence": "点燃的火焰位于玻璃箱内部",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              400.0,
              250.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.3125,
              0.2756339581036384,
              0.390625
            ],
            "instance_id": "inst_351e83c54f4f72c1",
            "id": "inst_351e83c54f4f72c1",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "点燃的火焰位于玻璃箱内部",
            "inference": "",
            "active": true,
            "hazard_class": "",
            "identity_source": "vlm_unconfirmed"
          },
          {
            "name": "文件",
            "category": "combustible",
            "confidence": 1.0,
            "location": "右侧桌面上",
            "evidence": "一堆纸张和笔",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              200.0,
              500.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.4410143329658214,
              0.15625,
              0.5512679162072768,
              0.234375
            ],
            "instance_id": "inst_97cff946ca994b64",
            "id": "inst_97cff946ca994b64",
            "class_id": "",
            "kind": "combustible",
            "bbox": [],
            "observation": "一堆纸张和笔",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "structured_fact",
            "material": "paper"
          },
          {
            "name": "塑料瓶",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "右侧桌面上",
            "evidence": "白色塑料瓶，可能用于存放液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              350.0,
              300.0,
              450.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.38588754134509373,
              0.234375,
              0.4961411245865491,
              0.3125
            ],
            "instance_id": "inst_9ef8c351800cd5ac",
            "id": "inst_9ef8c351800cd5ac",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料瓶，可能用于存放液体",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "vlm"
          }
        ],
        "relations": [
          {
            "left_id": "inst_351e83c54f4f72c1",
            "right_id": "inst_d9b674163e33fadf",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_351e83c54f4f72c1",
            "right_id": "inst_97cff946ca994b64",
            "distance_cm": 10,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.5
          }
        ],
        "spills": [
          {
            "id": "none",
            "kind": "none",
            "location": "none",
            "confidence": 0,
            "liquid_visible": false,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          }
        ],
        "obstructions": [
          {
            "id": "1",
            "kind": "实验设备",
            "location": "左侧玻璃柜内",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false
          },
          {
            "id": "2",
            "kind": "文件和笔",
            "location": "右侧桌面",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false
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
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "container",
            "confidence": 0.99
          },
          {
            "item_id": "inst_351e83c54f4f72c1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "container",
            "confidence": 0.99
          },
          {
            "item_id": "inst_d9b674163e33fadf",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing/detached",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "inside glass box",
            "confidence": 0.9
          }
        ],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "实验室中有各种化学设备和材料。",
        "reagent_rechecked": true,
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
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "热源与候选易燃物明确不在同一台面",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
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
                "kind": "combustible"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 10.0,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": true,
                "touching": false,
                "directly_adjacent": false,
                "contact_inferred_distance": false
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
            400.0,
            200.0,
            500.0,
            300.0
          ],
          "instance_id": "inst_97cff946ca994b64",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "热源与候选易燃物明确不在同一台面",
              "location": "右侧桌面上",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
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
                    "kind": "combustible"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 10.0,
                    "distance_verified": false,
                    "same_surface": false,
                    "protective_barrier": true,
                    "touching": false,
                    "directly_adjacent": false,
                    "contact_inferred_distance": false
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
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "热源与候选易燃物明确不在同一台面",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "未确认试剂",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "圆底烧瓶",
                "kind": "玻璃与塑料器皿"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false,
                "contact_inferred_distance": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "圆底烧瓶",
                "hazard_class": "",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "左侧玻璃箱内",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [
            50.0,
            300.0,
            150.0,
            450.0
          ],
          "instance_id": "inst_d9b674163e33fadf",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "热源与候选易燃物明确不在同一台面",
              "location": "左侧玻璃箱内",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "未确认试剂",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "vlm",
                  "value": {
                    "name": "圆底烧瓶",
                    "kind": "玻璃与塑料器皿"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": null,
                    "distance_verified": false,
                    "same_surface": false,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": false,
                    "contact_inferred_distance": false
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "vlm",
                  "value": {
                    "name": "圆底烧瓶",
                    "hazard_class": "",
                    "source": "vlm",
                    "verified": false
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
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "none",
                "kind": "none",
                "location": "none",
                "confidence": 0,
                "liquid_visible": false,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "none",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [],
          "instance_id": "none",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "观测明确看不到液体",
              "location": "none",
              "uncertainty": "",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "none",
                    "kind": "none",
                    "location": "none",
                    "confidence": 0,
                    "liquid_visible": false,
                    "bounded": false,
                    "reflection_only": false,
                    "contained": false,
                    "leaking": false,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolated": false,
                    "warning_sign": false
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
              "source": "structured_fact",
              "value": {
                "id": "2",
                "kind": "文件和笔",
                "location": "右侧桌面",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false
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
                  "source": "structured_fact",
                  "value": {
                    "id": "2",
                    "kind": "文件和笔",
                    "location": "右侧桌面",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false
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
              "source": "structured_fact",
              "value": {
                "id": "1",
                "kind": "实验设备",
                "location": "左侧玻璃柜内",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false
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
                  "source": "structured_fact",
                  "value": {
                    "id": "1",
                    "kind": "实验设备",
                    "location": "左侧玻璃柜内",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false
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
