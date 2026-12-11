# 安全分析报告：synth_confuse_07

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_confuse_07.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-11 18:25:30
- 处理耗时：29687 ms
- 模型调用：4 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：rejected 1，uncertain 1
- 等级分布：uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：实验室中央 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling 或非化学任务类型；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 2 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 烧杯 | 玻璃与塑料器皿 | 0.99 | 桌面上 | synth_confuse_07.jpg | 圆形开口，底部平坦，常用于混合和反应 |
| 移液管 | 玻璃与塑料器皿 | 0.99 | 右手持握 | synth_confuse_07.jpg | 透明长管状物，尖端细长，用于精确转移液体 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.94｜来源帧：synth_confuse_07.jpg
- **Residue**｜置信度 0.91｜来源帧：synth_confuse_07.jpg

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
- **场景感知 Agent**（23815 ms）：3 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：flammable、spill
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_confuse_07.jpg",
      "facts": {
        "items": [
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右手持握",
            "evidence": "透明长管状物，尖端细长，用于精确转移液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              200.0,
              350.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.15625,
              0.38588754134509373,
              0.1953125
            ],
            "instance_id": "inst_d7f7400535b3dbdc",
            "id": "inst_d7f7400535b3dbdc",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              300.0,
              200.0,
              350.0,
              250.0
            ],
            "observation": "透明长管状物，尖端细长，用于精确转移液体",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "圆形开口，底部平坦，常用于混合和反应",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              400.0,
              250.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.16538037486218302,
              0.3125,
              0.2756339581036384,
              0.3515625
            ],
            "instance_id": "inst_16ed9bfa1bcb29f5",
            "id": "inst_16ed9bfa1bcb29f5",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              150.0,
              400.0,
              250.0,
              450.0
            ],
            "observation": "圆形开口，底部平坦，常用于混合和反应",
            "inference": ""
          },
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右手持握",
            "evidence": "透明长管状物，尖端细长，用于精确转移液体",
            "id": "移液管",
            "source": "structured_fact",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明长管状物，尖端细长，用于精确转移液体",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "圆形开口，底部平坦，常用于混合和反应",
            "id": "烧杯",
            "source": "structured_fact",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "圆形开口，底部平坦，常用于混合和反应",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "spill_1",
            "kind": "liquid",
            "location": "桌面",
            "confidence": 0.9,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": true,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": true,
            "warning_sign": false
          }
        ],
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "实验室中央",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": false,
            "coat": true,
            "confidence": 0.9,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "inst_d7f7400535b3dbdc",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "手持",
            "confidence": 0.99
          },
          {
            "item_id": "inst_16ed9bfa1bcb29f5",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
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
        "scene_description": "一名穿着白色实验服、戴着黑色护目镜的女性科学家正在实验室中使用移液管进行实验。",
        "source_image": "synth_confuse_07.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_07.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文未知，不能确认必需 PPE",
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
                "goggles": true,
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
                "context": "unknown"
              }
            }
          ],
          "location": "实验室中央",
          "uncertainty": "需要明确 chemical_handling 或非化学任务类型",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_07.jpg",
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
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文未知，不能确认必需 PPE",
              "location": "实验室中央",
              "uncertainty": "需要明确 chemical_handling 或非化学任务类型",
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
                    "goggles": true,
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
                    "context": "unknown"
                  }
                }
              ],
              "source_image": "synth_confuse_07.jpg"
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
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "液体在接液容器内且未泄漏，不构成洒漏",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "liquid",
                "location": "桌面",
                "confidence": 0.9,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": true,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": true,
                "warning_sign": false
              }
            }
          ],
          "location": "桌面",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_07.jpg",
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
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "液体在接液容器内且未泄漏，不构成洒漏",
              "location": "桌面",
              "uncertainty": "",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "spill_1",
                    "kind": "liquid",
                    "location": "桌面",
                    "confidence": 0.9,
                    "liquid_visible": true,
                    "bounded": true,
                    "reflection_only": false,
                    "contained": true,
                    "leaking": false,
                    "in_walkway": false,
                    "maintenance": false,
                    "isolated": true,
                    "warning_sign": false
                  }
                }
              ],
              "source_image": "synth_confuse_07.jpg"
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
