# 安全分析报告：synth_confuse_17

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_17.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:15:10
- 处理耗时：9601 ms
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

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 2 项物品；OCR 完成，读取 6 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 样品瓶 | 玻璃与塑料器皿 | 0.90 | 画面中央偏左 | synth_confuse_17.jpg | 一个白色塑料广口瓶，瓶口敞开，瓶盖放在右下方台面上，瓶身贴有手写标签。 |

### 未确认试剂容器

- 画面中央偏左的白色塑料瓶正面标签：无；标签清晰可辨。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Hetero**｜置信度 0.92｜来源帧：synth_confuse_17.jpg
- **Solid**｜置信度 0.66｜来源帧：synth_confuse_17.jpg
- **Residue**｜置信度 0.57｜来源帧：synth_confuse_17.jpg
- **Homo**｜置信度 0.55｜来源帧：synth_confuse_17.jpg
- **Empty**｜置信度 0.37｜来源帧：synth_confuse_17.jpg

## 复核驳回的误报
- reagent_management：标签显示为非危险水溶液；复核判定为误报：确定性规则状态不允许升级
- reagent_management：标签显示为非危险水溶液；复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| reagent_management | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| reagent_management | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（2265 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] reagent_management：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] reagent_management：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
      "frame": "synth_confuse_17.jpg",
      "facts": {
        "items": [
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.98,
            "location": "画面中央偏左的白色塑料瓶正面标签",
            "evidence": "白色塑料瓶正面贴有手写标签，清晰写有“Distilled water”，下方表格底部写有日期“14.10.2020”。",
            "source": "vlm_unconfirmed",
            "label_text": "Distilled water 14.10.2020",
            "inventory_id": "",
            "uncertainty": "无；标签清晰可辨。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "白色塑料瓶正面贴有手写标签，清晰写有“Distilled water”，下方表格底部写有日期“14.10.2020”。",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面中央偏左",
            "evidence": "一个白色塑料广口瓶，瓶口敞开，瓶盖放在右下方台面上，瓶身贴有手写标签。",
            "source": "vlm",
            "label_text": "Distilled water 14.10.2020",
            "inventory_id": "",
            "uncertainty": "可确认是带标签的塑料瓶/样品瓶，但具体规格和材质无法从画面确定。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "一个白色塑料广口瓶，瓶口敞开，瓶盖放在右下方台面上，瓶身贴有手写标签。",
            "inference": ""
          },
          {
            "id": "记录本",
            "kind": "flammable",
            "name": "螺旋装订记录本",
            "category": "易燃/可燃物",
            "confidence": 0.95,
            "location": "画面右上方台面，白色塑料瓶后方",
            "evidence": "摊开的螺旋装订纸质记录本，页面上有手写文字和方框示意图。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "纸",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "摊开的螺旋装订纸质记录本，页面上有手写文字和方框示意图。",
            "inference": ""
          }
        ],
        "relations": [],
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
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "readable",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "Distilled water 14.10.2020",
            "open": true,
            "sealed": false,
            "placement": "台面直立",
            "confidence": 0.95
          },
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "readable",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "Distilled water 14.10.2020",
            "open": true,
            "sealed": false,
            "placement": "台面直立，瓶盖置于右下方台面",
            "confidence": 0.9
          }
        ],
        "zones": {
          "样品瓶": "实验台面",
          "未确认试剂": "实验台面",
          "记录本": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_confuse_17.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_17.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-OPEN-001",
          "matched_rule_ids": [
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "标签显示为蒸馏水/去离子水等非危险物，不按试剂敞口报警",
          "evidence_chain": [
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "样品瓶",
                "open": true,
                "sealed": false,
                "confidence": 0.9
              }
            },
            {
              "fact": "危害类别",
              "source": "vlm",
              "value": {
                "hazard_class": "",
                "verified": false
              }
            }
          ],
          "location": "画面中央偏左",
          "uncertainty": "标签显示为非危险水溶液",
          "recommendation": "使用兼容容器密闭试剂，并转移至合适的试剂存放位置。",
          "rule_ids": [
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_17.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-OPEN-001",
          "matched_rule_ids": [
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "标签显示为蒸馏水/去离子水等非危险物，不按试剂敞口报警",
          "evidence_chain": [
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "未确认试剂",
                "open": true,
                "sealed": false,
                "confidence": 0.95
              }
            },
            {
              "fact": "危害类别",
              "source": "vlm_unconfirmed",
              "value": {
                "hazard_class": "",
                "verified": false
              }
            }
          ],
          "location": "画面中央偏左的白色塑料瓶正面标签",
          "uncertainty": "标签显示为非危险水溶液",
          "recommendation": "使用兼容容器密闭试剂，并转移至合适的试剂存放位置。",
          "rule_ids": [
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_17.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
