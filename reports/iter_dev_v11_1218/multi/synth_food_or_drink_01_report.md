# 安全分析报告：synth_food_or_drink_01

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_01.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:16:20
- 处理耗时：14683 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：confirmed 1
- 等级分布：medium 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面前景台面 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现带盖吸管塑料杯
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 7 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.90 | 画面中部偏右台面 | synth_food_or_drink_01.jpg | 白色塑料多孔试管架，呈长方体，带两排圆孔，位于烧杯前方 |
| 其他仪器 | 其他仪器 | 0.60 | 画面左侧中部台面 | synth_food_or_drink_01.jpg | 白色台式仪器外壳，带深色显示或按键区域，仅局部入镜；透明塑料盒状物，带盖，位于前景杯子左侧 |
| vessel | 其他仪器 | 0.58 | 画面(64%,13%) | synth_food_or_drink_01.jpg | YOLO 检测到 vessel |
| 烧杯 | 玻璃与塑料器皿 | 0.95 | 画面右上方台面 | synth_food_or_drink_01.jpg | 透明玻璃烧杯，杯身有白色刻度与文字，内装无色透明液体 |
| 样品瓶 | 玻璃与塑料器皿 | 0.55 | 试管架孔位内 | synth_food_or_drink_01.jpg | 试管架中可见小型透明容器及瓶盖，部分被架体遮挡 |

### 未确认试剂容器

- 画面前景杯中：无清晰试剂标签，不能根据颜色或容器猜测试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.67｜来源帧：synth_food_or_drink_01.jpg
- **Empty**｜置信度 0.63｜来源帧：synth_food_or_drink_01.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（2464 ms）：一次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 1 个
- **证据复核 Agent**：确认 1 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_food_or_drink_01.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.58,
            "location": "画面(64%,13%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              384.3,
              0.1,
              776.5,
              343.5
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              384.3,
              0.1,
              776.5,
              343.5
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右上方台面",
            "evidence": "透明玻璃烧杯，杯身有白色刻度与文字，内装无色透明液体",
            "source": "vlm",
            "label_text": "1000ml",
            "inventory_id": "",
            "uncertainty": "刻度部分被反光遮挡，但可确认是烧杯",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，杯身有白色刻度与文字，内装无色透明液体",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "画面中部偏右台面",
            "evidence": "白色塑料多孔试管架，呈长方体，带两排圆孔，位于烧杯前方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "词表未单列试管架，按其他仪器输出；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色塑料多孔试管架，呈长方体，带两排圆孔，位于烧杯前方",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.55,
            "location": "试管架孔位内",
            "evidence": "试管架中可见小型透明容器及瓶盖，部分被架体遮挡",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器被遮挡且较小，无法确认具体类型与数量",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "试管架中可见小型透明容器及瓶盖，部分被架体遮挡",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.6,
            "location": "画面左侧中部台面",
            "evidence": "白色台式仪器外壳，带深色显示或按键区域，仅局部入镜；透明塑料盒状物，带盖，位于前景杯子左侧",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观不完整，无法确认是否为实验耗材盒或其他仪器；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色台式仪器外壳，带深色显示或按键区域，仅局部入镜；透明塑料盒状物，带盖，位于前景杯子左侧",
            "inference": ""
          },
          {
            "name": "带盖吸管塑料杯",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面前景台面",
            "evidence": "透明塑料杯带盖并插有吸管，杯内为深褐色液体，杯身有冷凝水珠，杯盖有压印文字但非试剂标签",
            "source": "visual_appearance",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无清晰试剂标签，不能根据颜色或容器猜测试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明塑料杯带盖并插有吸管，杯内为深褐色液体，杯身有冷凝水珠，杯盖有压印文字但非试剂标签",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual_appearance",
            "material": "塑料",
            "near_heat": false,
            "touching": false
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
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "试管架孔位内",
            "confidence": 0.55
          }
        ],
        "zones": {
          "带盖吸管塑料杯": "实验台面",
          "烧杯": "实验台面",
          "试管架": "实验台面",
          "样品瓶": "实验台面",
          "其他仪器": "实验台面",
          "vessel": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_food_or_drink_01.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_01.jpg",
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
          "evidence": "实验区（实验台面）内出现带盖吸管塑料杯",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual_appearance",
              "value": {
                "name": "带盖吸管塑料杯",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面前景台面",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_01.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
