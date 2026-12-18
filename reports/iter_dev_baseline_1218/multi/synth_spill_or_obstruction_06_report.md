# 安全分析报告：synth_spill_or_obstruction_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_spill_or_obstruction_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:54
- 处理耗时：9420 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 1）
- 状态分布：confirmed 2，uncertain 2
- 等级分布：high 1，medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：0.96
- 位置 / 来源帧：走廊瓷砖地面，从左上推车附近向画面下方延伸 / unknown
- 时间维度：单帧图像输入
- 证据：可见有边界的液体滩，且已排除反光/阴影
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001

### 2. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面左上角走廊边缘 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左上角，金属推车旁的地面 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 4. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左上边缘 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 0 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.59｜来源帧：synth_spill_or_obstruction_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3647 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 2 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_spill_or_obstruction_06.jpg",
      "facts": {
        "items": [
          {
            "id": "yellow_cone_1",
            "kind": "obstacle",
            "name": "黄色锥形警示物",
            "category": "obstacle",
            "confidence": 0.93,
            "location": "画面左上角，金属推车旁的地面",
            "evidence": "黄色锥形物体侧倒，位于推车与液体区域之间",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "unknown",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "黄色锥形物体侧倒，位于推车与液体区域之间",
            "inference": ""
          },
          {
            "id": "metal_cart_1",
            "kind": "obstacle",
            "name": "金属推车",
            "category": "obstacle",
            "confidence": 0.9,
            "location": "画面左上边缘",
            "evidence": "可见金属管架和脚轮，部分被画面边缘截断",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "metal",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "可见金属管架和脚轮，部分被画面边缘截断",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "yellow_cone_1",
            "right_id": "metal_cart_1",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.86
          }
        ],
        "spills": [
          {
            "id": "spill_1",
            "kind": "liquid_spill",
            "location": "走廊瓷砖地面，从左上推车附近向画面下方延伸",
            "confidence": 0.96,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": true,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          }
        ],
        "obstructions": [
          {
            "id": "obstruction_1",
            "kind": "cart_and_cone",
            "location": "画面左上角走廊边缘",
            "confidence": 0.88,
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
        "reagent_checks": [],
        "zones": {
          "spill_1": "walkway",
          "yellow_cone_1": "walkway",
          "metal_cart_1": "walkway"
        },
        "scene_zone": "walkway",
        "source_image": "synth_spill_or_obstruction_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_06.jpg",
      "findings": [
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.88,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "obstruction_1",
                "kind": "cart_and_cone",
                "location": "画面左上角走廊边缘",
                "confidence": 0.88,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面左上角走廊边缘",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_06.jpg"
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
          "evidence": "障碍物是否阻塞通道或缺少路径影响事实",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "visual",
              "value": {
                "id": "yellow_cone_1",
                "kind": "obstacle",
                "name": "黄色锥形警示物",
                "category": "obstacle",
                "confidence": 0.93,
                "location": "画面左上角，金属推车旁的地面",
                "evidence": "黄色锥形物体侧倒，位于推车与液体区域之间",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "unknown",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "黄色锥形物体侧倒，位于推车与液体区域之间",
                "inference": ""
              }
            }
          ],
          "location": "画面左上角，金属推车旁的地面",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_06.jpg"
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
          "evidence": "障碍物是否阻塞通道或缺少路径影响事实",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "visual",
              "value": {
                "id": "metal_cart_1",
                "kind": "obstacle",
                "name": "金属推车",
                "category": "obstacle",
                "confidence": 0.9,
                "location": "画面左上边缘",
                "evidence": "可见金属管架和脚轮，部分被画面边缘截断",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "metal",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "可见金属管架和脚轮，部分被画面边缘截断",
                "inference": ""
              }
            }
          ],
          "location": "画面左上边缘",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_06.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "high",
          "confidence": 0.96,
          "status": "confirmed",
          "evidence": "可见有边界的液体滩，且已排除反光/阴影",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "liquid_spill",
                "location": "走廊瓷砖地面，从左上推车附近向画面下方延伸",
                "confidence": 0.96,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": true,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "走廊瓷砖地面，从左上推车附近向画面下方延伸",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
