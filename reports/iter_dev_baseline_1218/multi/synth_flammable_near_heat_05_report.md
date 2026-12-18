# 安全分析报告：synth_flammable_near_heat_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:15
- 处理耗时：12082 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：uncertain 2
- 等级分布：uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：本生灯左侧及右下方台面 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左下方，本生灯底座左侧台面 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 2 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 本生灯 | 加热与温控 | 0.98 | 画面中央偏下，实验台面上 | synth_flammable_near_heat_05.jpg | 金属底座、竖直灯管、顶部锥形喷嘴，喷嘴上方有蓝色火焰；侧面连接橡胶管，符合本生灯外观。 |
| 橡胶管 | 玻璃与塑料器皿 | 0.90 | 本生灯右侧，连接灯体并向右延伸 | synth_flammable_near_heat_05.jpg | 本生灯侧面接头连接一根深色软管，向右延伸出画面。 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.72｜来源帧：synth_flammable_near_heat_05.jpg
- **Empty**｜置信度 0.41｜来源帧：synth_flammable_near_heat_05.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3276 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_flammable_near_heat_05.jpg",
      "facts": {
        "items": [
          {
            "name": "本生灯",
            "category": "加热与温控",
            "confidence": 0.98,
            "location": "画面中央偏下，实验台面上",
            "evidence": "金属底座、竖直灯管、顶部锥形喷嘴，喷嘴上方有蓝色火焰；侧面连接橡胶管。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "本生灯",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "金属底座、竖直灯管、顶部锥形喷嘴，喷嘴上方有蓝色火焰；侧面连接橡胶管。",
            "inference": "",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "橡胶管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "本生灯右侧，连接灯体并向右延伸",
            "evidence": "本生灯侧面接头连接一根深色软管，向右延伸出画面。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "橡胶管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "本生灯侧面接头连接一根深色软管，向右延伸出画面。",
            "inference": ""
          },
          {
            "id": "纸张",
            "kind": "flammable",
            "name": "纸张",
            "category": "易燃/可燃物",
            "confidence": 0.9,
            "location": "本生灯左侧及右下方台面",
            "evidence": "本生灯左侧有一叠白色纸张，右下方另有一张白色纸张，均位于台面上。",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "本生灯左侧有一叠白色纸张，右下方另有一张白色纸张，均位于台面上。",
            "inference": ""
          },
          {
            "id": "纸巾",
            "kind": "flammable",
            "name": "揉皱的纸巾",
            "category": "易燃/可燃物",
            "confidence": 0.88,
            "location": "画面左下方，本生灯底座左侧台面",
            "evidence": "白色揉皱纸巾位于本生灯底座左侧，靠近灯体。",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "白色揉皱纸巾位于本生灯底座左侧，靠近灯体。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "本生灯",
            "right_id": "纸张",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.85
          },
          {
            "left_id": "本生灯",
            "right_id": "纸巾",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.85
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
        "reagent_checks": [],
        "zones": {
          "本生灯": "实验台面",
          "橡胶管": "实验台面",
          "纸张": "实验台面",
          "纸巾": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_flammable_near_heat_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_05.jpg",
      "findings": [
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
              "source": "vlm",
              "value": {
                "name": "本生灯",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "纸张",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "纸张",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "本生灯左侧及右下方台面",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_05.jpg"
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
              "source": "vlm",
              "value": {
                "name": "本生灯",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "揉皱的纸巾",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "揉皱的纸巾",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "画面左下方，本生灯底座左侧台面",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_05.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
