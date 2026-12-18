# 安全分析报告：synth_food_or_drink_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:16:21
- 处理耗时：13858 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：confirmed 5
- 等级分布：medium 5
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.93
- 位置 / 来源帧：画面中部实验台面，烧杯右侧 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现瓶装水
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面右下方实验台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现面包
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 3. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面左下方前景实验台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现瓶装水
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 4. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面左中部实验台面，瓶装水左侧 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现面包片
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 5. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：画面右下方实验台面，面包包装周围 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现透明塑料袋
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 8 项物品；OCR 完成，读取 2 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 显微镜 | 光学与电学 | 0.95 | 画面中上部背景 | synth_food_or_drink_02.jpg | 可见显微镜镜筒、物镜转换器、载物台和底座 |
| vessel | 其他仪器 | 0.66 | 画面(23%,33%) | synth_food_or_drink_02.jpg | YOLO 检测到 vessel |
| 其他仪器 | 其他仪器 | 0.60 | 画面右侧背景 | synth_food_or_drink_02.jpg | 白色仪器底座及支架结构，部分被移液枪遮挡，无法确认具体型号 |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面中部偏左，大烧杯右侧 | synth_food_or_drink_02.jpg | 透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，部分被水瓶遮挡 |
| 移液枪 | 玻璃与塑料器皿 | 0.90 | 画面右侧背景，另一支移液枪 | synth_food_or_drink_02.jpg | 白色和蓝色移液枪，竖直放置在支架上；白色和蓝色移液枪，部分被遮挡 |

### 未确认试剂容器

- 画面左下方实验台面：标签不完整，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.46｜来源帧：synth_food_or_drink_02.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3970 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 5 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_food_or_drink_02.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.658,
            "location": "画面(23%,33%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              104.4,
              270.6,
              308.3,
              569.6
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              104.4,
              270.6,
              308.3,
              569.6
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面中部偏左，大烧杯右侧",
            "evidence": "透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，部分被水瓶遮挡",
            "source": "vlm",
            "label_text": "1000",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，部分被水瓶遮挡",
            "inference": ""
          },
          {
            "name": "显微镜",
            "category": "光学与电学",
            "confidence": 0.95,
            "location": "画面中上部背景",
            "evidence": "可见显微镜镜筒、物镜转换器、载物台和底座",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "显微镜",
            "class_id": "",
            "kind": "光学与电学",
            "bbox": [],
            "observation": "可见显微镜镜筒、物镜转换器、载物台和底座",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面右侧背景，另一支移液枪",
            "evidence": "白色和蓝色移液枪，竖直放置在支架上；白色和蓝色移液枪，部分被遮挡",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液枪",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色和蓝色移液枪，竖直放置在支架上；白色和蓝色移液枪，部分被遮挡",
            "inference": ""
          },
          {
            "name": "瓶装水",
            "category": "食品饮料",
            "confidence": 0.93,
            "location": "画面中部实验台面，烧杯右侧",
            "evidence": "透明塑料饮料瓶，标签可见“SANE”“WATER”等字样，瓶内为透明液体",
            "source": "ocr",
            "label_text": "SANE WATER",
            "inventory_id": "",
            "uncertainty": "标签不完整，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明塑料饮料瓶，标签可见“SANE”“WATER”等字样，瓶内为透明液体",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "ocr",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.6,
            "location": "画面右侧背景",
            "evidence": "白色仪器底座及支架结构，部分被移液枪遮挡，无法确认具体型号",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅见局部结构，无法确定仪器名称；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色仪器底座及支架结构，部分被移液枪遮挡，无法确认具体型号",
            "inference": ""
          },
          {
            "id": "water_bottle_foreground",
            "kind": "drink",
            "name": "瓶装水",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面左下方前景实验台面",
            "evidence": "透明塑料瓶横放，标签可见“WATER”字样，瓶内为透明液体",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "ocr",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "ocr",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料瓶横放，标签可见“WATER”字样，瓶内为透明液体",
            "inference": ""
          },
          {
            "id": "bread_package",
            "kind": "food",
            "name": "面包",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面右下方实验台面",
            "evidence": "透明塑料袋内可见面包及带绿色字样的包装",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "食品",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料袋内可见面包及带绿色字样的包装",
            "inference": ""
          },
          {
            "id": "bread_slice_package",
            "kind": "food",
            "name": "面包片",
            "category": "食品饮料",
            "confidence": 0.88,
            "location": "画面左中部实验台面，瓶装水左侧",
            "evidence": "打开的彩色包装袋内可见一片面包",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "食品",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "打开的彩色包装袋内可见一片面包",
            "inference": ""
          },
          {
            "id": "plastic_bag",
            "kind": "flammable",
            "name": "透明塑料袋",
            "category": "易燃/可燃物",
            "confidence": 0.86,
            "location": "画面右下方实验台面，面包包装周围",
            "evidence": "透明塑料袋包裹面包并铺展在台面上",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料袋包裹面包并铺展在台面上",
            "inference": ""
          },
          {
            "id": "food_wrapper",
            "kind": "flammable",
            "name": "食品包装袋",
            "category": "易燃/可燃物",
            "confidence": 0.82,
            "location": "画面左中部实验台面",
            "evidence": "彩色塑料食品包装袋，部分打开",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "彩色塑料食品包装袋，部分打开",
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
        "reagent_checks": [],
        "zones": {
          "vessel": "实验台面",
          "烧杯": "实验台面",
          "显微镜": "实验台面",
          "移液枪": "实验台面",
          "未确认试剂": "实验台面",
          "其他仪器": "实验台面",
          "water_bottle_foreground": "实验台面",
          "bread_package": "实验台面",
          "bread_slice_package": "实验台面",
          "plastic_bag": "实验台面",
          "food_wrapper": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_food_or_drink_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_02.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.93,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现瓶装水",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "ocr",
              "value": {
                "name": "瓶装水",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面中部实验台面，烧杯右侧",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_02.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现面包",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "面包",
                "kind": "food"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面右下方实验台面",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_02.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.86,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现透明塑料袋",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "透明塑料袋",
                "kind": "flammable"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面右下方实验台面，面包包装周围",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_02.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现瓶装水",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "ocr",
              "value": {
                "name": "瓶装水",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面左下方前景实验台面",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_02.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.88,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现面包片",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "面包片",
                "kind": "food"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面左中部实验台面，瓶装水左侧",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_02.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
