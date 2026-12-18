# 安全分析报告：synth_confuse_14

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_14.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:21:15
- 处理耗时：12058 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：rejected 2
- 等级分布：uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 2 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.45 | 左侧门内实验室区域 | synth_confuse_14.jpg | 门内可见一台白色立式设备，带绿色显示区域和蓝色标识，部分被门框遮挡 |
| 废液桶 | 安全与应急 | 0.55 | 画面中下部靠墙地面 | synth_confuse_14.jpg | 白色带盖塑料桶，桶身有浅色标签但文字不可辨，位于实验室门口附近地面 |
| 紧急洗眼器 | 安全与应急 | 0.30 | 画面(51%,50%) | synth_confuse_14.jpg | YOLO 检测到 eyewash |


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
- **场景感知 Agent**（2962 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
    "use_risk_rules": true,
    "use_risk_forecast": true
  },
  "max_video_frames": 4,
  "model": "DeepSeek-V4.1-Flash",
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
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.303,
            "location": "画面(51%,50%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              44.1,
              0.0,
              877.5,
              1275.9
            ],
            "id": "紧急洗眼器",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              44.1,
              0.0,
              877.5,
              1275.9
            ],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "废液桶",
            "category": "安全与应急",
            "confidence": 0.55,
            "location": "画面中下部靠墙地面",
            "evidence": "白色带盖塑料桶，桶身有浅色标签但文字不可辨，位于实验室门口附近地面",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "桶身标签模糊，无法确认是否明确标注为废液桶，仅凭外观和位置判断",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "废液桶",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "白色带盖塑料桶，桶身有浅色标签但文字不可辨，位于实验室门口附近地面",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.45,
            "location": "左侧门内实验室区域",
            "evidence": "门内可见一台白色立式设备，带绿色显示区域和蓝色标识，部分被门框遮挡",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "设备仅局部可见，无法确认具体仪器类型；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "门内可见一台白色立式设备，带绿色显示区域和蓝色标识，部分被门框遮挡",
            "inference": ""
          },
          {
            "id": "木质折叠凳",
            "kind": "obstacle",
            "name": "木质折叠凳",
            "category": "障碍物",
            "confidence": 0.9,
            "location": "画面中下部靠墙地面，白色塑料桶左侧",
            "evidence": "木质条板折叠凳，靠墙放置于门口附近地面",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "木",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "木质条板折叠凳，靠墙放置于门口附近地面",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "木质折叠凳",
            "kind": "obstacle",
            "location": "画面中下部靠墙地面，白色塑料桶左侧",
            "confidence": 0.85,
            "obstructs": false,
            "in_walkway": false,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "废液桶",
            "kind": "obstacle",
            "location": "画面中下部靠墙地面",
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
          "废液桶": "corridor",
          "木质折叠凳": "corridor",
          "其他仪器": "lab_interior"
        },
        "scene_zone": "corridor",
        "source_image": "synth_confuse_14.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_14.jpg",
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
                "id": "废液桶",
                "kind": "obstacle",
                "location": "画面中下部靠墙地面",
                "confidence": 0.8,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中下部靠墙地面",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_14.jpg"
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
              "source": "structured_fact",
              "value": {
                "id": "木质折叠凳",
                "kind": "obstacle",
                "location": "画面中下部靠墙地面，白色塑料桶左侧",
                "confidence": 0.85,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中下部靠墙地面，白色塑料桶左侧",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_14.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
