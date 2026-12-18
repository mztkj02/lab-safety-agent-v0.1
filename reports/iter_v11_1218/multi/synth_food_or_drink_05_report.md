# 安全分析报告：synth_food_or_drink_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:14:13
- 处理耗时：20016 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，rejected 1，uncertain 1
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：画面中部，人物手持并靠近口部 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台）内出现带盖杯状容器
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部偏右，坐在实验台旁 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人未戴护目镜、手套，但场景为drinking_eating，未接触化学品/玻璃器皿
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：非化学品操作场景下的 PPE 缺失不足以确认违规；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 8 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 水槽 | 其他仪器 | 0.80 | 画面左侧实验台后方 | synth_food_or_drink_05.jpg | 实验台后部可见金属水龙头和水槽区域。 |
| 试剂瓶 | 其他仪器 | 0.65 | 画面右侧实验台后方 | synth_food_or_drink_05.jpg | 右侧背景台面上可见若干瓶状容器，但距离较远、细节不清。 |
| biosafety_cabinet | 其他仪器 | 0.33 | 画面(49%,51%) | synth_food_or_drink_05.jpg | YOLO 检测到 biosafety_cabinet |
| 加热板 | 加热与温控 | 0.90 | 画面中部偏左，实验台上 | synth_food_or_drink_05.jpg | 灰色圆形加热盘，带黑色旋钮和底座，烧杯放在加热盘上。 |
| 烧杯 | 玻璃与塑料器皿 | 0.96 | 画面中部偏左，实验台加热板上 | synth_food_or_drink_05.jpg | 透明玻璃烧杯，杯壁可见刻度，置于圆形加热板中央，内有少量透明液体。 |
| 洗瓶 | 玻璃与塑料器皿 | 0.88 | 画面左侧实验台，靠近水槽 | synth_food_or_drink_05.jpg | 两个透明塑料按压式洗瓶，带白色泵头和弯管，瓶身有蓝白标签。 |
| 实验服 | 通用工具与耗材 | 0.95 | 画面中部偏右，人物身上 | synth_food_or_drink_05.jpg | 人物穿着白色长袖实验服。 |

### 未确认试剂容器

- 画面中部，人物手持白色容器：标签被遮挡且不清晰，无法确认内容物。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.59｜来源帧：synth_food_or_drink_05.jpg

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
- **场景感知 Agent**（8733 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大人物手持的白色带盖容器，确认其外观及是否有可读标签，以区分饮料杯与试剂容器。）
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
  "model": "DeepSeek-V4.1-Flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_food_or_drink_05.jpg",
      "facts": {
        "items": [
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.329,
            "location": "画面(49%,51%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              39.5,
              23.3,
              856.6,
              1271.8
            ],
            "id": "biosafety_cabinet",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              39.5,
              23.3,
              856.6,
              1271.8
            ],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.96,
            "location": "画面中部偏左，实验台加热板上",
            "evidence": "透明玻璃烧杯，杯壁可见刻度，置于圆形加热板中央，内有少量透明液体。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，杯壁可见刻度，置于圆形加热板中央，内有少量透明液体。",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.9,
            "location": "画面中部偏左，实验台上",
            "evidence": "灰色圆形加热盘，带黑色旋钮和底座，烧杯放在加热盘上；未见火焰、红热或明确工作指示。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "灰色圆形加热盘，带黑色旋钮和底座，烧杯放在加热盘上；未见火焰、红热或明确工作指示。",
            "inference": "",
            "active": false,
            "hazard_class": "heat",
            "identity_source": "vlm",
            "material": "金属/塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "洗瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.88,
            "location": "画面左侧实验台，靠近水槽",
            "evidence": "两个透明塑料按压式洗瓶，带白色泵头和弯管，瓶身有蓝白标签；标签仅部分可辨，无法确认瓶内液体名称。",
            "source": "unknown",
            "label_text": "BIO...",
            "inventory_id": "",
            "uncertainty": "标签仅部分可辨，无法确认瓶内液体名称。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洗瓶",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "两个透明塑料按压式洗瓶，带白色泵头和弯管，瓶身有蓝白标签；标签仅部分可辨，无法确认瓶内液体名称。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "带盖杯状容器",
            "category": "食品饮料",
            "confidence": 0.72,
            "location": "画面中部，人物手持并靠近口部",
            "evidence": "人物手持白色带盖杯状容器靠近口部，容器上有少量文字但被手和角度遮挡；按带盖杯状容器疑似保温杯/搅拌杯上报。",
            "source": "unknown",
            "label_text": "BIO...",
            "inventory_id": "",
            "uncertainty": "标签被遮挡且不清晰，无法确认内容物。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "人物手持白色带盖杯状容器靠近口部，容器上有少量文字但被手和角度遮挡；按带盖杯状容器疑似保温杯/搅拌杯上报。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料/金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.95,
            "location": "画面中部偏右，人物身上",
            "evidence": "人物穿着白色长袖实验服。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验服",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人物穿着白色长袖实验服。",
            "inference": ""
          },
          {
            "name": "水槽",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面左侧实验台后方",
            "evidence": "实验台后部可见金属水龙头和水槽区域。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "水槽",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "实验台后部可见金属水龙头和水槽区域。",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.65,
            "location": "画面右侧实验台后方",
            "evidence": "右侧背景台面上可见若干瓶状容器，但距离较远、细节不清。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认具体器皿类型及标签内容。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "右侧背景台面上可见若干瓶状容器，但距离较远、细节不清。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "洗瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.78
          },
          {
            "left_id": "加热板",
            "right_id": "烧杯",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.9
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面中部偏右，坐在实验台旁",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 0.9,
            "activity": "drinking_eating",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {
          "加热板": "实验台",
          "烧杯": "实验台",
          "洗瓶": "实验台",
          "水槽": "实验台",
          "试剂瓶": "实验台",
          "未确认试剂": "人物手持",
          "实验服": "人物"
        },
        "scene_zone": "实验台",
        "source_image": "synth_food_or_drink_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_05.jpg",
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
              "source": "unknown",
              "value": {
                "name": "洗瓶",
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
              "source": "unknown",
              "value": {
                "name": "洗瓶",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "画面左侧实验台，靠近水槽",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_05.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "实验区（实验台）内出现带盖杯状容器",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "unknown",
              "value": {
                "name": "带盖杯状容器",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台"
            }
          ],
          "location": "画面中部，人物手持并靠近口部",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_05.jpg"
        },
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "第 1 人未戴护目镜、手套，但场景为drinking_eating，未接触化学品/玻璃器皿",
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
                "goggles": false,
                "gloves": false,
                "coat": true
              }
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "drinking_eating",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面中部偏右，坐在实验台旁",
          "uncertainty": "非化学品操作场景下的 PPE 缺失不足以确认违规",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_05.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
