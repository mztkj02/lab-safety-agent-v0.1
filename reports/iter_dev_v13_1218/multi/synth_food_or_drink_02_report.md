# 安全分析报告：synth_food_or_drink_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:25:23
- 处理耗时：9627 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 4
- 等级分布：low 1，medium 3
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面右下方台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现面包
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面左下方台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现瓶装饮料
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 3. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面左中部台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现面包
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 4. food_or_drink
- 等级：low
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中部，烧杯右侧 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现瓶装饮料
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 9 项物品；OCR 完成，读取 2 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 显微镜 | 光学与电学 | 0.95 | 画面中上部背景 | synth_food_or_drink_02.jpg | 可见显微镜镜筒、物镜转换器、载物台和底座 |
| 移液枪架 | 其他仪器 | 0.80 | 画面右侧 | synth_food_or_drink_02.jpg | 白色支架，用于放置移液枪 |
| vessel | 其他仪器 | 0.66 | 画面(23%,33%) | synth_food_or_drink_02.jpg | YOLO 检测到 vessel |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面中部偏左，大烧杯右侧 | synth_food_or_drink_02.jpg | 透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，内装少量透明液体 |
| 移液枪 | 玻璃与塑料器皿 | 0.90 | 画面右上角 | synth_food_or_drink_02.jpg | 白色与蓝色移液枪，竖直放置于支架上；另一支白色与蓝色移液枪，部分被画面边缘裁切 |
| 样品瓶 | 玻璃与塑料器皿 | 0.75 | 画面中部背景，显微镜左侧 | synth_food_or_drink_02.jpg | 细长透明小瓶，竖直放置 |

### 未确认试剂容器

- 画面左下方，透明塑料瓶：标签被遮挡且不完整，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（4032 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 5 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
            "evidence": "透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，内装少量透明液体",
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
            "observation": "透明玻璃烧杯，带刻度，内装透明液体；较小的透明玻璃烧杯，内装少量透明液体",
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
            "location": "画面右上角",
            "evidence": "白色与蓝色移液枪，竖直放置于支架上；另一支白色与蓝色移液枪，部分被画面边缘裁切",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被裁切",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液枪",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色与蓝色移液枪，竖直放置于支架上；另一支白色与蓝色移液枪，部分被画面边缘裁切",
            "inference": ""
          },
          {
            "name": "移液枪架",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面右侧",
            "evidence": "白色支架，用于放置移液枪",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液枪架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色支架，用于放置移液枪",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面中部背景，显微镜左侧",
            "evidence": "细长透明小瓶，竖直放置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远，细节不清",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "细长透明小瓶，竖直放置",
            "inference": ""
          },
          {
            "name": "瓶装饮料",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面中部，烧杯右侧",
            "evidence": "透明塑料瓶，蓝色标签可见“SANE”“WATER”等字样，为瓶装饮料",
            "source": "ocr",
            "label_text": "SANE... WATEN...",
            "inventory_id": "",
            "uncertainty": "标签被遮挡且不完整，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明塑料瓶，蓝色标签可见“SANE”“WATER”等字样，为瓶装饮料",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "ocr",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "id": "饮料瓶_左下",
            "kind": "drink",
            "name": "瓶装饮料",
            "category": "食品饮料",
            "confidence": 0.88,
            "location": "画面左下方台面",
            "evidence": "透明塑料瓶，标签可见“WATER”字样，为瓶装饮料",
            "active": false,
            "hazard_class": "",
            "identity_source": "ocr",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "ocr",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料瓶，标签可见“WATER”字样，为瓶装饮料",
            "inference": ""
          },
          {
            "id": "面包_包装袋",
            "kind": "food",
            "name": "面包",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面右下方台面",
            "evidence": "透明塑料袋内可见面包，包装上有绿色圆形标签",
            "active": false,
            "hazard_class": "",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料袋内可见面包，包装上有绿色圆形标签",
            "inference": ""
          },
          {
            "id": "面包_拆封包装",
            "kind": "food",
            "name": "面包",
            "category": "食品饮料",
            "confidence": 0.88,
            "location": "画面左中部台面",
            "evidence": "拆封的彩色包装袋内可见一片面包",
            "active": false,
            "hazard_class": "",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "拆封的彩色包装袋内可见一片面包",
            "inference": ""
          },
          {
            "id": "塑料袋_右下",
            "kind": "flammable",
            "name": "透明塑料袋",
            "category": "易燃/可燃物",
            "confidence": 0.85,
            "location": "画面右下方台面",
            "evidence": "透明塑料袋包裹面包，材质为塑料",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料袋包裹面包，材质为塑料",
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
            "label_text": "SANE WATER",
            "open": false,
            "sealed": true,
            "placement": "台面直立",
            "confidence": 0.85
          }
        ],
        "zones": {
          "vessel": "实验台面",
          "烧杯": "实验台面",
          "显微镜": "实验台面",
          "移液枪": "实验台面",
          "移液枪架": "实验台面",
          "样品瓶": "实验台面",
          "未确认试剂": "实验台面",
          "饮料瓶_左下": "实验台面",
          "面包_包装袋": "实验台面",
          "面包_拆封包装": "实验台面",
          "塑料袋_右下": "实验台面"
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
          "severity": "low",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现瓶装饮料",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "ocr",
              "value": {
                "name": "瓶装饮料",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面中部，烧杯右侧",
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
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现透明塑料袋",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "vlm",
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
          "location": "画面右下方台面",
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
              "source": "vlm",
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
          "location": "画面右下方台面",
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
          "evidence": "实验区（实验台面）内出现瓶装饮料",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "ocr",
              "value": {
                "name": "瓶装饮料",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面左下方台面",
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
          "evidence": "实验区（实验台面）内出现面包",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "vlm",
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
          "location": "画面左中部台面",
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
