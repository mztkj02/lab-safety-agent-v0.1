# 安全分析报告：synth_spill_or_obstruction_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_spill_or_obstruction_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:19:29
- 处理耗时：19317 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 2，rejected 1，uncertain 1
- 等级分布：medium 2，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：左侧前景通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 2. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.84
- 位置 / 来源帧：右侧前景台面旁 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：通道中央及两侧瓷砖地面 / unknown
- 时间维度：单帧图像输入
- 证据：有液体线索，但边界或反光排除事实不足
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：缺少 liquid_visible/bounded/reflection_only 关键事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型物品识别失败：无法从模型返回中解析 JSON：{"items": [{"name": "其他仪器", "category": "其他仪器", "confidence": 0.55, "location": "画面左侧前景不锈钢台面上", "evidence": "白色机身、红色半透明弧形罩的台式设备，正面有控制面板，具体型号与用途不可辨。", "label_text": "", "uncertainty": "设备铭牌与面板文字不可读，无法确；OCR 完成，读取 1 个文本块，确认 0 种试剂


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.79｜来源帧：synth_spill_or_obstruction_05.jpg
- **Residue**｜置信度 0.71｜来源帧：synth_spill_or_obstruction_05.jpg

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
- **场景感知 Agent**（5757 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 2 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
  "model": "DeepSeek-V4.1-Flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_spill_or_obstruction_05.jpg",
      "facts": {
        "items": [
          {
            "id": "item_black_crate_stack",
            "kind": "flammable",
            "name": "黑色塑料周转箱堆",
            "category": "塑料制品",
            "confidence": 0.9,
            "location": "右侧不锈钢台面上",
            "evidence": "右侧台面上叠放多层黑色塑料周转箱，箱体带白色三角标识",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "右侧台面上叠放多层黑色塑料周转箱，箱体带白色三角标识",
            "inference": ""
          },
          {
            "id": "item_white_chair_stack",
            "kind": "flammable",
            "name": "叠放白色塑料椅",
            "category": "塑料制品",
            "confidence": 0.9,
            "location": "左侧前景及右侧台面旁",
            "evidence": "多把白色塑料椅叠放在金属推车和右侧台面旁",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多把白色塑料椅叠放在金属推车和右侧台面旁",
            "inference": ""
          },
          {
            "id": "item_yellow_basket",
            "kind": "flammable",
            "name": "黄色塑料篮",
            "category": "塑料制品",
            "confidence": 0.88,
            "location": "右侧前景不锈钢台面",
            "evidence": "台面上放置黄色塑料篮，篮内有零散物品",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "台面上放置黄色塑料篮，篮内有零散物品",
            "inference": ""
          },
          {
            "id": "item_cardboard_boxes",
            "kind": "flammable",
            "name": "纸箱及木垫块",
            "category": "纸板/木质包装",
            "confidence": 0.85,
            "location": "两侧台面下方及通道边缘",
            "evidence": "不锈钢台面下方和通道两侧可见纸箱、木垫块等包装物",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "纸板/木",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "不锈钢台面下方和通道两侧可见纸箱、木垫块等包装物",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "spill_floor_center",
            "kind": "stain",
            "location": "通道中央及两侧瓷砖地面",
            "confidence": 0.72,
            "liquid_visible": true,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": true,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          }
        ],
        "obstructions": [
          {
            "id": "obstruction_left_chairs",
            "kind": "chair_stack",
            "location": "左侧前景通道边缘",
            "confidence": 0.86,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "obstruction_right_chairs",
            "kind": "chair_stack",
            "location": "右侧前景台面旁",
            "confidence": 0.84,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "obstruction_boxes_under_bench",
            "kind": "cardboard_boxes",
            "location": "两侧台面下方及通道边缘",
            "confidence": 0.8,
            "obstructs": false,
            "in_walkway": false,
            "blocks_path": false,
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
        "reagent_checks": [],
        "zones": {
          "scene_zone": "corridor",
          "item_black_crate_stack": "bench",
          "item_white_chair_stack": "walkway",
          "item_yellow_basket": "bench",
          "item_cardboard_boxes": "under_bench",
          "spill_floor_center": "walkway",
          "obstruction_left_chairs": "walkway",
          "obstruction_right_chairs": "walkway",
          "obstruction_boxes_under_bench": "under_bench"
        },
        "scene_zone": "wet_lab",
        "source_image": "synth_spill_or_obstruction_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_05.jpg",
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
              "source": "structured_fact",
              "value": {
                "id": "obstruction_boxes_under_bench",
                "kind": "cardboard_boxes",
                "location": "两侧台面下方及通道边缘",
                "confidence": 0.8,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "两侧台面下方及通道边缘",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.84,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "obstruction_right_chairs",
                "kind": "chair_stack",
                "location": "右侧前景台面旁",
                "confidence": 0.84,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "右侧前景台面旁",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.86,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "obstruction_left_chairs",
                "kind": "chair_stack",
                "location": "左侧前景通道边缘",
                "confidence": 0.86,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "左侧前景通道边缘",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "有液体线索，但边界或反光排除事实不足",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_floor_center",
                "kind": "stain",
                "location": "通道中央及两侧瓷砖地面",
                "confidence": 0.72,
                "liquid_visible": true,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": true,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "通道中央及两侧瓷砖地面",
          "uncertainty": "缺少 liquid_visible/bounded/reflection_only 关键事实",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
