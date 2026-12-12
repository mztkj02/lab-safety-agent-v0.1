# 安全分析报告：synth_confuse_12

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_confuse_12.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-12 18:59:55
- 处理耗时：39541 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：0（其中高风险 0）
- 状态分布：无
- 等级分布：无
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 6 项物品；OCR 完成，读取 3 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 笔 | 其他仪器 | 0.99 | 中间偏右 | synth_confuse_12.jpg | 黑色签字笔，放在白色布上 |
| 笔记本 | 其他仪器 | 0.99 | 中间偏右 | synth_confuse_12.jpg | 螺旋装订的纸张，放在白色布上 |
| vessel | 其他仪器 | 0.33 | 画面(19%,40%) | synth_confuse_12.jpg | YOLO 检测到 vessel |
| 试管 | 玻璃与塑料器皿 | 0.99 | 右下角 | synth_confuse_12.jpg | 透明圆柱形容器，排列整齐 |

### 未确认试剂容器

- 右上角：试剂名称未经 OCR 标签或登记表确认
- 左上角：试剂名称未经 OCR 标签或登记表确认
- 右上角：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.83｜来源帧：synth_confuse_12.jpg
- **Empty**｜置信度 0.40｜来源帧：synth_confuse_12.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（28594 ms）：2 次 VLM 获取结构化事实，规则候选 0 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
  - 规则引擎未产生候选（可能画面正常，也可能结构化事实不足）
- **风险分析 Agent**：保留规则状态与等级 0 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
  "model": "glm-4v-flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_confuse_12.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.334,
            "location": "画面(19%,40%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              118.1,
              387.3,
              229.3,
              642.3
            ],
            "bbox_norm_xyxy": [
              0.13020948180815875,
              0.30257812500000003,
              0.2528114663726571,
              0.5017968749999999
            ],
            "instance_id": "inst_8f1717bcb88dba6d",
            "id": "inst_8f1717bcb88dba6d",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              118.1,
              387.3,
              229.3,
              642.3
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右下角",
            "evidence": "透明圆柱形容器，排列整齐",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              400.0,
              500.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.3125,
              0.5512679162072768,
              0.46875
            ],
            "instance_id": "inst_cebc64d896688633",
            "id": "inst_cebc64d896688633",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              300.0,
              400.0,
              500.0,
              600.0
            ],
            "observation": "透明圆柱形容器，排列整齐",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "左上角",
            "evidence": "带有不同颜色盖子的瓶子，上面有标签",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              150.0,
              200.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.1171875,
              0.2205071664829107,
              0.1953125
            ],
            "instance_id": "inst_68d4cebf84f1d6e6",
            "id": "inst_68d4cebf84f1d6e6",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              50.0,
              150.0,
              200.0,
              250.0
            ],
            "observation": "带有不同颜色盖子的瓶子，上面有标签",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "右上角",
            "evidence": "带有红色盖子的瓶子，上面有标签",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              350.0,
              100.0,
              450.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.38588754134509373,
              0.078125,
              0.4961411245865491,
              0.15625
            ],
            "instance_id": "inst_5240fed042ed5d4d",
            "id": "inst_5240fed042ed5d4d",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              350.0,
              100.0,
              450.0,
              200.0
            ],
            "observation": "带有红色盖子的瓶子，上面有标签",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "右上角",
            "evidence": "带有粉色盖子的瓶子，上面有标签",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              100.0,
              550.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.078125,
              0.6063947078280044,
              0.15625
            ],
            "instance_id": "inst_9654616e99b83a07",
            "id": "inst_9654616e99b83a07",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              450.0,
              100.0,
              550.0,
              200.0
            ],
            "observation": "带有粉色盖子的瓶子，上面有标签",
            "inference": ""
          },
          {
            "name": "笔记本",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏右",
            "evidence": "螺旋装订的纸张，放在白色布上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              200.0,
              400.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.15625,
              0.4410143329658214,
              0.234375
            ],
            "instance_id": "inst_25030d6db2d83660",
            "id": "inst_25030d6db2d83660",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              250.0,
              200.0,
              400.0,
              300.0
            ],
            "observation": "螺旋装订的纸张，放在白色布上",
            "inference": ""
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏右",
            "evidence": "黑色签字笔，放在白色布上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              280.0,
              220.0,
              320.0,
              260.0
            ],
            "bbox_norm_xyxy": [
              0.308710033076075,
              0.171875,
              0.3528114663726571,
              0.203125
            ],
            "instance_id": "inst_c44c0d91f6eb7ccc",
            "id": "inst_c44c0d91f6eb7ccc",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              280.0,
              220.0,
              320.0,
              260.0
            ],
            "observation": "黑色签字笔，放在白色布上",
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
            "item_id": "bottle1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 1.0
          },
          {
            "item_id": "bottle2",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "detached",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 1.0
          },
          {
            "item_id": "bottle3",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "on_table",
            "confidence": 1.0
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "synth_confuse_12.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_12.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
