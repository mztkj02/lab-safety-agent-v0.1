# 安全分析报告：synth_spill_or_obstruction_07

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_spill_or_obstruction_07.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:59
- 处理耗时：6768 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 2，uncertain 1
- 等级分布：medium 2，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中央偏右走廊内 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 2. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.86
- 位置 / 来源帧：画面左侧墙边、消防箱下方及推车左侧 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧货架及推车附近 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 5 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.72 | 画面右侧货架 | synth_spill_or_obstruction_07.jpg | 金属网篮推车内放置多个塑料瓶、盒状物和容器，部分为实验室用品，但具体仪器无法确认；右侧多层金属货架上摆放纸箱、塑料盒及多种物品，部分可能为实验室用品 |
| 灭火器 | 安全与应急 | 0.98 | 画面左侧墙面红色消防箱内 | synth_spill_or_obstruction_07.jpg | 红色消防箱门打开，内部可见红色灭火器瓶体及顶部阀门、软管 |

### 未确认试剂容器

- 画面右侧货架及推车附近：标签不可读，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3903 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 2 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_spill_or_obstruction_07.jpg",
      "facts": {
        "items": [
          {
            "name": "灭火器",
            "category": "安全与应急",
            "confidence": 0.98,
            "location": "画面左侧墙面红色消防箱内",
            "evidence": "红色消防箱门打开，内部可见红色灭火器瓶体及顶部阀门、软管",
            "source": "vlm",
            "label_text": "灭火器瓶身有标签，但文字无法辨认",
            "inventory_id": "",
            "uncertainty": "仅能确认灭火器，无法确认具体类型或标签内容",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "灭火器",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "红色消防箱门打开，内部可见红色灭火器瓶体及顶部阀门、软管",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.72,
            "location": "画面右侧货架",
            "evidence": "金属网篮推车内放置多个塑料瓶、盒状物和容器，部分为实验室用品，但具体仪器无法确认；右侧多层金属货架上摆放纸箱、塑料盒及多种物品，部分可能为实验室用品",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "货架物品被遮挡且标签不可读，无法确认具体仪器；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "金属网篮推车内放置多个塑料瓶、盒状物和容器，部分为实验室用品，但具体仪器无法确认；右侧多层金属货架上摆放纸箱、塑料盒及多种物品，部分可能为实验室用品",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.55,
            "location": "画面右侧货架及推车附近",
            "evidence": "推车内可见多个塑料瓶和容器，但标签被遮挡或距离过远，无法读取；可见若干瓶装或盒装物品，但无清晰可读标签",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不可读，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "推车内可见多个塑料瓶和容器，但标签被遮挡或距离过远，无法读取；可见若干瓶装或盒装物品，但无清晰可读标签",
            "inference": ""
          },
          {
            "id": "走廊纸箱堆",
            "kind": "obstacle",
            "name": "纸箱堆",
            "category": "障碍物",
            "confidence": 0.9,
            "location": "画面左侧墙边、消防箱下方及推车左侧",
            "evidence": "多个棕色纸箱沿墙堆叠，部分箱体靠近推车和消防箱下方区域",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "纸板",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多个棕色纸箱沿墙堆叠，部分箱体靠近推车和消防箱下方区域",
            "inference": ""
          },
          {
            "id": "金属网篮推车",
            "kind": "obstacle",
            "name": "金属网篮推车",
            "category": "障碍物",
            "confidence": 0.93,
            "location": "画面中央偏右走廊内",
            "evidence": "带轮金属网篮推车位于走廊中，篮内放置多个塑料瓶、盒状物和容器",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "金属",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "带轮金属网篮推车位于走廊中，篮内放置多个塑料瓶、盒状物和容器",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "走廊纸箱堆",
            "kind": "obstacle",
            "location": "画面左侧墙边、消防箱下方及推车左侧",
            "confidence": 0.86,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "金属网篮推车",
            "kind": "obstacle",
            "location": "画面中央偏右走廊内",
            "confidence": 0.9,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          }
        ],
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
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "推车内及右侧货架附近",
            "confidence": 0.55
          }
        ],
        "zones": {
          "灭火器": "corridor",
          "其他仪器": "storage_shelf",
          "未确认试剂": "storage_shelf",
          "走廊纸箱堆": "corridor",
          "金属网篮推车": "corridor"
        },
        "scene_zone": "corridor",
        "source_image": "synth_spill_or_obstruction_07.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_07.jpg",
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右侧货架及推车附近"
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
                "confidence": 0.55
              }
            }
          ],
          "location": "画面右侧货架及推车附近",
          "uncertainty": "置信度 0.55 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_07.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "金属网篮推车",
                "kind": "obstacle",
                "location": "画面中央偏右走廊内",
                "confidence": 0.9,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中央偏右走廊内",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_07.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.86,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "走廊纸箱堆",
                "kind": "obstacle",
                "location": "画面左侧墙边、消防箱下方及推车左侧",
                "confidence": 0.86,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面左侧墙边、消防箱下方及推车左侧",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_07.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
