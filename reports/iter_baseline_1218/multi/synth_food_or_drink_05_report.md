# 安全分析报告：synth_food_or_drink_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:36
- 处理耗时：11612 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，rejected 1，uncertain 1
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中部偏右，坐在实验台前 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：护目镜；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部人物手中所持白色容器 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题；容器开闭预检查置信度不足
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.60 低于阈值；置信度不足；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001', 'RR-REAGENT-OPEN-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 10 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 水龙头 | 其他仪器 | 0.80 | 画面左侧实验台后方 | synth_food_or_drink_05.jpg | 实验台后侧可见金属水龙头 |
| biosafety_cabinet | 其他仪器 | 0.33 | 画面(49%,51%) | synth_food_or_drink_05.jpg | YOLO 检测到 biosafety_cabinet |
| 加热板 | 加热与温控 | 0.95 | 画面中部偏左的实验台面上 | synth_food_or_drink_05.jpg | 灰色圆形加热盘，带红色开关旋钮，烧杯置于其上 |
| 通风橱 | 安全与应急 | 0.85 | 画面背景实验台上方 | synth_food_or_drink_05.jpg | 背景可见带玻璃移门的通风橱结构 |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面中部偏左的实验台面上，加热板中央 | synth_food_or_drink_05.jpg | 透明玻璃烧杯，杯壁可见刻度，置于圆形加热板上 |
| 洗瓶 | 玻璃与塑料器皿 | 0.90 | 画面左侧实验台面上 | synth_food_or_drink_05.jpg | 两个带按压泵头的透明塑料瓶，瓶身有蓝色标签 |
| 样品瓶 | 玻璃与塑料器皿 | 0.70 | 画面中部实验台面上，加热板后方 | synth_food_or_drink_05.jpg | 台面上可见多个小型白色或透明容器 |
| 实验服 | 通用工具与耗材 | 0.98 | 画面中部人物身上 | synth_food_or_drink_05.jpg | 人物穿着白色长袖实验服 |
| 铁架台 | 通用工具与耗材 | 0.65 | 画面右侧背景实验台附近 | synth_food_or_drink_05.jpg | 可见金属支架结构 |

### 未确认试剂容器

- 画面中部人物手中所持白色容器：标签被遮挡且不清晰，无法确认内容物；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（6750 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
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
            "confidence": 0.98,
            "location": "画面中部偏左的实验台面上，加热板中央",
            "evidence": "透明玻璃烧杯，杯壁可见刻度，置于圆形加热板上",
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
            "observation": "透明玻璃烧杯，杯壁可见刻度，置于圆形加热板上",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.95,
            "location": "画面中部偏左的实验台面上",
            "evidence": "灰色圆形加热盘，带红色开关旋钮，烧杯置于其上；旋钮状态无法确认是否正在工作",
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
            "observation": "灰色圆形加热盘，带红色开关旋钮，烧杯置于其上；旋钮状态无法确认是否正在工作",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属/塑料",
            "near_heat": false,
            "touching": true
          },
          {
            "name": "洗瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面左侧实验台面上",
            "evidence": "两个带按压泵头的透明塑料瓶，瓶身有蓝色标签",
            "source": "vlm",
            "label_text": "BIO...",
            "inventory_id": "",
            "uncertainty": "标签文字部分可辨，但无法确认瓶内液体名称",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洗瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "两个带按压泵头的透明塑料瓶，瓶身有蓝色标签",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面中部人物手中所持白色容器",
            "evidence": "白色圆柱形容器带标签，人物正将其靠近口部，标签文字不可辨",
            "source": "unknown",
            "label_text": "BIO...",
            "inventory_id": "",
            "uncertainty": "标签被遮挡且不清晰，无法确认内容物；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "unknown",
            "bbox": [],
            "observation": "白色圆柱形容器带标签，人物正将其靠近口部，标签文字不可辨",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.98,
            "location": "画面中部人物身上",
            "evidence": "人物穿着白色长袖实验服",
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
            "observation": "人物穿着白色长袖实验服",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.85,
            "location": "画面背景实验台上方",
            "evidence": "背景可见带玻璃移门的通风橱结构",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅部分可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "背景可见带玻璃移门的通风橱结构",
            "inference": ""
          },
          {
            "name": "水龙头",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面左侧实验台后方",
            "evidence": "实验台后侧可见金属水龙头",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "水龙头",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "实验台后侧可见金属水龙头",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.7,
            "location": "画面中部实验台面上，加热板后方",
            "evidence": "台面上可见多个小型白色或透明容器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被遮挡，无法确认具体类型",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "台面上可见多个小型白色或透明容器",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.65,
            "location": "画面右侧背景实验台附近",
            "evidence": "可见金属支架结构",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅部分可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "可见金属支架结构",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "烧杯",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.95
          },
          {
            "left_id": "加热板",
            "right_id": "洗瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          },
          {
            "left_id": "加热板",
            "right_id": "未确认试剂",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.6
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
            "location": "画面中部偏右，坐在实验台前",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": true,
            "goggles": null,
            "gloves": false,
            "coat": true,
            "confidence": 0.9,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": false,
            "placement": "人物手持，靠近口部",
            "confidence": 0.6
          },
          {
            "item_id": "洗瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "readable",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "BIO...",
            "open": false,
            "sealed": true,
            "placement": "实验台面左侧",
            "confidence": 0.85
          },
          {
            "item_id": "烧杯",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "加热板中央",
            "confidence": 0.9
          }
        ],
        "zones": {
          "加热板": "实验台面",
          "烧杯": "实验台面",
          "洗瓶": "实验台面",
          "样品瓶": "实验台面",
          "通风橱": "背景实验区",
          "水龙头": "实验台后方",
          "铁架台": "背景实验台附近"
        },
        "scene_zone": "chemistry_lab",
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
                "name": "未确认试剂",
                "kind": "unknown"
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
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "unknown",
                "source": "unknown",
                "verified": false
              }
            }
          ],
          "location": "画面中部人物手中所持白色容器",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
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
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴手套",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": true,
                "body_visible": true,
                "goggles": null,
                "gloves": false,
                "coat": true
              }
            }
          ],
          "location": "画面中部偏右，坐在实验台前",
          "uncertainty": "其余 PPE 项看不清：护目镜",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_05.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签预检查置信度不足，不能确认标签问题；容器开闭预检查置信度不足",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "location": "画面中部人物手中所持白色容器"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.6
              }
            },
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "未确认试剂",
                "open": false,
                "sealed": false,
                "confidence": 0.6
              }
            },
            {
              "fact": "危害类别",
              "source": "unknown",
              "value": {
                "hazard_class": "unknown",
                "verified": false
              }
            }
          ],
          "location": "画面中部人物手中所持白色容器",
          "uncertainty": "置信度 0.60 低于阈值；置信度不足",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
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
