# 安全分析报告：cand_0063_ce50be096ef1

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\gloves\cand_0063_ce50be096ef1.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 15:56:54
- 处理耗时：80087 ms
- 模型调用：3 次｜工具调用：0 次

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
- 置信度：0.85
- 位置 / 来源帧：cand_0063_ce50be096ef1.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：The person is wearing gray gloves with white protective sleeves, but no goggles or lab coat are visible; she is wearing a red polo shirt.
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-PPE_MISSING']；案例 无
- 规则 ID：FOCUSED-DS-PPE_MISSING

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.00
- 位置 / 来源帧：center / unknown
- 时间维度：单帧图像输入
- 证据：PPE 预检查置信度不足，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：置信度 0.00 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 3 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 控制面板 | 其他仪器 | 0.99 | 左侧中间 | cand_0063_ce50be096ef1.jpg | 带有按钮和开关的控制面板 |
| 显示屏 | 其他仪器 | 0.99 | 左上角 | cand_0063_ce50be096ef1.jpg | 黑色屏幕显示数据和信息 |
| 电缆和电线 | 其他仪器 | 0.99 | 整个空间 | cand_0063_ce50be096ef1.jpg | 各种颜色的电缆和电线连接设备 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.41｜来源帧：cand_0063_ce50be096ef1.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（49510 ms）：2 次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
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
      "frame": "cand_0063_ce50be096ef1.jpg",
      "facts": {
        "items": [
          {
            "name": "显示屏",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左上角",
            "evidence": "黑色屏幕显示数据和信息",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_aad9d3d91449223c",
            "id": "inst_aad9d3d91449223c",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色屏幕显示数据和信息",
            "inference": ""
          },
          {
            "name": "控制面板",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧中间",
            "evidence": "带有按钮和开关的控制面板",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_d1e43a0f48de1f34",
            "id": "inst_d1e43a0f48de1f34",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "带有按钮和开关的控制面板",
            "inference": ""
          },
          {
            "name": "电缆和电线",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "整个空间",
            "evidence": "各种颜色的电缆和电线连接设备",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_ad8ce0de2be2afd5",
            "id": "inst_ad8ce0de2be2afd5",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "各种颜色的电缆和电线连接设备",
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
            "person_id": "1",
            "location": "center",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": true,
            "coat": true,
            "confidence": 0.0,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck",
            "validation_error": "invalid_confidence"
          }
        ],
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "cand_0063_ce50be096ef1.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0063_ce50be096ef1.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "uncertain",
          "evidence": "PPE 预检查置信度不足，不能确认缺失",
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
                "gloves": true,
                "coat": true
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "chemical_handling",
                "chemical_handling": null,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "center",
          "uncertainty": "置信度 0.00 低于阈值",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0063_ce50be096ef1.jpg",
          "bbox_xyxy": [],
          "instance_id": "1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "ppe_missing",
              "rule_id": "RR-PPE-MISSING-001",
              "matched_rule_ids": [
                "RR-PPE-MISSING-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "PPE 预检查置信度不足，不能确认缺失",
              "location": "center",
              "uncertainty": "置信度 0.00 低于阈值",
              "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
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
                    "gloves": true,
                    "coat": true
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "chemical_handling",
                    "chemical_handling": null,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0063_ce50be096ef1.jpg"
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
