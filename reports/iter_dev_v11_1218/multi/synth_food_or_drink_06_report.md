# 安全分析报告：synth_food_or_drink_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:16:20
- 处理耗时：9128 ms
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
- 置信度：0.98
- 位置 / 来源帧：画面中央偏右的实验台面上，位于滴定管下方、烧杯左侧 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现香蕉
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. food_or_drink
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中央偏右，香蕉旁 / unknown
- 时间维度：单帧图像输入
- 证据：食品饮料识别置信度不足
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：置信度 0.50 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.30
- 位置 / 来源帧：画面右下方烧杯内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 6 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.50 | 画面中央偏右，香蕉旁 | synth_food_or_drink_06.jpg | 可见黑色矩形底座及金属夹持结构，可能为铁架台底座或夹具的一部分 |
| 滴定管 | 玻璃与塑料器皿 | 0.95 | 画面右上方，竖直固定在铁架台上 | synth_food_or_drink_06.jpg | 透明玻璃管身带刻度，下端有旋塞和尖嘴，竖直夹持在铁架台上 |
| 烧杯 | 玻璃与塑料器皿 | 0.95 | 画面右下方 | synth_food_or_drink_06.jpg | 透明玻璃容器，带倾倒嘴，内装无色透明液体 |
| 样品瓶 | 玻璃与塑料器皿 | 0.40 | 画面左下方塑料袋内 | synth_food_or_drink_06.jpg | 透明塑料袋中装有大量棕色颗粒状物，可能为样品或耗材，但容器为普通塑料袋而非明确样品瓶 |
| 铁架台 | 通用工具与耗材 | 0.90 | 画面右侧，滴定管后方及下方 | synth_food_or_drink_06.jpg | 黑色金属底座和夹持装置，用于固定滴定管 |

### 未确认试剂容器

- 画面右下方烧杯内：无标签，不能根据外观判断试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.37｜来源帧：synth_food_or_drink_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（2432 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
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
      "frame": "synth_food_or_drink_06.jpg",
      "facts": {
        "items": [
          {
            "name": "滴定管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右上方，竖直固定在铁架台上",
            "evidence": "透明玻璃管身带刻度，下端有旋塞和尖嘴，竖直夹持在铁架台上",
            "source": "vlm",
            "label_text": "可见刻度数字，如“25”等，无试剂标签",
            "inventory_id": "",
            "uncertainty": "管身部分超出画面，刻度数字不完整",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "滴定管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃管身带刻度，下端有旋塞和尖嘴，竖直夹持在铁架台上",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面右侧，滴定管后方及下方",
            "evidence": "黑色金属底座和夹持装置，用于固定滴定管",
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
            "observation": "黑色金属底座和夹持装置，用于固定滴定管",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右下方",
            "evidence": "透明玻璃容器，带倾倒嘴，内装无色透明液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，液体成分无法确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃容器，带倾倒嘴，内装无色透明液体",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.3,
            "location": "画面右下方烧杯内",
            "evidence": "烧杯内有无色透明液体，但无清晰标签或登记表依据",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，不能根据外观判断试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "烧杯内有无色透明液体，但无清晰标签或登记表依据",
            "inference": ""
          },
          {
            "name": "透明塑料袋",
            "category": "易燃/可燃物",
            "confidence": 0.9,
            "location": "画面左下方实验台面上",
            "evidence": "透明塑料袋内装有大量棕色颗粒状物，袋体为塑料材质，无标签",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否为实验室样品瓶，内容物性质不明",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "combustible",
            "bbox": [],
            "observation": "透明塑料袋内装有大量棕色颗粒状物，袋体为塑料材质，无标签",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "画面中央偏右，香蕉旁",
            "evidence": "可见黑色矩形底座及金属夹持结构，可能为铁架台底座或夹具的一部分",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "被香蕉和烧杯部分遮挡，无法确认具体仪器；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见黑色矩形底座及金属夹持结构，可能为铁架台底座或夹具的一部分",
            "inference": ""
          },
          {
            "id": "香蕉",
            "kind": "food",
            "name": "香蕉",
            "category": "食品饮料",
            "confidence": 0.98,
            "location": "画面中央偏右的实验台面上，位于滴定管下方、烧杯左侧",
            "evidence": "黄色香蕉皮已剥开，露出白色果肉，果肉一端有明显咬痕，旁边有碎屑",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "食物",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "黄色香蕉皮已剥开，露出白色果肉，果肉一端有明显咬痕，旁边有碎屑",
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
          "滴定管": "实验台面",
          "铁架台": "实验台面",
          "烧杯": "实验台面",
          "未确认试剂": "实验台面",
          "样品瓶": "实验台面",
          "其他仪器": "实验台面",
          "香蕉": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_food_or_drink_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_06.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.98,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现香蕉",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "香蕉",
                "kind": "food"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面中央偏右的实验台面上，位于滴定管下方、烧杯左侧",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_06.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "食品饮料识别置信度不足",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "vlm",
              "value": {
                "name": "其他仪器",
                "kind": "其他仪器"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面中央偏右，香蕉旁",
          "uncertainty": "置信度 0.50 低于阈值",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_06.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.3,
          "status": "uncertain",
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右下方烧杯内"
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
                "confidence": 0.3
              }
            }
          ],
          "location": "画面右下方烧杯内",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
