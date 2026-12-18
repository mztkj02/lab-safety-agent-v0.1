# 安全分析报告：synth_reagent_management_03

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_reagent_management_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:52
- 处理耗时：9838 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：confirmed 1
- 等级分布：medium 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：画面左前方烧杯内 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证；逐容器预检查确认试剂容器敞口未封
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001', 'RR-REAGENT-OPEN-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 7 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| vessel | 其他仪器 | 0.37 | 画面(70%,78%) | synth_reagent_management_03.jpg | YOLO 检测到 vessel |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面左前方实验台面 | synth_reagent_management_03.jpg | 透明玻璃烧杯，带倾倒嘴和刻度，内盛透明液体，杯壁有水珠 |
| 培养皿 | 玻璃与塑料器皿 | 0.95 | 画面右前方实验台面 | synth_reagent_management_03.jpg | 透明圆形浅皿，皿盖斜靠在皿体上，位于烧杯右侧 |
| 量筒 | 玻璃与塑料器皿 | 0.93 | 画面右侧中后方实验台面 | synth_reagent_management_03.jpg | 透明玻璃量筒，带密集刻度，竖直放置，位于培养皿后方 |
| 分液漏斗 | 玻璃与塑料器皿 | 0.88 | 画面中上部背景 | synth_reagent_management_03.jpg | 透明玻璃漏斗状器皿，上部呈锥形，下部有旋塞和细管，由铁架台夹持 |
| 铁架台 | 通用工具与耗材 | 0.90 | 画面中部背景 | synth_reagent_management_03.jpg | 金属立杆和底座，立杆上装有夹持装置，用于固定上方玻璃漏斗 |
| 铁夹 | 通用工具与耗材 | 0.85 | 画面中上部背景铁架台上 | synth_reagent_management_03.jpg | 黑色金属夹持装置，固定在铁架台立杆上并夹持玻璃漏斗 |

### 未确认试剂容器

- 画面左前方烧杯内：仅见透明液体，无标签，不能根据外观判断试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.79｜来源帧：synth_reagent_management_03.jpg
- **Homo**｜置信度 0.49｜来源帧：synth_reagent_management_03.jpg
- **Hetero**｜置信度 0.40｜来源帧：synth_reagent_management_03.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（1851 ms）：一次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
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
      "frame": "synth_reagent_management_03.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.373,
            "location": "画面(70%,78%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              383.7,
              920.1,
              889.3,
              1075.1
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              383.7,
              920.1,
              889.3,
              1075.1
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面左前方实验台面",
            "evidence": "透明玻璃烧杯，带倾倒嘴和刻度，内盛透明液体，杯壁有水珠",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "刻度文字不清晰，无法确认具体容量",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，带倾倒嘴和刻度，内盛透明液体，杯壁有水珠",
            "inference": ""
          },
          {
            "name": "培养皿",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右前方实验台面",
            "evidence": "透明圆形浅皿，皿盖斜靠在皿体上，位于烧杯右侧",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "培养皿",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明圆形浅皿，皿盖斜靠在皿体上，位于烧杯右侧",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.93,
            "location": "画面右侧中后方实验台面",
            "evidence": "透明玻璃量筒，带密集刻度，竖直放置，位于培养皿后方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "刻度数字不清晰，无法确认量程",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃量筒，带密集刻度，竖直放置，位于培养皿后方",
            "inference": ""
          },
          {
            "name": "分液漏斗",
            "category": "玻璃与塑料器皿",
            "confidence": 0.88,
            "location": "画面中上部背景",
            "evidence": "透明玻璃漏斗状器皿，上部呈锥形，下部有旋塞和细管，由铁架台夹持",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "上部被画面边缘截断，具体类型可能为分液漏斗或滴液漏斗",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "分液漏斗",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃漏斗状器皿，上部呈锥形，下部有旋塞和细管，由铁架台夹持",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面中部背景",
            "evidence": "金属立杆和底座，立杆上装有夹持装置，用于固定上方玻璃漏斗",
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
            "observation": "金属立杆和底座，立杆上装有夹持装置，用于固定上方玻璃漏斗",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面中上部背景铁架台上",
            "evidence": "黑色金属夹持装置，固定在铁架台立杆上并夹持玻璃漏斗",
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
            "observation": "黑色金属夹持装置，固定在铁架台立杆上并夹持玻璃漏斗",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.0,
            "location": "画面左前方烧杯内",
            "evidence": "烧杯内盛有透明液体，但无清晰标签或登记表信息",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅见透明液体，无标签，不能根据外观判断试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "烧杯内盛有透明液体，但无清晰标签或登记表信息",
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
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "烧杯内",
            "confidence": 0.86
          }
        ],
        "zones": {
          "烧杯": "实验台面",
          "培养皿": "实验台面",
          "量筒": "实验台面",
          "铁架台": "实验台面",
          "分液漏斗": "实验台面",
          "铁夹": "实验台面",
          "vessel": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_reagent_management_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_reagent_management_03.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "medium",
          "confidence": 0.86,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证；逐容器预检查确认试剂容器敞口未封",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左前方烧杯内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "missing",
                "label_check_complete": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.86
              }
            },
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "未确认试剂",
                "open": true,
                "sealed": false,
                "confidence": 0.86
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
          "location": "画面左前方烧杯内",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_reagent_management_03.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
