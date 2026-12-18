# 安全分析报告：synth_flammable_near_heat_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:16:12
- 处理耗时：10890 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：3（其中高风险 1）
- 状态分布：confirmed 1，uncertain 2
- 等级分布：high 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：加热板前方、台面中央偏右 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物未确认试剂相距 0 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧不锈钢台面 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：加热板前方、台面中央偏右 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.45 | 画面左侧背景、台面后方 | synth_flammable_near_heat_06.jpg | 可见一台红色外壳设备，正面有白色面板和圆形旋钮，部分被画面边缘及前方结构遮挡。 |
| clean_bench | 其他仪器 | 0.42 | 画面(50%,49%) | synth_flammable_near_heat_06.jpg | YOLO 检测到 clean_bench |
| 加热板 | 加热与温控 | 0.93 | 画面中央偏左的不锈钢台面上 | synth_flammable_near_heat_06.jpg | 黑色台式电加热设备，顶部有两个圆形电热盘，盘内可见红色螺旋加热丝，前面板有旋钮和亮起的指示灯。 |

### 未确认试剂容器

- 加热板前方、台面中央偏右：标签文字不清，不能根据瓶身颜色、形状或位置推断试剂名称。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.91｜来源帧：synth_flammable_near_heat_06.jpg
- **Hetero**｜置信度 0.73｜来源帧：synth_flammable_near_heat_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（8463 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大喷雾瓶标签区域，确认是否存在可读文字或 GHS 标识，以判断标签状态。）
- **风险分析 Agent**（8 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_flammable_near_heat_06.jpg",
      "facts": {
        "items": [
          {
            "name": "clean_bench",
            "category": "其他仪器",
            "confidence": 0.421,
            "location": "画面(50%,49%)",
            "evidence": "YOLO 检测到 clean_bench",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              45.4,
              6.1,
              855.1,
              1244.2
            ],
            "id": "clean_bench",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              45.4,
              6.1,
              855.1,
              1244.2
            ],
            "observation": "YOLO 检测到 clean_bench",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.93,
            "location": "画面中央偏左的不锈钢台面上",
            "evidence": "黑色台式电加热设备，顶部两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮起。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "设备铭牌文字无法辨认，无法确认具体型号或是否兼具其他功能。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "黑色台式电加热设备，顶部两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮起。",
            "inference": "",
            "active": true,
            "hazard_class": "heat",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.55,
            "location": "加热板前方、台面中央偏右",
            "evidence": "白色半透明喷雾瓶，红色喷头，瓶身标签文字模糊无法可靠读出；喷雾瓶按塑料可燃物记录，身份不明。",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不清，不能根据瓶身颜色、形状或位置推断试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "白色半透明喷雾瓶，红色喷头，瓶身标签文字模糊无法可靠读出；喷雾瓶按塑料可燃物记录，身份不明。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": true,
            "touching": true
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.45,
            "location": "画面左侧背景、台面后方",
            "evidence": "可见一台红色外壳设备，正面有白色面板和圆形旋钮，部分被画面边缘及前方结构遮挡。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅露出局部，无法确认设备类型或用途。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见一台红色外壳设备，正面有白色面板和圆形旋钮，部分被画面边缘及前方结构遮挡。",
            "inference": ""
          },
          {
            "id": "plastic_bag_1",
            "kind": "flammable",
            "name": "透明塑料袋",
            "category": "其他",
            "confidence": 0.86,
            "location": "画面右侧不锈钢台面",
            "evidence": "台面上放置的透明塑料袋，袋口敞开，未见可读标签。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "台面上放置的透明塑料袋，袋口敞开，未见可读标签。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "未确认试剂",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.86
          },
          {
            "left_id": "加热板",
            "right_id": "plastic_bag_1",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.72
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
        "reagent_checks": [],
        "zones": {
          "加热板": "实验台面",
          "未确认试剂": "实验台面",
          "plastic_bag_1": "实验台面",
          "其他仪器": "背景设备区"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_flammable_near_heat_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_06.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物未确认试剂相距 0 cm，同台面且无有效防火隔挡",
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
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": true,
                "directly_adjacent": true
              }
            },
            {
              "fact": "化学身份",
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "加热板前方、台面中央偏右",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_06.jpg"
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
                "name": "透明塑料袋",
                "kind": "flammable"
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
                "name": "透明塑料袋",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面右侧不锈钢台面",
          "uncertainty": "缺少可靠的非负距离",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_06.jpg"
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
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "location": "加热板前方、台面中央偏右"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "unknown",
              "value": {
                "label_status": "",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": null,
                "ocr_complete": null,
                "confidence": 0.55
              }
            }
          ],
          "location": "加热板前方、台面中央偏右",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
