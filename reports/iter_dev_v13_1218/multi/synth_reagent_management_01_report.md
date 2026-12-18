# 安全分析报告：synth_reagent_management_01

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_reagent_management_01.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:25:46
- 处理耗时：12462 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 2
- 等级分布：medium 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：画面左下方，铁架台底座旁 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证；逐容器预检查确认试剂容器敞口未封
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001', 'RR-REAGENT-OPEN-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.82
- 位置 / 来源帧：画面左下方，黑色盖小瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 4 个目标；视觉模型返回 11 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| vessel | 其他仪器 | 0.73 | 画面(85%,50%) | synth_reagent_management_01.jpg | YOLO 检测到 vessel |
| 样品瓶 | 玻璃与塑料器皿 | 0.90 | 画面左下方，铁架台底座旁 | synth_reagent_management_01.jpg | 三个细长圆柱形透明玻璃瓶，瓶口为螺纹口，瓶身贴有白色矩形标签，瓶内装有透明液体；一个带白色螺纹盖的透明玻璃瓶，瓶身圆鼓，内装淡黄色透明液体；小型透明玻璃瓶，带黑色螺纹盖，瓶内可见少量透明液体 |
| 烧杯 | 玻璃与塑料器皿 | 0.90 | 画面右下方，白色螺纹盖玻璃瓶前方 | synth_reagent_management_01.jpg | 小型透明玻璃烧杯，杯口有倾倒嘴，内装少量透明液体 |
| 玻璃导管 | 玻璃与塑料器皿 | 0.75 | 画面中下部，实验台面上斜放 | synth_reagent_management_01.jpg | 一根细长透明玻璃管，斜置于台面，一端靠近烧杯，另一端靠近左下方 |
| 铁架台 | 通用工具与耗材 | 0.85 | 画面左侧及左下方 | synth_reagent_management_01.jpg | 可见金属底座、竖直金属杆及上方夹持结构 |
| 镊子 | 通用工具与耗材 | 0.70 | 画面下方中央，实验台面上 | synth_reagent_management_01.jpg | 两把细长金属工具斜放在台面上，前端尖细，外观类似镊子 |

### 未确认试剂容器

- 画面左下方，黑色盖小瓶内：无标签，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.26｜来源帧：synth_reagent_management_01.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3847 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 2 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_reagent_management_01.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.73,
            "location": "画面(85%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              642.6,
              429.2,
              904.5,
              845.6
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              642.6,
              429.2,
              904.5,
              845.6
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面左下方，铁架台底座旁",
            "evidence": "三个细长圆柱形透明玻璃瓶，瓶口为螺纹口，瓶身贴有白色矩形标签，瓶内装有透明液体；一个带白色螺纹盖的透明玻璃瓶，瓶身圆鼓，内装淡黄色透明液体；小型透明玻璃瓶，带黑色螺纹盖，瓶内可见少量透明液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，无法确认瓶内试剂名称",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "三个细长圆柱形透明玻璃瓶，瓶口为螺纹口，瓶身贴有白色矩形标签，瓶内装有透明液体；一个带白色螺纹盖的透明玻璃瓶，瓶身圆鼓，内装淡黄色透明液体；小型透明玻璃瓶，带黑色螺纹盖，瓶内可见少量透明液体",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面右下方，白色螺纹盖玻璃瓶前方",
            "evidence": "小型透明玻璃烧杯，杯口有倾倒嘴，内装少量透明液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，无法确认液体名称",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "小型透明玻璃烧杯，杯口有倾倒嘴，内装少量透明液体",
            "inference": ""
          },
          {
            "name": "玻璃导管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面中下部，实验台面上斜放",
            "evidence": "一根细长透明玻璃管，斜置于台面，一端靠近烧杯，另一端靠近左下方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认具体用途",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃导管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "一根细长透明玻璃管，斜置于台面，一端靠近烧杯，另一端靠近左下方",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面左侧及左下方",
            "evidence": "可见金属底座、竖直金属杆及上方夹持结构",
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
            "observation": "可见金属底座、竖直金属杆及上方夹持结构",
            "inference": ""
          },
          {
            "name": "镊子",
            "category": "通用工具与耗材",
            "confidence": 0.7,
            "location": "画面下方中央，实验台面上",
            "evidence": "两把细长金属工具斜放在台面上，前端尖细，外观类似镊子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被画面边缘截断，无法完全确认具体类型",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "镊子",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "两把细长金属工具斜放在台面上，前端尖细，外观类似镊子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.9,
            "location": "画面左下方，黑色盖小瓶内",
            "evidence": "三个玻璃瓶内均装有透明液体，瓶身白色标签无清晰可读文字；瓶内装有淡黄色透明液体，未见清晰标签；烧杯内装有少量透明液体，无标签；小瓶内可见少量透明液体，无标签",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "三个玻璃瓶内均装有透明液体，瓶身白色标签无清晰可读文字；瓶内装有淡黄色透明液体，未见清晰标签；烧杯内装有少量透明液体，无标签；小瓶内可见少量透明液体，无标签",
            "inference": ""
          },
          {
            "id": "蓝色织物",
            "kind": "combustible",
            "name": "蓝色织物",
            "category": "易燃/可燃物",
            "confidence": 0.78,
            "location": "画面右上方实验台面",
            "evidence": "台面上有一团深蓝色织物状物品，外观类似抹布或布料",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "织物",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "台面上有一团深蓝色织物状物品，外观类似抹布或布料",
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
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "实验台面直立",
            "confidence": 0.86
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台面直立",
            "confidence": 0.82
          }
        ],
        "zones": {
          "vessel": "实验台面",
          "样品瓶": "实验台面",
          "烧杯": "实验台面",
          "玻璃导管": "实验台面",
          "铁架台": "实验台面",
          "镊子": "实验台面",
          "未确认试剂": "实验台面",
          "蓝色织物": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_reagent_management_01.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_reagent_management_01.jpg",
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
              "source": "vlm",
              "value": {
                "name": "样品瓶",
                "location": "画面左下方，铁架台底座旁"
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
                "name": "样品瓶",
                "open": true,
                "sealed": false,
                "confidence": 0.86
              }
            },
            {
              "fact": "危害类别",
              "source": "vlm",
              "value": {
                "hazard_class": "",
                "verified": false
              }
            }
          ],
          "location": "画面左下方，铁架台底座旁",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_reagent_management_01.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.82,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左下方，黑色盖小瓶内"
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
                "confidence": 0.82
              }
            }
          ],
          "location": "画面左下方，黑色盖小瓶内",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_reagent_management_01.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
