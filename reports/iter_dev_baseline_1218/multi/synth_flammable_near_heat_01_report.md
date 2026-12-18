# 安全分析报告：synth_flammable_near_heat_01

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_01.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:16
- 处理耗时：13814 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：rejected 1，uncertain 3
- 等级分布：uncertain 4
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：加热板右前方台面 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中央偏右、加热板后方 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：纸张和不锈钢盆之间、台面前景 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 11 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.75 | 画面中央偏下前景 | synth_flammable_near_heat_01.jpg | 黑色箱式电子仪器，正面有蓝色显示屏和多个按键，连接黑色线缆；浅色箱式设备，正面有旋钮、接口和连接线，部分被纸箱遮挡；浅色设备面板，可见黑色接口和线缆，仅露出局部；不锈钢圆形盆状容器，位于实验台面前景；大型棕色纸箱，位于加热板后方；可见红色圆柱形物体，部分被台架和线缆遮挡；可见黄色箱体或设备局部，被台架遮挡；可见蓝色瓶状物局部，被仪器和线缆遮挡；一叠带孔白纸，位于加热板右前方；揉皱的白色纸巾，位于纸张和不锈钢盆之间 |
| 加热板 | 加热与温控 | 0.90 | 画面中央偏下、黑色实验台面上 | synth_flammable_near_heat_01.jpg | 圆形金属加热盘，盘面中央呈红热状态，带电源线，位于纸箱前方 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.40｜来源帧：synth_flammable_near_heat_01.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（4667 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 0 个，不确定 3 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_flammable_near_heat_01.jpg",
      "facts": {
        "items": [
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.9,
            "location": "画面中央偏下、黑色实验台面上",
            "evidence": "圆形金属加热盘，盘面中央呈红热状态，带电源线，位于纸箱前方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否同时具备磁力搅拌功能",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "圆形金属加热盘，盘面中央呈红热状态，带电源线，位于纸箱前方",
            "inference": "",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面中央偏下前景",
            "evidence": "黑色箱式电子仪器，正面有蓝色显示屏和多个按键，连接黑色线缆；浅色箱式设备，正面有旋钮、接口和连接线，部分被纸箱遮挡；浅色设备面板，可见黑色接口和线缆，仅露出局部；不锈钢圆形盆状容器，位于实验台面前景；大型棕色纸箱，位于加热板后方；可见红色圆柱形物体，部分被台架和线缆遮挡；可见黄色箱体或设备局部，被台架遮挡；可见蓝色瓶状物局部，被仪器和线缆遮挡；一叠带孔白纸，位于加热板右前方；揉皱的白色纸巾，位于纸张和不锈钢盆之间",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否用于实验操作；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色箱式电子仪器，正面有蓝色显示屏和多个按键，连接黑色线缆；浅色箱式设备，正面有旋钮、接口和连接线，部分被纸箱遮挡；浅色设备面板，可见黑色接口和线缆，仅露出局部；不锈钢圆形盆状容器，位于实验台面前景；大型棕色纸箱，位于加热板后方；可见红色圆柱形物体，部分被台架和线缆遮挡；可见黄色箱体或设备局部，被台架遮挡；可见蓝色瓶状物局部，被仪器和线缆遮挡；一叠带孔白纸，位于加热板右前方；揉皱的白色纸巾，位于纸张和不锈钢盆之间",
            "inference": ""
          },
          {
            "id": "纸箱",
            "kind": "combustible",
            "name": "大型棕色纸箱",
            "category": "易燃/可燃物",
            "confidence": 0.85,
            "location": "画面中央偏右、加热板后方",
            "evidence": "大型棕色纸箱，位于加热板后方，底部靠近加热板后缘",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸板",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "大型棕色纸箱，位于加热板后方，底部靠近加热板后缘",
            "inference": ""
          },
          {
            "id": "纸张",
            "kind": "combustible",
            "name": "带孔白纸",
            "category": "易燃/可燃物",
            "confidence": 0.85,
            "location": "加热板右前方台面",
            "evidence": "一叠带孔白纸，位于加热板右前方",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "一叠带孔白纸，位于加热板右前方",
            "inference": ""
          },
          {
            "id": "纸巾",
            "kind": "combustible",
            "name": "揉皱的白色纸巾",
            "category": "易燃/可燃物",
            "confidence": 0.8,
            "location": "纸张和不锈钢盆之间、台面前景",
            "evidence": "揉皱的白色纸巾，位于纸张和不锈钢盆之间",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "揉皱的白色纸巾，位于纸张和不锈钢盆之间",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "纸箱",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
          },
          {
            "left_id": "加热板",
            "right_id": "纸张",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
          },
          {
            "left_id": "加热板",
            "right_id": "纸巾",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.7
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "纸箱",
            "kind": "cardboard_box",
            "location": "画面中央偏右、加热板后方台面",
            "confidence": 0.8,
            "obstructs": false,
            "in_walkway": false,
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
          "加热板": "实验台面",
          "纸箱": "实验台面",
          "纸张": "实验台面",
          "纸巾": "实验台面",
          "其他仪器": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_flammable_near_heat_01.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_01.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "带孔白纸",
                "kind": "combustible"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "带孔白纸",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "加热板右前方台面",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "大型棕色纸箱",
                "kind": "combustible"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "大型棕色纸箱",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "画面中央偏右、加热板后方",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "揉皱的白色纸巾",
                "kind": "combustible"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "揉皱的白色纸巾",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "纸张和不锈钢盆之间、台面前景",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "纸箱",
                "kind": "cardboard_box",
                "location": "画面中央偏右、加热板后方台面",
                "confidence": 0.8,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中央偏右、加热板后方台面",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_01.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
