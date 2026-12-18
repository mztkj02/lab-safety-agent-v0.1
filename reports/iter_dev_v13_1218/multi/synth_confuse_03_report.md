# 安全分析报告：synth_confuse_03

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:23:59
- 处理耗时：14920 ms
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

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 3 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 实验台 | 其他仪器 | 0.90 | 画面下半部 | synth_confuse_03.jpg | 设备放置于带污渍的台面上，台面覆盖透明塑料膜，右侧放有打开的笔记本。 |
| 笔记本 | 其他仪器 | 0.82 | 画面右侧，加热板旁 | synth_confuse_03.jpg | 打开的横线笔记本，页面上有手写文字和图示。 |
| 加热板 | 加热与温控 | 0.86 | 画面中央偏下，实验台面上 | synth_confuse_03.jpg | 灰色台式设备，顶部为黑色方形加热面板，前面板有红色数码显示、两个旋钮及右侧圆形旋钮/接口，电源线置于后方。 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.79｜来源帧：synth_confuse_03.jpg
- **Homo**｜置信度 0.61｜来源帧：synth_confuse_03.jpg

## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（2992 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_confuse_03.jpg",
      "facts": {
        "items": [
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.86,
            "location": "画面中央偏下，实验台面上",
            "evidence": "灰色台式设备，顶部为黑色方形加热面板，前面板有红色数码显示、两个旋钮及右侧圆形旋钮/接口，电源线置于后方。",
            "source": "vlm",
            "label_text": "前面板红色数码显示可见“0F4”样字符，其余标识不清",
            "inventory_id": "",
            "uncertainty": "设备具体型号及是否兼具磁力搅拌功能无法确认；前面板字符可能为显示值而非标签。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "灰色台式设备，顶部为黑色方形加热面板，前面板有红色数码显示、两个旋钮及右侧圆形旋钮/接口，电源线置于后方。",
            "inference": "",
            "active": true,
            "hazard_class": "heat",
            "identity_source": "vlm",
            "material": "金属/塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "实验台",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "画面下半部",
            "evidence": "设备放置于带污渍的台面上，台面覆盖透明塑料膜，右侧放有打开的笔记本。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅能确认台面外观，无法确认其具体材质或是否属于通风橱内台面。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验台",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "设备放置于带污渍的台面上，台面覆盖透明塑料膜，右侧放有打开的笔记本。",
            "inference": ""
          },
          {
            "name": "笔记本",
            "category": "其他仪器",
            "confidence": 0.82,
            "location": "画面右侧，加热板旁",
            "evidence": "打开的横线笔记本，页面上有手写文字和图示，紧邻加热板右侧。",
            "source": "vlm",
            "label_text": "手写内容模糊，无法可靠辨读",
            "inventory_id": "",
            "uncertainty": "无法确认笔记本是否属于实验记录本，手写内容不可辨认。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "笔记本",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "打开的横线笔记本，页面上有手写文字和图示，紧邻加热板右侧。",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false
          },
          {
            "id": "台面透明塑料膜",
            "kind": "flammable",
            "name": "透明塑料膜",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面下半部实验台面，覆盖于加热板下方及周围",
            "evidence": "实验台面上覆盖透明塑料膜，加热板直接放置其上，膜面有褶皱和反光。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": true,
            "touching": true,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "实验台面上覆盖透明塑料膜，加热板直接放置其上，膜面有褶皱和反光。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "笔记本",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.82
          },
          {
            "left_id": "加热板",
            "right_id": "台面透明塑料膜",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.8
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
          "加热板": "实验台面",
          "实验台": "实验台面",
          "笔记本": "实验台面",
          "台面透明塑料膜": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_confuse_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_03.jpg",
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
          "evidence": "热源明确未工作，不构成加热附近的火灾风险",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": false
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "透明塑料膜",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": true,
                "directly_adjacent": true
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "透明塑料膜",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面下半部实验台面，覆盖于加热板下方及周围",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_03.jpg"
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
          "evidence": "热源明确未工作，不构成加热附近的火灾风险",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": false
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "笔记本",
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
                "directly_adjacent": true
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "笔记本",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面右侧，加热板旁",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_03.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
