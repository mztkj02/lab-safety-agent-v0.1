# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-11 18:07:30
- 处理耗时：69263 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：uncertain 1
- 等级分布：uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左侧玻璃箱内 / unknown
- 时间维度：单帧图像输入
- 证据：标签区域不可见或未确认，不能据容器整体外观认定无标签
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要标签区域可见或二次裁剪复核；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 文件 | 其他仪器 | 0.90 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 纸张堆叠 |
| 塑料瓶 | 其他仪器 | 0.80 | 右侧桌面上 | synth_flammable_near_heat_04.jpg | 白色塑料瓶 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 左侧玻璃箱内 | synth_flammable_near_heat_04.jpg | 蓝色液体 |

### 未确认试剂容器

- 左侧玻璃箱内：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（59642 ms）：4 次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 结构化预检查补漏：reagent、flammable、spill
  - 补漏后 confidence 重试失败，保留 uncertain：无法从模型返回中解析 JSON：
{
    "items": [
        {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.532,
            "location": "画面(50%,50%)",
            "evidence": "YO
- **风险分析 Agent**（1 ms）：保留规则状态与等级 1 个
- **证据复核 Agent**：确认 0 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_flammable_near_heat_04.jpg",
      "facts": {
        "items": [
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.532,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              41.4,
              10.6,
              857.7,
              1260.3
            ],
            "bbox_norm_xyxy": [
              0.04564498346196251,
              0.00828125,
              0.9456449834619626,
              0.984609375
            ],
            "instance_id": "inst_d48f46de7d890248",
            "id": "inst_d48f46de7d890248",
            "class_id": "",
            "kind": "biosafety_cabinet",
            "bbox": [],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": "",
            "is_reagent": false,
            "active": false,
            "validation_error": "missing_confidence"
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "左侧玻璃箱内",
            "evidence": "蓝色液体",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              300.0,
              150.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.234375,
              0.16538037486218302,
              0.3515625
            ],
            "instance_id": "inst_d9b674163e33fadf",
            "id": "inst_d9b674163e33fadf",
            "class_id": "",
            "kind": "圆底烧瓶",
            "bbox": [],
            "observation": "蓝色液体",
            "inference": "",
            "is_reagent": true,
            "active": false,
            "validation_error": "missing_confidence"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "左侧玻璃箱内",
            "evidence": "火焰",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              350.0,
              250.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.2734375,
              0.2756339581036384,
              0.3125
            ],
            "instance_id": "inst_68ce7d98aa435822",
            "id": "inst_68ce7d98aa435822",
            "class_id": "",
            "kind": "未确认试剂",
            "bbox": [],
            "observation": "火焰",
            "inference": "",
            "is_reagent": true,
            "active": true,
            "validation_error": "missing_confidence"
          },
          {
            "name": "文件",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "右侧桌面上",
            "evidence": "纸张堆叠",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              550.0,
              350.0,
              650.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.6063947078280044,
              0.2734375,
              0.7166482910694597,
              0.3515625
            ],
            "instance_id": "inst_8c11d68cba7e9bf8",
            "id": "inst_8c11d68cba7e9bf8",
            "class_id": "",
            "kind": "文件",
            "bbox": [],
            "observation": "纸张堆叠",
            "inference": ""
          },
          {
            "name": "塑料瓶",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "右侧桌面上",
            "evidence": "白色塑料瓶",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              500.0,
              400.0,
              600.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.5512679162072768,
              0.3125,
              0.6615214994487321,
              0.390625
            ],
            "instance_id": "inst_750812b94a7917c2",
            "id": "inst_750812b94a7917c2",
            "class_id": "",
            "kind": "塑料瓶",
            "bbox": [],
            "observation": "白色塑料瓶",
            "inference": "",
            "is_reagent": false,
            "active": false,
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_68ce7d98aa435822",
            "right_id": "inst_d9b674163e33fadf",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": false,
            "confidence": 0.99
          },
          {
            "left_id": "inst_68ce7d98aa435822",
            "right_id": "inst_d9b674163e33fadf",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.8
          }
        ],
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
            "item_id": "inst_d9b674163e33fadf",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验室",
            "confidence": 0.99
          },
          {
            "item_id": "inst_68ce7d98aa435822",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "left side of the glass box",
            "confidence": 1.0
          }
        ],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "实验室中有各种化学设备和试剂。",
        "source_image": "synth_flammable_near_heat_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_04.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签区域不可见或未确认，不能据容器整体外观认定无标签",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "structured_fact",
              "value": {
                "name": "未确认试剂",
                "location": "左侧玻璃箱内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "missing",
                "label_check_complete": true,
                "label_region_visible": false,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 1.0
              }
            }
          ],
          "location": "左侧玻璃箱内",
          "uncertainty": "需要标签区域可见或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_04.jpg",
          "bbox_xyxy": [
            200.0,
            350.0,
            250.0,
            400.0
          ],
          "instance_id": "inst_68ce7d98aa435822",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "标签区域不可见或未确认，不能据容器整体外观认定无标签",
              "location": "左侧玻璃箱内",
              "uncertainty": "需要标签区域可见或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "structured_fact",
                  "value": {
                    "name": "未确认试剂",
                    "location": "左侧玻璃箱内"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "missing",
                    "label_check_complete": true,
                    "label_region_visible": false,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 1.0
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_04.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
