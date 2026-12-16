# 安全分析报告：cand_0155_1b604e68bb6f

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\person\cand_0155_1b604e68bb6f.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:28:42
- 处理耗时：71974 ms
- 模型调用：3 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，uncertain 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0155_1b604e68bb6f.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：前景人员穿白色实验服、戴浅色手套，正用移液器操作；戴蓝色口罩，未见护目镜。；后方人员穿白色实验服、戴蓝色口罩，俯身观察操作；手部未清晰可见，未见护目镜。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-PPE_MISSING']；案例 无
- 规则 ID：FOCUSED-DS-PPE_MISSING

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：实验室中央 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling、非化学任务类型或实验区事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：实验室后方 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：需要明确 chemical_handling、非化学任务类型或实验区事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 5 项物品；OCR 完成，读取 2 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 移液管架 | 其他仪器 | 0.80 | 桌面上 | cand_0155_1b604e68bb6f.jpg | 用于固定移液管的架子 |
| 其他仪器 | 其他仪器 | 0.50 | 背景中 | cand_0155_1b604e68bb6f.jpg | 白色仪器，可能是分析设备 |
| heating_mantle | 其他仪器 | 0.45 | 画面(49%,49%) | cand_0155_1b604e68bb6f.jpg | YOLO 检测到 heating_mantle |
| 防毒面具 | 安全与应急 | 0.48 | 画面(49%,49%) | cand_0155_1b604e68bb6f.jpg | YOLO 检测到 respirator |
| 移液枪 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0155_1b604e68bb6f.jpg | 手持设备，带有吸头 |
| 移液管 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0155_1b604e68bb6f.jpg | 透明吸头连接的细长管状物 |
| 试管 | 玻璃与塑料器皿 | 0.99 | 桌面上 | cand_0155_1b604e68bb6f.jpg | 圆柱形容器 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.35｜来源帧：cand_0155_1b604e68bb6f.jpg
- **Homo**｜置信度 0.27｜来源帧：cand_0155_1b604e68bb6f.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（31698 ms）：2 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 首次结构化感知失败，已用紧凑预检查恢复
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "cand_0155_1b604e68bb6f.jpg",
      "facts": {
        "items": [
          {
            "name": "防毒面具",
            "category": "安全与应急",
            "confidence": 0.478,
            "location": "画面(49%,49%)",
            "evidence": "YOLO 检测到 respirator",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              41.5,
              28.4,
              895.7,
              1378.3
            ],
            "bbox_norm_xyxy": [
              0.043229166666666666,
              0.01972222222222222,
              0.9330208333333334,
              0.9571527777777777
            ],
            "instance_id": "inst_a1c0e848094b5889",
            "id": "inst_a1c0e848094b5889",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              41.5,
              28.4,
              895.7,
              1378.3
            ],
            "observation": "YOLO 检测到 respirator",
            "inference": ""
          },
          {
            "name": "heating_mantle",
            "category": "其他仪器",
            "confidence": 0.448,
            "location": "画面(49%,49%)",
            "evidence": "YOLO 检测到 heating_mantle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              32.3,
              20.7,
              906.5,
              1396.8
            ],
            "bbox_norm_xyxy": [
              0.03364583333333333,
              0.014374999999999999,
              0.9442708333333333,
              0.97
            ],
            "instance_id": "inst_8eeb614706384c75",
            "id": "inst_8eeb614706384c75",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              32.3,
              20.7,
              906.5,
              1396.8
            ],
            "observation": "YOLO 检测到 heating_mantle",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "手持设备，带有吸头",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              300.0,
              250.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.20833333333333334,
              0.2604166666666667,
              0.24305555555555555
            ],
            "instance_id": "inst_b31d9e56e6a64329",
            "id": "inst_b31d9e56e6a64329",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              300.0,
              250.0,
              350.0
            ],
            "observation": "手持设备，带有吸头",
            "inference": ""
          },
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "透明吸头连接的细长管状物",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              400.0,
              180.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.15625,
              0.2777777777777778,
              0.1875,
              0.3125
            ],
            "instance_id": "inst_51b23ed3359061ea",
            "id": "inst_51b23ed3359061ea",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              150.0,
              400.0,
              180.0,
              450.0
            ],
            "observation": "透明吸头连接的细长管状物",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "桌面上",
            "evidence": "圆柱形容器",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              500.0,
              120.0,
              520.0
            ],
            "bbox_norm_xyxy": [
              0.10416666666666667,
              0.3472222222222222,
              0.125,
              0.3611111111111111
            ],
            "instance_id": "inst_2d586818bf015f61",
            "id": "inst_2d586818bf015f61",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              100.0,
              500.0,
              120.0,
              520.0
            ],
            "observation": "圆柱形容器",
            "inference": ""
          },
          {
            "name": "移液管架",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "桌面上",
            "evidence": "用于固定移液管的架子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              600.0,
              70.0,
              620.0
            ],
            "bbox_norm_xyxy": [
              0.052083333333333336,
              0.4166666666666667,
              0.07291666666666667,
              0.4305555555555556
            ],
            "instance_id": "inst_2f94a7603662eeeb",
            "id": "inst_2f94a7603662eeeb",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              50.0,
              600.0,
              70.0,
              620.0
            ],
            "observation": "用于固定移液管的架子",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.5,
            "location": "背景中",
            "evidence": "白色仪器，可能是分析设备",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              200.0,
              350.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.3125,
              0.1388888888888889,
              0.3645833333333333,
              0.1736111111111111
            ],
            "instance_id": "inst_81f015621f717bbb",
            "id": "inst_81f015621f717bbb",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              300.0,
              200.0,
              350.0,
              250.0
            ],
            "observation": "白色仪器，可能是分析设备",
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
            "location": "实验室中央",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": true,
            "coat": true,
            "confidence": 1.0,
            "task_type": "chemical_handling",
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "2",
            "location": "实验室后方",
            "visible": true,
            "face_visible": false,
            "hands_visible": false,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 1.0,
            "task_type": "unknown",
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "1",
            "label_status": "missing",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台上",
            "confidence": 1.0,
            "source": "vlm_free_text",
            "check_type": "invalid",
            "validation_error": "invalid_check_type"
          },
          {
            "item_id": "2",
            "label_status": "detached",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台上",
            "confidence": 1.0,
            "source": "vlm_free_text",
            "check_type": "invalid",
            "validation_error": "invalid_check_type"
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "",
        "reagent_rechecked": true,
        "source_image": "cand_0155_1b604e68bb6f.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0155_1b604e68bb6f.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": true,
                "body_visible": true,
                "goggles": null,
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
          "location": "实验室中央",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0155_1b604e68bb6f.jpg",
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
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "实验室中央",
              "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
              "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
              "evidence_chain": [
                {
                  "fact": "逐人 PPE 预检查",
                  "source": "ppe_precheck",
                  "value": {
                    "source": "ppe_precheck",
                    "check_type": "ppe",
                    "visible": true,
                    "face_visible": false,
                    "hands_visible": true,
                    "body_visible": true,
                    "goggles": null,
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
              "source_image": "cand_0155_1b604e68bb6f.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": false,
                "body_visible": true,
                "goggles": null,
                "gloves": null,
                "coat": true
              }
            },
            {
              "fact": "任务上下文",
              "source": "ppe_precheck",
              "value": {
                "task_type": "unknown",
                "chemical_handling": null,
                "context": "unknown",
                "zone": "wet_lab"
              }
            }
          ],
          "location": "实验室后方",
          "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0155_1b604e68bb6f.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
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
              "confidence": 0.49,
              "evidence": "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE",
              "location": "实验室后方",
              "uncertainty": "需要明确 chemical_handling、非化学任务类型或实验区事实",
              "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
              "evidence_chain": [
                {
                  "fact": "逐人 PPE 预检查",
                  "source": "ppe_precheck",
                  "value": {
                    "source": "ppe_precheck",
                    "check_type": "ppe",
                    "visible": true,
                    "face_visible": false,
                    "hands_visible": false,
                    "body_visible": true,
                    "goggles": null,
                    "gloves": null,
                    "coat": true
                  }
                },
                {
                  "fact": "任务上下文",
                  "source": "ppe_precheck",
                  "value": {
                    "task_type": "unknown",
                    "chemical_handling": null,
                    "context": "unknown",
                    "zone": "wet_lab"
                  }
                }
              ],
              "source_image": "cand_0155_1b604e68bb6f.jpg"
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
