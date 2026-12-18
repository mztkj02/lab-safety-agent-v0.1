# 安全分析报告：synth_spill_or_obstruction_05

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_spill_or_obstruction_05.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:39:25
- 处理耗时：18090 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：11（其中高风险 0）
- 状态分布：confirmed 3，rejected 2，uncertain 6
- 等级分布：medium 3，uncertain 8
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面左侧前景通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 2. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面右侧前景通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. spill_or_obstruction
- 等级：medium
- 状态：confirmed
- 置信度：0.84
- 位置 / 来源帧：画面右侧前景 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 4. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧中前景台面上 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 5. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧中前景台面及通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 6. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧前景不锈钢台面上 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 7. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧前景，靠近通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 8. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧前景，靠近通道边缘 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 9. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：通道两侧不锈钢台面底部 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型物品识别失败：无法从模型返回中解析 JSON：{"items": [{"name": "其他仪器", "category": "其他仪器", "confidence": 0.55, "location": "画面左侧前景不锈钢台面上", "evidence": "白色机身、红色半透明弧形罩的台式设备，正面有控制面板，具体型号与用途不可辨。", "label_text": "", "uncertainty": "设备铭牌文字过小且模糊，无法确认；OCR 完成，读取 1 个文本块，确认 0 种试剂


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.79｜来源帧：synth_spill_or_obstruction_05.jpg
- **Residue**｜置信度 0.71｜来源帧：synth_spill_or_obstruction_05.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（6658 ms）：一次 VLM 获取结构化事实，规则候选 11 个，工具调用 0 次
- **风险分析 Agent**（4 ms）：保留规则状态与等级 11 个
- **证据复核 Agent**：确认 3 个，不确定 6 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
      "frame": "synth_spill_or_obstruction_05.jpg",
      "facts": {
        "items": [
          {
            "id": "stacked_white_stools_left",
            "kind": "obstacle",
            "name": "叠放的白色塑料凳",
            "category": "obstacle",
            "confidence": 0.93,
            "location": "画面左侧前景，靠近通道边缘",
            "evidence": "多张白色塑料凳叠放在带轮金属架上，位于左侧台面外侧",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多张白色塑料凳叠放在带轮金属架上，位于左侧台面外侧",
            "inference": ""
          },
          {
            "id": "stacked_white_stools_right",
            "kind": "obstacle",
            "name": "叠放的白色塑料凳",
            "category": "obstacle",
            "confidence": 0.92,
            "location": "画面右侧前景，靠近通道边缘",
            "evidence": "多张白色塑料凳叠放在右侧台面旁",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多张白色塑料凳叠放在右侧台面旁",
            "inference": ""
          },
          {
            "id": "black_crates_right",
            "kind": "obstacle",
            "name": "叠放的黑色塑料周转箱",
            "category": "obstacle",
            "confidence": 0.9,
            "location": "画面右侧中前景台面上",
            "evidence": "多个黑色塑料周转箱上下叠放，箱体有白色三角标识",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多个黑色塑料周转箱上下叠放，箱体有白色三角标识",
            "inference": ""
          },
          {
            "id": "yellow_basket_right",
            "kind": "obstacle",
            "name": "黄色塑料篮",
            "category": "obstacle",
            "confidence": 0.88,
            "location": "画面右侧前景不锈钢台面上",
            "evidence": "黄色塑料篮内放有若干小物件，位于台面靠通道一侧",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "黄色塑料篮内放有若干小物件，位于台面靠通道一侧",
            "inference": ""
          },
          {
            "id": "wooden_blocks_under_tables",
            "kind": "obstacle",
            "name": "台面下方木块",
            "category": "obstacle",
            "confidence": 0.82,
            "location": "通道两侧不锈钢台面底部",
            "evidence": "多块木块垫在台面支脚下方，部分伸向通道边缘",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "wood",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多块木块垫在台面支脚下方，部分伸向通道边缘",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "floor_stain_left_foreground",
            "kind": "stain",
            "location": "画面左侧前景地面，靠近左侧台面支脚",
            "confidence": 0.72,
            "liquid_visible": false,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": true,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          },
          {
            "id": "floor_stain_center",
            "kind": "stain",
            "location": "通道中部地面",
            "confidence": 0.68,
            "liquid_visible": false,
            "bounded": false,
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
            "id": "left_stool_rack",
            "kind": "stool_rack",
            "location": "画面左侧前景通道边缘",
            "confidence": 0.9,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "right_stool_stack",
            "kind": "stool_stack",
            "location": "画面右侧前景通道边缘",
            "confidence": 0.88,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "right_black_crates",
            "kind": "crate_stack",
            "location": "画面右侧中前景台面及通道边缘",
            "confidence": 0.86,
            "obstructs": true,
            "in_walkway": false,
            "blocks_path": false,
            "blocks_exit": false
          },
          {
            "id": "right_foreground_table",
            "kind": "table",
            "location": "画面右侧前景",
            "confidence": 0.84,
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
          "scene_zone": "laboratory_corridor",
          "stacked_white_stools_left": "walkway_edge",
          "stacked_white_stools_right": "walkway_edge",
          "black_crates_right": "workbench",
          "yellow_basket_right": "workbench",
          "wooden_blocks_under_tables": "under_bench",
          "floor_stain_left_foreground": "walkway",
          "floor_stain_center": "walkway",
          "left_stool_rack": "walkway_edge",
          "right_stool_stack": "walkway_edge",
          "right_black_crates": "workbench",
          "right_foreground_table": "walkway_edge"
        },
        "scene_zone": "wet_lab",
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
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "障碍物是否阻塞通道或缺少路径影响事实",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "visual",
              "value": {
                "id": "black_crates_right",
                "kind": "obstacle",
                "name": "叠放的黑色塑料周转箱",
                "category": "obstacle",
                "confidence": 0.9,
                "location": "画面右侧中前景台面上",
                "evidence": "多个黑色塑料周转箱上下叠放，箱体有白色三角标识",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "plastic",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "多个黑色塑料周转箱上下叠放，箱体有白色三角标识",
                "inference": ""
              }
            }
          ],
          "location": "画面右侧中前景台面上",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
              "source": "structured_fact",
              "value": {
                "id": "right_black_crates",
                "kind": "crate_stack",
                "location": "画面右侧中前景台面及通道边缘",
                "confidence": 0.86,
                "obstructs": true,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右侧中前景台面及通道边缘",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "medium",
          "confidence": 0.84,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "right_foreground_table",
                "kind": "table",
                "location": "画面右侧前景",
                "confidence": 0.84,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右侧前景",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
                "id": "yellow_basket_right",
                "kind": "obstacle",
                "name": "黄色塑料篮",
                "category": "obstacle",
                "confidence": 0.88,
                "location": "画面右侧前景不锈钢台面上",
                "evidence": "黄色塑料篮内放有若干小物件，位于台面靠通道一侧",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "plastic",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "黄色塑料篮内放有若干小物件，位于台面靠通道一侧",
                "inference": ""
              }
            }
          ],
          "location": "画面右侧前景不锈钢台面上",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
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
                "id": "right_stool_stack",
                "kind": "stool_stack",
                "location": "画面右侧前景通道边缘",
                "confidence": 0.88,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右侧前景通道边缘",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
                "id": "stacked_white_stools_right",
                "kind": "obstacle",
                "name": "叠放的白色塑料凳",
                "category": "obstacle",
                "confidence": 0.92,
                "location": "画面右侧前景，靠近通道边缘",
                "evidence": "多张白色塑料凳叠放在右侧台面旁",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "plastic",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "多张白色塑料凳叠放在右侧台面旁",
                "inference": ""
              }
            }
          ],
          "location": "画面右侧前景，靠近通道边缘",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "floor_stain_left_foreground",
                "kind": "stain",
                "location": "画面左侧前景地面，靠近左侧台面支脚",
                "confidence": 0.72,
                "liquid_visible": false,
                "bounded": false,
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
          "location": "画面左侧前景地面，靠近左侧台面支脚",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
                "id": "left_stool_rack",
                "kind": "stool_rack",
                "location": "画面左侧前景通道边缘",
                "confidence": 0.9,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面左侧前景通道边缘",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
                "id": "stacked_white_stools_left",
                "kind": "obstacle",
                "name": "叠放的白色塑料凳",
                "category": "obstacle",
                "confidence": 0.93,
                "location": "画面左侧前景，靠近通道边缘",
                "evidence": "多张白色塑料凳叠放在带轮金属架上，位于左侧台面外侧",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "plastic",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "多张白色塑料凳叠放在带轮金属架上，位于左侧台面外侧",
                "inference": ""
              }
            }
          ],
          "location": "画面左侧前景，靠近通道边缘",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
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
                "id": "wooden_blocks_under_tables",
                "kind": "obstacle",
                "name": "台面下方木块",
                "category": "obstacle",
                "confidence": 0.82,
                "location": "通道两侧不锈钢台面底部",
                "evidence": "多块木块垫在台面支脚下方，部分伸向通道边缘",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "wood",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "多块木块垫在台面支脚下方，部分伸向通道边缘",
                "inference": ""
              }
            }
          ],
          "location": "通道两侧不锈钢台面底部",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "floor_stain_center",
                "kind": "stain",
                "location": "通道中部地面",
                "confidence": 0.68,
                "liquid_visible": false,
                "bounded": false,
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
          "location": "通道中部地面",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_05.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
