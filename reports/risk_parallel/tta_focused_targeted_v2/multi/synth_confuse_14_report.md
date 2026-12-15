# 安全分析报告：synth_confuse_14

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_confuse_14.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 01:41:39
- 处理耗时：36798 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 1）
- 状态分布：confirmed 2，uncertain 1
- 等级分布：high 1，medium 1，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：化学实验室通道 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：synth_confuse_14.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：可见的试剂容器为地面上的白色塑料桶，其桶身没有可辨认的标签。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-REAGENT_MANAGEMENT']；案例 无
- 规则 ID：FOCUSED-DS-REAGENT_MANAGEMENT

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：墙角 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 2 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料桶 | 其他仪器 | 0.99 | 墙角 | synth_confuse_14.jpg | 白色塑料桶，带盖子和手柄 |
| 木凳 | 其他仪器 | 0.99 | 墙边 | synth_confuse_14.jpg | 棕色木制折叠凳 |
| vessel | 其他仪器 | 0.45 | 画面(41%,66%) | synth_confuse_14.jpg | YOLO 检测到 vessel |
| 紧急洗眼器 | 安全与应急 | 0.41 | 画面(50%,50%) | synth_confuse_14.jpg | YOLO 检测到 eyewash |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（14071 ms）：3 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_confuse_14.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.451,
            "location": "画面(41%,66%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              277.8,
              734.1,
              462.7,
              966.8
            ],
            "bbox_norm_xyxy": [
              0.30628445424476297,
              0.573515625,
              0.5101433296582139,
              0.7553124999999999
            ],
            "instance_id": "inst_d8464beeedb9fbc4",
            "id": "inst_d8464beeedb9fbc4",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              277.8,
              734.1,
              462.7,
              966.8
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.407,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              42.8,
              18.4,
              867.8,
              1257.1
            ],
            "bbox_norm_xyxy": [
              0.047188533627342884,
              0.014374999999999999,
              0.9567805953693495,
              0.982109375
            ],
            "instance_id": "inst_d75c1ddaa93cf054",
            "id": "inst_d75c1ddaa93cf054",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              42.8,
              18.4,
              867.8,
              1257.1
            ],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "塑料桶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙角",
            "evidence": "白色塑料桶，带盖子和手柄",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              400.0,
              450.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.3125,
              0.4961411245865491,
              0.46875
            ],
            "instance_id": "inst_47077fa30c1f36c0",
            "id": "inst_47077fa30c1f36c0",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              300.0,
              400.0,
              450.0,
              600.0
            ],
            "observation": "白色塑料桶，带盖子和手柄",
            "inference": ""
          },
          {
            "name": "木凳",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙边",
            "evidence": "棕色木制折叠凳",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              350.0,
              250.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.2734375,
              0.2756339581036384,
              0.390625
            ],
            "instance_id": "inst_fec71a0857cc5a2e",
            "id": "inst_fec71a0857cc5a2e",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              200.0,
              350.0,
              250.0,
              500.0
            ],
            "observation": "棕色木制折叠凳",
            "inference": ""
          },
          {
            "name": "塑料桶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙角",
            "evidence": "白色塑料桶，带盖子和手柄",
            "id": "塑料桶",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料桶，带盖子和手柄",
            "inference": ""
          },
          {
            "name": "木凳",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "墙边",
            "evidence": "棕色木制折叠凳",
            "id": "木凳",
            "source": "structured_fact",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "棕色木制折叠凳",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "bucket",
            "kind": "桶",
            "location": "化学实验室通道",
            "confidence": 1.0,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "stool",
            "kind": "凳子",
            "location": "化学实验室通道",
            "confidence": 1.0,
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
            "item_id": "inst_d8464beeedb9fbc4",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 0.451
          },
          {
            "item_id": "inst_d75c1ddaa93cf054",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_wall",
            "confidence": 0.407
          },
          {
            "item_id": "inst_47077fa30c1f36c0",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_floor",
            "confidence": 0.99
          },
          {
            "item_id": "inst_fec71a0857cc5a2e",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_floor",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室内部一角，有一个白色塑料桶、一个棕色木制折叠凳和一个紧急洗眼器。",
        "reagent_rechecked": false,
        "source_image": "synth_confuse_14.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_14.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm",
              "value": {
                "name": "塑料桶",
                "location": "墙角"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": false,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "墙角",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [
            300.0,
            400.0,
            450.0,
            600.0
          ],
          "instance_id": "inst_47077fa30c1f36c0",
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
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "墙角",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm",
                  "value": {
                    "name": "塑料桶",
                    "location": "墙角"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": false,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
          "severity": "high",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "stool",
                "kind": "凳子",
                "location": "化学实验室通道",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "化学实验室通道",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [],
          "instance_id": "stool",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "confirmed",
              "severity": "high",
              "confidence": 1.0,
              "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
              "location": "化学实验室通道",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "stool",
                    "kind": "凳子",
                    "location": "化学实验室通道",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
                "id": "bucket",
                "kind": "桶",
                "location": "化学实验室通道",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "化学实验室通道",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_14.jpg",
          "bbox_xyxy": [],
          "instance_id": "bucket",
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
              "location": "化学实验室通道",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "bucket",
                    "kind": "桶",
                    "location": "化学实验室通道",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_14.jpg"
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
