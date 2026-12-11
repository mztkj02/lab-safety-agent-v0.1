# 安全分析报告：synth_flammable_near_heat_03

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-11 18:18:13
- 处理耗时：44856 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 2，rejected 1，uncertain 1
- 等级分布：medium 2，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：右侧 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且标签区域可见、检查完整、无 GHS 反证
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 3. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 5 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料瓶 | 其他仪器 | 0.60 | 右侧 | synth_flammable_near_heat_03.jpg | 白色塑料材质，带红色盖子和标签 |
| vessel | 其他仪器 | 0.48 | 画面(48%,46%) | synth_flammable_near_heat_03.jpg | YOLO 检测到 vessel |
| 加热板 | 加热与温控 | 0.99 | 圆底烧瓶下方 | synth_flammable_near_heat_03.jpg | 黑色平面，带有控制旋钮和电源线 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 中心 | synth_flammable_near_heat_03.jpg | 透明玻璃材质，底部为圆形，顶部有长颈和刻度 |
| 量筒 | 玻璃与塑料器皿 | 0.99 | 左下角 | synth_flammable_near_heat_03.jpg | 白色塑料材质，带刻度和液体 |

### 未确认试剂容器

- 左侧：标签文字无法辨认；试剂名称未经 OCR 标签或登记表确认


## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（34014 ms）：4 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：ppe、reagent、flammable、spill
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**（2 ms）：确认 2 个，不确定 1 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.483,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "bbox_norm_xyxy": [
              0.35622932745314223,
              0.31796875,
              0.6113561190738699,
              0.601484375
            ],
            "instance_id": "inst_d3acfdcb35bbaaa9",
            "id": "inst_d3acfdcb35bbaaa9",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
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
            "instance_id": "inst_ab574ca307eabe58",
            "id": "inst_ab574ca307eabe58",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              150.0,
              400.0,
              350.0
            ],
            "observation": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "圆底烧瓶下方",
            "evidence": "黑色平面，带有控制旋钮和电源线",
            "source": "vlm",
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
            "bbox": [
              250.0,
              300.0,
              350.0,
              450.0
            ],
            "observation": "黑色平面，带有控制旋钮和电源线",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "白色塑料材质，带刻度和液体",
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
              400.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.234375,
              0.16538037486218302,
              0.3125
            ],
            "instance_id": "inst_5b7f47279a95c887",
            "id": "inst_5b7f47279a95c887",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              50.0,
              300.0,
              150.0,
              400.0
            ],
            "observation": "白色塑料材质，带刻度和液体",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.8,
            "location": "左侧",
            "evidence": "棕色液体，带盖子的瓶子",
            "source": "vlm_unconfirmed",
            "label_text": "不清晰",
            "inventory_id": "",
            "uncertainty": "标签文字无法辨认；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              200.0,
              200.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.11025358324145534,
              0.15625,
              0.2205071664829107,
              0.234375
            ],
            "instance_id": "inst_652cabae750d9546",
            "id": "inst_652cabae750d9546",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "棕色液体，带盖子的瓶子",
            "inference": ""
          },
          {
            "name": "塑料瓶",
            "category": "其他仪器",
            "confidence": 0.6,
            "location": "右侧",
            "evidence": "白色塑料材质，带红色盖子和标签",
            "source": "vlm",
            "label_text": "不清晰",
            "inventory_id": "",
            "uncertainty": "具体用途不明；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              400.0,
              100.0,
              500.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.4410143329658214,
              0.078125,
              0.5512679162072768,
              0.234375
            ],
            "instance_id": "inst_e1dc5f375d2c0639",
            "id": "inst_e1dc5f375d2c0639",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料材质，带红色盖子和标签",
            "inference": ""
          },
          {
            "id": "heat_source_1",
            "name": "加热板",
            "kind": "加热与温控",
            "evidence": "黑色平面，带有控制旋钮和电源线",
            "confidence": 0.9,
            "source": "structured_fact",
            "class_id": "",
            "category": "加热与温控",
            "bbox": [],
            "location": "画面(50%,50%)",
            "observation": "黑色平面，带有控制旋钮和电源线",
            "inference": "",
            "is_heat_source": true,
            "active": true,
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_652cabae750d9546",
            "right_id": "inst_22e6878c78811128",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          },
          {
            "left_id": "inst_e1dc5f375d2c0639",
            "right_id": "inst_22e6878c78811128",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.6
          },
          {
            "left_id": "heat_source_1",
            "right_id": "inst_652cabae750d9546",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 1.0
          }
        ],
        "spills": [],
        "obstructions": [],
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
            "item_id": "inst_652cabae750d9546",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "侧面",
            "confidence": 0.8
          },
          {
            "item_id": "inst_652cabae750d9546",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "桌面",
            "confidence": 1.0
          },
          {
            "item_id": "inst_e1dc5f375d2c0639",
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
            "confidence": 1.0
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有各种化学实验设备和试剂。",
        "source_image": "synth_flammable_near_heat_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_03.jpg",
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
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": null
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "塑料瓶",
                "kind": "其他仪器"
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
                "name": "塑料瓶",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "右侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            400.0,
            100.0,
            500.0,
            300.0
          ],
          "instance_id": "inst_e1dc5f375d2c0639",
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
              "location": "右侧",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "vlm",
                  "value": {
                    "name": "加热板",
                    "active": null
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "vlm",
                  "value": {
                    "name": "塑料瓶",
                    "kind": "其他仪器"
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
                    "name": "塑料瓶",
                    "hazard_class": "combustible",
                    "source": "vlm",
                    "verified": false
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
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "kind": "试剂"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 0.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": true,
                "directly_adjacent": true,
                "contact_inferred_distance": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "",
                "source": "vlm_unconfirmed",
                "verified": false
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            100.0,
            200.0,
            200.0,
            300.0
          ],
          "instance_id": "inst_652cabae750d9546",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
              "location": "左侧",
              "uncertainty": "未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "加热板",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "kind": "试剂"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 0.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": true,
                    "directly_adjacent": true,
                    "contact_inferred_distance": false
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "hazard_class": "",
                    "source": "vlm_unconfirmed",
                    "verified": false
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": null
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "kind": "试剂"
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
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "",
                "source": "vlm_unconfirmed",
                "verified": false
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            100.0,
            200.0,
            200.0,
            300.0
          ],
          "instance_id": "inst_652cabae750d9546",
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
              "location": "左侧",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "vlm",
                  "value": {
                    "name": "加热板",
                    "active": null
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "kind": "试剂"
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
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "hazard_class": "",
                    "source": "vlm_unconfirmed",
                    "verified": false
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
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm",
              "value": {
                "name": "塑料瓶",
                "location": "右侧"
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
                "confidence": 1.0
              }
            }
          ],
          "location": "右侧",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            400.0,
            100.0,
            500.0,
            300.0
          ],
          "instance_id": "inst_e1dc5f375d2c0639",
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
              "confidence": 1.0,
              "evidence": "逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整",
              "location": "右侧",
              "uncertainty": "",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm",
                  "value": {
                    "name": "塑料瓶",
                    "location": "右侧"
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
                    "confidence": 1.0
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
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且标签区域可见、检查完整、无 GHS 反证",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "左侧"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "missing",
                "label_check_complete": true,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 1.0
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [
            100.0,
            200.0,
            200.0,
            300.0
          ],
          "instance_id": "inst_652cabae750d9546",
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
              "confidence": 1.0,
              "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且标签区域可见、检查完整、无 GHS 反证",
              "location": "左侧",
              "uncertainty": "",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "左侧"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "missing",
                    "label_check_complete": true,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 1.0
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
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
