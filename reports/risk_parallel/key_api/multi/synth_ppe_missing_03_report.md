# 安全分析报告：synth_ppe_missing_03

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_ppe_missing_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-12 18:50:34
- 处理耗时：62535 ms
- 模型调用：4 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：confirmed 2，rejected 3
- 等级分布：medium 2，uncertain 3
- 需人工优先复核：3 条
- Agent 意见分歧：3 处

## 风险明细

### 1. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：桌面上方 / unknown
- 时间维度：单帧图像输入
- 证据：可见有边界的液体滩，且已排除反光/阴影
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：桌面下方 / unknown
- 时间维度：单帧图像输入
- 证据：可见有边界的液体滩，且已排除反光/阴影
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 4 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 烧瓶 | 其他仪器 | 0.99 | 中间偏左 | synth_ppe_missing_03.jpg | 透明圆形底部容器，带有短颈 |
| 烧瓶 | 其他仪器 | 0.99 | 中间偏右 | synth_ppe_missing_03.jpg | 透明圆形底部容器，带有长颈 |
| 烧瓶 | 其他仪器 | 0.99 | 左下角 | synth_ppe_missing_03.jpg | 透明圆形底部容器，带有长颈 |
| 试管 | 玻璃与塑料器皿 | 0.99 | 左上角 | synth_ppe_missing_03.jpg | 透明圆柱形容器，顶部有狭窄开口 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.79｜来源帧：synth_ppe_missing_03.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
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
- **场景感知 Agent**（33483 ms）：3 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：flammable
- **风险分析 Agent**（1 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 2 个，不确定 0 个，驳回误报 3 个，与风险分析 Agent 存在 3 处分歧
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
      "frame": "synth_ppe_missing_03.jpg",
      "facts": {
        "items": [
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左上角",
            "evidence": "透明圆柱形容器，顶部有狭窄开口",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              50.0,
              150.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.0390625,
              0.16538037486218302,
              0.1171875
            ],
            "instance_id": "inst_57219000e62cbf56",
            "id": "inst_57219000e62cbf56",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              50.0,
              50.0,
              150.0,
              150.0
            ],
            "observation": "透明圆柱形容器，顶部有狭窄开口",
            "inference": ""
          },
          {
            "name": "烧瓶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏右",
            "evidence": "透明圆形底部容器，带有长颈",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              200.0,
              300.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.15625,
              0.33076074972436603,
              0.234375
            ],
            "instance_id": "inst_76d13af956f408f6",
            "id": "inst_76d13af956f408f6",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              200.0,
              200.0,
              300.0,
              300.0
            ],
            "observation": "透明圆形底部容器，带有长颈",
            "inference": ""
          },
          {
            "name": "烧瓶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏左",
            "evidence": "透明圆形底部容器，带有短颈",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              250.0,
              200.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.11025358324145534,
              0.1953125,
              0.2205071664829107,
              0.2734375
            ],
            "instance_id": "inst_678a64bec64bcf49",
            "id": "inst_678a64bec64bcf49",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              100.0,
              250.0,
              200.0,
              350.0
            ],
            "observation": "透明圆形底部容器，带有短颈",
            "inference": ""
          },
          {
            "name": "烧瓶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左下角",
            "evidence": "透明圆形底部容器，带有长颈",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              400.0,
              150.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.3125,
              0.16538037486218302,
              0.390625
            ],
            "instance_id": "inst_b60f0f739e6184f7",
            "id": "inst_b60f0f739e6184f7",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              50.0,
              400.0,
              150.0,
              500.0
            ],
            "observation": "透明圆形底部容器，带有长颈",
            "inference": ""
          },
          {
            "id": "spill_1",
            "kind": "spill",
            "category": "liquid",
            "confidence": 0.8,
            "location": "桌面上方",
            "evidence": "白色粉末状物质",
            "hazard_class": "unknown",
            "source": "structured_fact",
            "class_id": "",
            "name": "",
            "bbox": [],
            "observation": "白色粉末状物质",
            "inference": ""
          },
          {
            "id": "spill_2",
            "kind": "spill",
            "category": "liquid",
            "confidence": 0.8,
            "location": "桌面下方",
            "evidence": "棕色颗粒状物质",
            "hazard_class": "unknown",
            "source": "structured_fact",
            "class_id": "",
            "name": "",
            "bbox": [],
            "observation": "棕色颗粒状物质",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "spill_1",
            "kind": "spill",
            "location": "桌面上方",
            "confidence": 0.8,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolation": false,
            "warning_sign": false
          },
          {
            "id": "spill_2",
            "kind": "spill",
            "location": "桌面下方",
            "confidence": 0.8,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolation": false,
            "warning_sign": false
          }
        ],
        "obstructions": [
          {
            "id": "1",
            "kind": "test tube",
            "location": "top left corner",
            "confidence": 1,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "beaker",
            "location": "center",
            "confidence": 1,
            "obstructs": false,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "3",
            "kind": "bottle",
            "location": "right side",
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
            "item_id": "inst_57219000e62cbf56",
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
            "confidence": 0.99
          },
          {
            "item_id": "inst_76d13af956f408f6",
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
            "confidence": 0.99
          },
          {
            "item_id": "inst_678a64bec64bcf49",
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
            "confidence": 0.99
          },
          {
            "item_id": "inst_b60f0f739e6184f7",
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
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "lab",
        "scene_description": "实验室中有多个玻璃容器，包括试管和烧瓶，一些容器内有残留物。",
        "reagent_rechecked": false,
        "source_image": "synth_ppe_missing_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_03.jpg",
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
                "kind": "beaker",
                "location": "center",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg",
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
              "location": "center",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "beaker",
                    "location": "center",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_03.jpg"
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
                "id": "3",
                "kind": "bottle",
                "location": "right side",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "right side",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "3",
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
              "location": "right side",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "3",
                    "kind": "bottle",
                    "location": "right side",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_03.jpg"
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
                "kind": "test tube",
                "location": "top left corner",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "top left corner",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg",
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
              "location": "top left corner",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "test tube",
                    "location": "top left corner",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_ppe_missing_03.jpg"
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
          "severity": "medium",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "可见有边界的液体滩，且已排除反光/阴影",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "spill",
                "location": "桌面上方",
                "confidence": 0.8,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolation": false,
                "warning_sign": false
              }
            }
          ],
          "location": "桌面上方",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "spill_1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 0.8,
              "evidence": "可见有边界的液体滩，且已排除反光/阴影",
              "location": "桌面上方",
              "uncertainty": "",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "spill_1",
                    "kind": "spill",
                    "location": "桌面上方",
                    "confidence": 0.8,
                    "liquid_visible": true,
                    "bounded": true,
                    "reflection_only": false,
                    "contained": false,
                    "leaking": false,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolation": false,
                    "warning_sign": false
                  }
                }
              ],
              "source_image": "synth_ppe_missing_03.jpg"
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
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "medium",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "可见有边界的液体滩，且已排除反光/阴影",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_2",
                "kind": "spill",
                "location": "桌面下方",
                "confidence": 0.8,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolation": false,
                "warning_sign": false
              }
            }
          ],
          "location": "桌面下方",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "spill_2",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 0.8,
              "evidence": "可见有边界的液体滩，且已排除反光/阴影",
              "location": "桌面下方",
              "uncertainty": "",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "spill_2",
                    "kind": "spill",
                    "location": "桌面下方",
                    "confidence": 0.8,
                    "liquid_visible": true,
                    "bounded": true,
                    "reflection_only": false,
                    "contained": false,
                    "leaking": false,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolation": false,
                    "warning_sign": false
                  }
                }
              ],
              "source_image": "synth_ppe_missing_03.jpg"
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
