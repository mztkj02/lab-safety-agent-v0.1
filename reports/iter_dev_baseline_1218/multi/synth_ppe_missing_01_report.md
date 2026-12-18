# 安全分析报告：synth_ppe_missing_01

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_01.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:45
- 处理耗时：15568 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 1，uncertain 1
- 等级分布：medium 1，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：画面中央实验台前 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：通风橱内部 / unknown
- 时间维度：单帧图像输入
- 证据：标签可能无法辨认，但检查不完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少完整标签检查；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 16 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试剂瓶 | 其他仪器 | 0.90 | 通风橱内部 | synth_ppe_missing_01.jpg | 多个透明玻璃试剂瓶，部分带白色瓶盖和标签；多层搁架上排列多个透明玻璃试剂瓶，部分带标签；通风橱内可见多个玻璃试剂瓶和器皿 |
| 通风橱 | 安全与应急 | 0.98 | 画面右侧实验台上方 | synth_ppe_missing_01.jpg | 大型不锈钢通风橱，带透明视窗，内部可见玻璃器皿和试剂瓶 |
| 烧杯 | 玻璃与塑料器皿 | 0.95 | 画面左下角实验台 | synth_ppe_missing_01.jpg | 透明玻璃烧杯，位于电子天平右侧 |
| 量筒 | 玻璃与塑料器皿 | 0.90 | 画面中下部实验台 | synth_ppe_missing_01.jpg | 细长透明玻璃量筒，带刻度，位于烧杯后方 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.85 | 画面中下部实验台 | synth_ppe_missing_01.jpg | 透明锥形玻璃瓶，位于量筒附近 |
| 布氏漏斗 | 玻璃与塑料器皿 | 0.80 | 画面左下角实验台后方 | synth_ppe_missing_01.jpg | 白色漏斗状器皿，位于台面左侧后方 |
| 试管 | 玻璃与塑料器皿 | 0.75 | 通风橱内部 | synth_ppe_missing_01.jpg | 通风橱内可见细长玻璃管状器皿 |
| 电子天平 | 称量与测量 | 0.90 | 画面左下角实验台 | synth_ppe_missing_01.jpg | 白色底座、圆形金属称盘和前方显示屏，位于台面左侧 |
| 护目镜 | 通用工具与耗材 | 0.85 | 画面中央人物 | synth_ppe_missing_01.jpg | 人物佩戴眼镜，无法确认是否为护目镜 |
| 实验服 | 通用工具与耗材 | 0.80 | 画面中央人物 | synth_ppe_missing_01.jpg | 人物穿着浅灰色短袖上衣，未见明显实验服 |

### 未确认试剂容器

- 通风橱内部：标签文字模糊，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Hetero**｜置信度 0.81｜来源帧：synth_ppe_missing_01.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（4227 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 1 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_ppe_missing_01.jpg",
      "facts": {
        "items": [
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.98,
            "location": "画面右侧实验台上方",
            "evidence": "大型不锈钢通风橱，带透明视窗，内部可见玻璃器皿和试剂瓶",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "大型不锈钢通风橱，带透明视窗，内部可见玻璃器皿和试剂瓶",
            "inference": ""
          },
          {
            "name": "电子天平",
            "category": "称量与测量",
            "confidence": 0.9,
            "location": "画面左下角实验台",
            "evidence": "白色底座、圆形金属称盘和前方显示屏，位于台面左侧",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "电子天平",
            "class_id": "",
            "kind": "称量与测量",
            "bbox": [],
            "observation": "白色底座、圆形金属称盘和前方显示屏，位于台面左侧",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面左下角实验台",
            "evidence": "透明玻璃烧杯，位于电子天平右侧",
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
            "observation": "透明玻璃烧杯，位于电子天平右侧",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面中下部实验台",
            "evidence": "细长透明玻璃量筒，带刻度，位于烧杯后方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "细长透明玻璃量筒，带刻度，位于烧杯后方",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面中下部实验台",
            "evidence": "透明锥形玻璃瓶，位于量筒附近",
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
            "observation": "透明锥形玻璃瓶，位于量筒附近",
            "inference": ""
          },
          {
            "name": "布氏漏斗",
            "category": "玻璃与塑料器皿",
            "confidence": 0.8,
            "location": "画面左下角实验台后方",
            "evidence": "白色漏斗状器皿，位于台面左侧后方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "布氏漏斗",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色漏斗状器皿，位于台面左侧后方",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "通风橱内部",
            "evidence": "多个透明玻璃试剂瓶，部分带白色瓶盖和标签；多层搁架上排列多个透明玻璃试剂瓶，部分带标签；通风橱内可见多个玻璃试剂瓶和器皿",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个透明玻璃试剂瓶，部分带白色瓶盖和标签；多层搁架上排列多个透明玻璃试剂瓶，部分带标签；通风橱内可见多个玻璃试剂瓶和器皿",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.7,
            "location": "通风橱内部",
            "evidence": "透明玻璃瓶内装黄色液体，瓶身有标签但文字无法辨认；透明玻璃瓶内装无色液体，瓶身有标签但文字无法辨认；搁架上的玻璃瓶带标签，但标签文字无法清晰辨认；通风橱内玻璃瓶带标签，但文字无法辨认",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字模糊，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "透明玻璃瓶内装黄色液体，瓶身有标签但文字无法辨认；透明玻璃瓶内装无色液体，瓶身有标签但文字无法辨认；搁架上的玻璃瓶带标签，但标签文字无法清晰辨认；通风橱内玻璃瓶带标签，但文字无法辨认",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "通风橱内部",
            "evidence": "通风橱内可见细长玻璃管状器皿",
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
            "observation": "通风橱内可见细长玻璃管状器皿",
            "inference": ""
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.8,
            "location": "画面中央人物",
            "evidence": "人物穿着浅灰色短袖上衣，未见明显实验服",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否为实验服",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验服",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人物穿着浅灰色短袖上衣，未见明显实验服",
            "inference": ""
          },
          {
            "name": "护目镜",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面中央人物",
            "evidence": "人物佩戴眼镜，无法确认是否为护目镜",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否为防护护目镜",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "护目镜",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人物佩戴眼镜，无法确认是否为护目镜",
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
            "location": "画面中央实验台前",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.86,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "试剂瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "通风橱内搁架",
            "confidence": 0.82
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "通风橱内",
            "confidence": 0.78
          }
        ],
        "zones": {
          "通风橱": "通风橱",
          "电子天平": "实验台",
          "烧杯": "实验台",
          "量筒": "实验台",
          "锥形瓶": "实验台",
          "布氏漏斗": "实验台",
          "试剂瓶": "通风橱",
          "未确认试剂": "通风橱",
          "试管": "通风橱",
          "实验服": "人员",
          "护目镜": "人员"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_ppe_missing_01.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_01.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.86,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴护目镜、手套、实验服",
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
                "coat": false
              }
            }
          ],
          "location": "画面中央实验台前",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_01.jpg"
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
          "evidence": "标签可能无法辨认，但检查不完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "通风橱内部"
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
                "confidence": 0.78
              }
            }
          ],
          "location": "通风橱内部",
          "uncertainty": "缺少完整标签检查",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_01.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
