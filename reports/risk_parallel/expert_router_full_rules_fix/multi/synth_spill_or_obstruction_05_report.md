# 安全分析报告：synth_spill_or_obstruction_05

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_spill_or_obstruction_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 10:57:24
- 处理耗时：20540 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 1，uncertain 1
- 等级分布：medium 1，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：右侧墙壁附近 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左侧墙壁附近 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 3 项物品；OCR 完成，读取 1 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.99 | 左侧桌面上 | synth_spill_or_obstruction_05.jpg | 蓝色框架设备，可能是某种特殊用途的机器 |
| 其他仪器 | 其他仪器 | 0.99 | 左侧桌面上 | synth_spill_or_obstruction_05.jpg | 红色半圆形设备，可能是某种特殊用途的机器 |
| 其他仪器 | 其他仪器 | 0.99 | 右侧桌面上 | synth_spill_or_obstruction_05.jpg | 黑色箱子堆叠，可能是存储设备 |
| volumetric_pipette | 其他仪器 | 0.48 | 画面(51%,49%) | synth_spill_or_obstruction_05.jpg | YOLO 检测到 volumetric_pipette |
| 紧急洗眼器 | 安全与应急 | 0.47 | 画面(50%,49%) | synth_spill_or_obstruction_05.jpg | YOLO 检测到 eyewash |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.79｜来源帧：synth_spill_or_obstruction_05.jpg
- **Residue**｜置信度 0.71｜来源帧：synth_spill_or_obstruction_05.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（12918 ms）：3 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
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
  "model": "glm-4v-flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_spill_or_obstruction_05.jpg",
      "facts": {
        "items": [
          {
            "name": "volumetric_pipette",
            "category": "其他仪器",
            "confidence": 0.482,
            "location": "画面(51%,49%)",
            "evidence": "YOLO 检测到 volumetric_pipette",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              82.2,
              21.1,
              851.0,
              1240.1
            ],
            "bbox_norm_xyxy": [
              0.0906284454244763,
              0.016484375000000002,
              0.938257993384785,
              0.9688281249999999
            ],
            "instance_id": "inst_91e1524ec5595d4c",
            "id": "inst_91e1524ec5595d4c",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": ""
          },
          {
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.47,
            "location": "画面(50%,49%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.4,
              9.6,
              857.9,
              1234.9
            ],
            "bbox_norm_xyxy": [
              0.05556780595369349,
              0.0075,
              0.9458654906284454,
              0.9647656250000001
            ],
            "instance_id": "inst_fe89929e2659e30c",
            "id": "inst_fe89929e2659e30c",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧桌面上",
            "evidence": "红色半圆形设备，可能是某种特殊用途的机器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              200.0,
              150.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.15625,
              0.16538037486218302,
              0.3125
            ],
            "instance_id": "inst_7a7cbc1e5d9fff1e",
            "id": "inst_7a7cbc1e5d9fff1e",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "红色半圆形设备，可能是某种特殊用途的机器",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧桌面上",
            "evidence": "蓝色框架设备，可能是某种特殊用途的机器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              300.0,
              350.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.234375,
              0.38588754134509373,
              0.390625
            ],
            "instance_id": "inst_06378acd7ed7198b",
            "id": "inst_06378acd7ed7198b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "蓝色框架设备，可能是某种特殊用途的机器",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右侧桌面上",
            "evidence": "黑色箱子堆叠，可能是存储设备",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              200.0,
              550.0,
              400.0
            ],
            "bbox_norm_xyxy": [
              0.4961411245865491,
              0.15625,
              0.6063947078280044,
              0.3125
            ],
            "instance_id": "inst_7ce493142b6e6596",
            "id": "inst_7ce493142b6e6596",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色箱子堆叠，可能是存储设备",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "仪器箱",
            "location": "右侧墙壁附近",
            "confidence": 1.0,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "椅子",
            "location": "左侧墙壁附近",
            "confidence": 1.0,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "这是一个化学品实验室的场景，里面有各种设备和材料。",
        "reagent_rechecked": false,
        "source_image": "synth_spill_or_obstruction_05.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_05.jpg",
      "findings": [
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "仪器箱",
                "location": "右侧墙壁附近",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右侧墙壁附近",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg",
          "bbox_xyxy": [],
          "instance_id": "1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "confirmed",
              "severity": "medium",
              "confidence": 1.0,
              "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
              "location": "右侧墙壁附近",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "仪器箱",
                    "location": "右侧墙壁附近",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_spill_or_obstruction_05.jpg"
            },
            "review_opinion": {
              "verdict": "confirmed",
              "reason": "通过阈值复核",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "复核未改变规则结论，调度保留确定性规则状态与等级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "障碍物声明缺少场景或物品清单交叉印证",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "2",
                "kind": "椅子",
                "location": "左侧墙壁附近",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左侧墙壁附近",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "障碍物声明缺少场景或物品清单交叉印证",
              "location": "左侧墙壁附近",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "椅子",
                    "location": "左侧墙壁附近",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_spill_or_obstruction_05.jpg"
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
