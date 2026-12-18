# 安全分析报告：synth_ppe_missing_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:10:49
- 处理耗时：9212 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 1）
- 状态分布：confirmed 1，uncertain 1
- 等级分布：high 1，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面中部偏左，站在通风橱前 / unknown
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
- 位置 / 来源帧：画面右下角成排透明瓶 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.60 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 3 个目标；视觉模型返回 14 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| screw_top_glass_bottle | 其他仪器 | 0.33 | 画面(67%,52%) | synth_ppe_missing_05.jpg | YOLO 检测到 screw_top_glass_bottle |
| 通风橱 | 安全与应急 | 0.95 | 画面左侧，人物身后 | synth_ppe_missing_05.jpg | 米白色柜体，带倾斜透明前窗，内部有操作空间，人物正将移液枪伸入其中操作；另一台米白色带倾斜透明前窗的柜体，与中部通风橱并排 |
| 移液枪 | 玻璃与塑料器皿 | 0.90 | 人物右手，伸入中部通风橱内 | synth_ppe_missing_05.jpg | 手持白色/浅色移液器，前端有细长吸头伸入柜内 |
| 烧杯 | 玻璃与塑料器皿 | 0.80 | 中部通风橱内部下方 | synth_ppe_missing_05.jpg | 柜内可见透明玻璃杯状容器，人物左手在其附近操作 |
| 样品瓶 | 玻璃与塑料器皿 | 0.75 | 画面右下角台面 | synth_ppe_missing_05.jpg | 多个棕色玻璃瓶和透明玻璃瓶并排摆放，带瓶盖；透明小瓶带白色瓶盖，位于洗瓶旁；多个透明塑料/玻璃瓶带白色瓶盖，成排摆放 |
| 洗瓶 | 玻璃与塑料器皿 | 0.70 | 画面左后方台面 | synth_ppe_missing_05.jpg | 白色塑料瓶带弯曲喷嘴，位于人物头部左后方 |
| 擦镜纸 | 通用工具与耗材 | 0.60 | 画面右下角台面 | synth_ppe_missing_05.jpg | 白色卷纸状物及叠放的白色纸巾，位于透明瓶旁 |
| 实验手套 | 通用工具与耗材 | 0.50 | 人物双手 | synth_ppe_missing_05.jpg | 人物双手未见明显手套 |
| 实验服 | 通用工具与耗材 | 0.50 | 人物身上 | synth_ppe_missing_05.jpg | 人物穿深色短袖T恤，未见明显实验服 |

### 未确认试剂容器

- 画面右下角成排透明瓶：标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3697 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 2 个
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
      "frame": "synth_ppe_missing_05.jpg",
      "facts": {
        "items": [
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.325,
            "location": "画面(67%,52%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              587.9,
              617.0,
              628.8,
              721.4
            ],
            "id": "screw_top_glass_bottle",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              587.9,
              617.0,
              628.8,
              721.4
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.95,
            "location": "画面左侧，人物身后",
            "evidence": "米白色柜体，带倾斜透明前窗，内部有操作空间，人物正将移液枪伸入其中操作；另一台米白色带倾斜透明前窗的柜体，与中部通风橱并排",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅部分可见，但结构特征与通风橱一致",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "米白色柜体，带倾斜透明前窗，内部有操作空间，人物正将移液枪伸入其中操作；另一台米白色带倾斜透明前窗的柜体，与中部通风橱并排",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "人物右手，伸入中部通风橱内",
            "evidence": "手持白色/浅色移液器，前端有细长吸头伸入柜内",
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
            "observation": "手持白色/浅色移液器，前端有细长吸头伸入柜内",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.8,
            "location": "中部通风橱内部下方",
            "evidence": "柜内可见透明玻璃杯状容器，人物左手在其附近操作",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被人物手臂和柜体遮挡",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "柜内可见透明玻璃杯状容器，人物左手在其附近操作",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面右下角台面",
            "evidence": "多个棕色玻璃瓶和透明玻璃瓶并排摆放，带瓶盖；透明小瓶带白色瓶盖，位于洗瓶旁；多个透明塑料/玻璃瓶带白色瓶盖，成排摆放",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不可辨认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多个棕色玻璃瓶和透明玻璃瓶并排摆放，带瓶盖；透明小瓶带白色瓶盖，位于洗瓶旁；多个透明塑料/玻璃瓶带白色瓶盖，成排摆放",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面右下角成排透明瓶",
            "evidence": "棕色玻璃瓶上有白色标签，但文字模糊不可读；透明玻璃瓶内有红色液体，瓶身标签不可读；瓶身有蓝色标签，但文字模糊不可读",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "棕色玻璃瓶上有白色标签，但文字模糊不可读；透明玻璃瓶内有红色液体，瓶身标签不可读；瓶身有蓝色标签，但文字模糊不可读",
            "inference": ""
          },
          {
            "name": "洗瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.7,
            "location": "画面左后方台面",
            "evidence": "白色塑料瓶带弯曲喷嘴，位于人物头部左后方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被人物遮挡",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洗瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色塑料瓶带弯曲喷嘴，位于人物头部左后方",
            "inference": ""
          },
          {
            "name": "擦镜纸",
            "category": "通用工具与耗材",
            "confidence": 0.6,
            "location": "画面右下角台面",
            "evidence": "白色卷纸状物及叠放的白色纸巾，位于透明瓶旁",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "可能为普通纸巾或擦镜纸，无法完全确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "擦镜纸",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "白色卷纸状物及叠放的白色纸巾，位于透明瓶旁",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "纸",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.5,
            "location": "人物身上",
            "evidence": "人物穿深色短袖T恤，未见明显实验服",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "未见实验服，仅记录人物着装情况",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验服",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人物穿深色短袖T恤，未见明显实验服",
            "inference": ""
          },
          {
            "name": "实验手套",
            "category": "通用工具与耗材",
            "confidence": 0.5,
            "location": "人物双手",
            "evidence": "人物双手未见明显手套",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "未见手套，仅记录操作状态",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验手套",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人物双手未见明显手套",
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
            "location": "画面中部偏左，站在通风橱前",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.85,
            "activity": "handling_chemicals",
            "chemical_handling": true,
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
            "placement": "画面右下角台面成排摆放",
            "confidence": 0.7
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "画面右下角成排透明瓶",
            "confidence": 0.6
          }
        ],
        "zones": {
          "通风橱": "通风橱操作区",
          "移液枪": "通风橱操作区",
          "烧杯": "通风橱操作区",
          "样品瓶": "台面",
          "未确认试剂": "台面",
          "洗瓶": "台面",
          "擦镜纸": "台面",
          "screw_top_glass_bottle": "台面"
        },
        "scene_zone": "化学实验室",
        "source_image": "synth_ppe_missing_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_05.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "high",
          "confidence": 0.85,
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
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "handling_chemicals",
                "chemical_handling": true
              }
            }
          ],
          "location": "画面中部偏左，站在通风橱前",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_05.jpg"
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右下角成排透明瓶"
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
            }
          ],
          "location": "画面右下角成排透明瓶",
          "uncertainty": "置信度 0.60 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_05.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
