# 安全分析报告：synth_food_or_drink_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:18:42
- 处理耗时：7641 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，uncertain 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中下部前景玻璃槽内 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台）内出现带盖吸管塑料杯
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧边缘 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 预检查置信度不足，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：置信度 0.60 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中上部锥形瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 12 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.95 | 画面右侧 | synth_food_or_drink_04.jpg | 透明材质的多孔试管架，用于竖直放置多支试管 |
| 塑料杯 | 其他仪器 | 0.90 | 画面中下部前景玻璃槽内 | synth_food_or_drink_04.jpg | 透明塑料杯，内装乳白色液体及黑色颗粒，插有透明吸管 |
| conical_flask | 其他仪器 | 0.83 | 画面(36%,32%) | synth_food_or_drink_04.jpg | YOLO 检测到 conical_flask |
| 其他仪器 | 其他仪器 | 0.75 | 画面中下部前景 | synth_food_or_drink_04.jpg | 透明玻璃槽体，内部有透明液体，右侧连接带红色旋钮的白色阀门及透明软管，疑似水浴或循环装置 |
| 通风橱 | 安全与应急 | 0.80 | 画面上方及背景实验台区域 | synth_food_or_drink_04.jpg | 实验台上方可见通风橱照明与排风结构 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.98 | 画面中上部偏左的实验台上 | synth_food_or_drink_04.jpg | 透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线 |
| 试管 | 玻璃与塑料器皿 | 0.97 | 画面右侧试管架中 | synth_food_or_drink_04.jpg | 多支透明玻璃试管竖直排列在试管架上 |
| 样品瓶 | 玻璃与塑料器皿 | 0.85 | 画面左侧实验台架上 | synth_food_or_drink_04.jpg | 多个小型透明玻璃瓶，带瓶盖，放置在金属架上 |
| 玻璃导管 | 玻璃与塑料器皿 | 0.70 | 画面右下部 | synth_food_or_drink_04.jpg | 透明玻璃管状部件，与白色阀门连接 |
| 铁架台 | 通用工具与耗材 | 0.90 | 画面左侧及中左部实验台 | synth_food_or_drink_04.jpg | 金属立柱与底座组成的支架，带有夹持部件 |
| 铁夹 | 通用工具与耗材 | 0.85 | 画面左侧铁架台上 | synth_food_or_drink_04.jpg | 固定在金属立柱上的夹持部件 |

### 未确认试剂容器

- 画面中上部锥形瓶内：无标签或标签不可见，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.57｜来源帧：synth_food_or_drink_04.jpg
- **Empty**｜置信度 0.28｜来源帧：synth_food_or_drink_04.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3136 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_food_or_drink_04.jpg",
      "facts": {
        "items": [
          {
            "name": "conical_flask",
            "category": "其他仪器",
            "confidence": 0.83,
            "location": "画面(36%,32%)",
            "evidence": "YOLO 检测到 conical_flask",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              222.9,
              212.1,
              433.2,
              613.2
            ],
            "id": "conical_flask",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              222.9,
              212.1,
              433.2,
              613.2
            ],
            "observation": "YOLO 检测到 conical_flask",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面中上部偏左的实验台上",
            "evidence": "透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "锥形瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.97,
            "location": "画面右侧试管架中",
            "evidence": "多支透明玻璃试管竖直排列在试管架上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多支透明玻璃试管竖直排列在试管架上",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.95,
            "location": "画面右侧",
            "evidence": "透明材质的多孔试管架，用于竖直放置多支试管",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明材质的多孔试管架，用于竖直放置多支试管",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面左侧实验台架上",
            "evidence": "多个小型透明玻璃瓶，带瓶盖，放置在金属架上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶身标签文字模糊，无法确认内容",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多个小型透明玻璃瓶，带瓶盖，放置在金属架上",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面左侧及中左部实验台",
            "evidence": "金属立柱与底座组成的支架，带有夹持部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "金属立柱与底座组成的支架，带有夹持部件",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面左侧铁架台上",
            "evidence": "固定在金属立柱上的夹持部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁夹",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "固定在金属立柱上的夹持部件",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.8,
            "location": "画面上方及背景实验台区域",
            "evidence": "实验台上方可见通风橱照明与排风结构",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅见局部结构，无法完全确认整体设备",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "实验台上方可见通风橱照明与排风结构",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面中上部锥形瓶内",
            "evidence": "样品瓶内可见液体，但标签文字模糊不可辨；锥形瓶内装有透明液体，无清晰标签",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签或标签不可见，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "样品瓶内可见液体，但标签文字模糊不可辨；锥形瓶内装有透明液体，无清晰标签",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面中下部前景",
            "evidence": "透明玻璃槽体，内部有透明液体，右侧连接带红色旋钮的白色阀门及透明软管，疑似水浴或循环装置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "设备具体名称无法确认；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明玻璃槽体，内部有透明液体，右侧连接带红色旋钮的白色阀门及透明软管，疑似水浴或循环装置",
            "inference": ""
          },
          {
            "name": "带盖吸管塑料杯",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面中下部前景玻璃槽内",
            "evidence": "透明塑料杯，内装乳白色液体及黑色颗粒，插有透明吸管，呈饮品外观",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "非标准实验室器皿，具体用途不明；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料杯",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明塑料杯，内装乳白色液体及黑色颗粒，插有透明吸管，呈饮品外观",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "玻璃导管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.7,
            "location": "画面右下部",
            "evidence": "透明玻璃管状部件，与白色阀门连接",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被遮挡，具体连接方式不完全可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃导管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃管状部件，与白色阀门连接",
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面左侧边缘",
            "visible": true,
            "face_visible": false,
            "hands_visible": false,
            "body_visible": false,
            "goggles": null,
            "gloves": null,
            "coat": null,
            "confidence": 0.6,
            "activity": "other",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "画面左侧实验台金属架上",
            "confidence": 0.7
          }
        ],
        "zones": {
          "塑料杯": "实验台",
          "锥形瓶": "实验台",
          "试管": "实验台",
          "试管架": "实验台",
          "样品瓶": "实验台",
          "铁架台": "实验台",
          "其他仪器": "实验台",
          "通风橱": "实验台"
        },
        "scene_zone": "实验台",
        "source_image": "synth_food_or_drink_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_04.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "实验区（实验台）内出现带盖吸管塑料杯",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "vlm",
              "value": {
                "name": "带盖吸管塑料杯",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台"
            }
          ],
          "location": "画面中下部前景玻璃槽内",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg"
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
          "evidence": "PPE 预检查置信度不足，不能确认缺失",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": false,
                "body_visible": false,
                "goggles": null,
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "other",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面左侧边缘",
          "uncertainty": "置信度 0.60 低于阈值",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面中上部锥形瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "vlm_unconfirmed",
              "value": {
                "label_status": "",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": null,
                "ocr_complete": null,
                "confidence": 0.6
              }
            }
          ],
          "location": "画面中上部锥形瓶内",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
