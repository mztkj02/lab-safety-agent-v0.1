# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 09:36:10
- 处理耗时：37126 ms
- 模型调用：6 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 1）
- 状态分布：confirmed 1，rejected 3，uncertain 1
- 等级分布：high 1，uncertain 4
- 需人工优先复核：3 条
- Agent 意见分歧：3 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：画面(80%,60%) / unknown
- 时间维度：单帧图像输入
- 证据：工作中的酒精灯与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左下角绿色瓶子 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：与易燃近热风险合并复核，标签问题不单独升级为 reagent positive；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 5 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料瓶 | 其他仪器 | 0.99 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 白色塑料材质，带把手 |
| 玻璃器皿 | 其他仪器 | 0.99 | 左侧玻璃柜内 | synth_flammable_near_heat_04.jpg | 透明玻璃材质，内部有蓝色液体 |
| 文件 | 其他仪器 | 0.80 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 堆叠的纸张 |
| volumetric_pipette | 其他仪器 | 0.51 | 画面(49%,51%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 volumetric_pipette |
| 紧急洗眼器 | 安全与应急 | 0.45 | 画面(49%,47%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 eyewash |

### 未确认试剂容器

- 中间玻璃柜内：试剂名称未经 OCR 标签或登记表确认
- 左下角绿色瓶子：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（29840 ms）：6 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：ppe、reagent、spill
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 1 个，不确定 1 个，驳回误报 3 个，与风险分析 Agent 存在 3 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
            "source": "yolo",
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
            "bbox": [
              40.3,
              30.3,
              857.0,
              1270.0
            ],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": ""
          },
          {
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.453,
            "location": "画面(49%,47%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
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
            "bbox": [
              38.0,
              2.1,
              844.8,
              1200.2
            ],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "玻璃器皿",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧玻璃柜内",
            "evidence": "透明玻璃材质，内部有蓝色液体",
            "source": "vlm",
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
            "observation": "透明玻璃材质，内部有蓝色液体",
            "inference": ""
          },
          {
            "name": "酒精灯",
            "category": "heat_source",
            "confidence": 0.99,
            "location": "画面(50%,40%)",
            "evidence": "点燃的火焰",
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
            "kind": "heat_source",
            "bbox": [],
            "observation": "点燃的火焰",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "塑料瓶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右侧桌面上",
            "evidence": "白色塑料材质，带把手",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_7eee85aed71dbd74",
            "id": "inst_7eee85aed71dbd74",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料材质，带把手",
            "inference": ""
          },
          {
            "name": "文件",
            "category": "combustible",
            "confidence": 0.8,
            "location": "画面(80%,60%)",
            "evidence": "堆叠的纸张",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_681275b7c6aa4128",
            "id": "inst_681275b7c6aa4128",
            "class_id": "",
            "kind": "combustible",
            "bbox": [],
            "observation": "堆叠的纸张",
            "inference": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.0,
            "location": "左下角绿色瓶子",
            "evidence": "绿色瓶子，标签不可见",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_532f648c11cffea1",
            "id": "inst_532f648c11cffea1",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "绿色瓶子，标签不可见",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "inst_d8739d9d0abd9d8a",
            "right_id": "inst_7eee85aed71dbd74",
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
            "right_id": "inst_681275b7c6aa4128",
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
            "right_id": "inst_681275b7c6aa4128",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.9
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
            "location": "右侧桌面",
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
            "item_id": "inst_d5ab5269b43b6438",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 0.99
          },
          {
            "item_id": "inst_532f648c11cffea1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 0.99
          },
          {
            "item_id": "inst_532f648c11cffea1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing/detached",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "left corner of the image",
            "confidence": 0.9
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有各种化学设备和材料，包括玻璃器皿、塑料瓶、文件和一个燃烧的蜡烛。",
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
                "name": "酒精灯",
                "active": true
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
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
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
          "location": "右侧桌面上",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_7eee85aed71dbd74",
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
                    "name": "酒精灯",
                    "active": true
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
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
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
          "severity": "high",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "工作中的酒精灯与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "酒精灯",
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
          "location": "画面(80%,60%)",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_681275b7c6aa4128",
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
              "evidence": "工作中的酒精灯与已确认易燃/可燃物文件相距 10 cm，同台面且无有效防火隔挡",
              "location": "画面(80%,60%)",
              "uncertainty": "",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "酒精灯",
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
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "左下角绿色瓶子"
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
                "confidence": 0.99
              }
            }
          ],
          "location": "左下角绿色瓶子",
          "uncertainty": "与易燃近热风险合并复核，标签问题不单独升级为 reagent positive",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_532f648c11cffea1",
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
              "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核",
              "location": "左下角绿色瓶子",
              "uncertainty": "与易燃近热风险合并复核，标签问题不单独升级为 reagent positive",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "左下角绿色瓶子"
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
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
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
                "kind": "文件和笔",
                "location": "右侧桌面",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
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
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "文件和笔",
                    "location": "右侧桌面",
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
