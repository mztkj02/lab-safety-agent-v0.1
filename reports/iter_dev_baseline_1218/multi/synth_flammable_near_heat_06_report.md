# 安全分析报告：synth_flammable_near_heat_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:20
- 处理耗时：10336 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：confirmed 1，uncertain 1
- 等级分布：medium 1，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：加热板前方、台面中央偏右 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：加热板前方、台面中央偏右 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；关键事实置信度 0.60 低于 0.70；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.55 | 画面顶部、台面上方 | synth_flammable_near_heat_06.jpg | 红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘遮挡。；长条形照明装置，发出白光，安装在工作台上方。 |
| clean_bench | 其他仪器 | 0.42 | 画面(50%,49%) | synth_flammable_near_heat_06.jpg | YOLO 检测到 clean_bench |
| 加热板 | 加热与温控 | 0.90 | 画面中央偏左的不锈钢台面上 | synth_flammable_near_heat_06.jpg | 黑色箱式电加热设备，顶部有两个圆形电热盘，盘内可见红色螺旋加热丝，前面板有旋钮和指示灯。 |

### 未确认试剂容器

- 加热板前方、台面中央偏右：标签文字不清晰，无法确认试剂名称；不能根据瓶身颜色或形状推断。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（8243 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：喷雾瓶标签文字模糊，需放大确认标签是否可读及是否有 GHS 标识。）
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
            "confidence": 0.9,
            "location": "画面中央偏左的不锈钢台面上",
            "evidence": "黑色箱式电加热设备，顶部两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮起。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "设备铭牌文字不可辨认，无法确认具体型号或是否为双头电炉。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "黑色箱式电加热设备，顶部两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮起。",
            "inference": "",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "加热板前方、台面中央偏右",
            "evidence": "白色喷雾瓶，红色喷头，瓶身贴有白底标签，标签文字模糊无法可靠辨认。",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不清晰，无法确认试剂名称；不能根据瓶身颜色或形状推断。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "reagent_container",
            "bbox": [],
            "observation": "白色喷雾瓶，红色喷头，瓶身贴有白底标签，标签文字模糊无法可靠辨认。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "画面顶部、台面上方",
            "evidence": "红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘遮挡。；长条形照明装置，发出白光，安装在工作台上方。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否为实验室专用照明设备。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘遮挡。；长条形照明装置，发出白光，安装在工作台上方。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "未确认试剂",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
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
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "台面直立",
            "confidence": 0.85
          }
        ],
        "zones": {
          "加热板": "workbench",
          "未确认试剂": "workbench",
          "clean_bench": "workbench",
          "其他仪器": "workbench"
        },
        "scene_zone": "workbench",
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
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "kind": "reagent_container"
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
              "source": "unknown",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "unknown",
                "source": "unknown",
                "verified": false
              }
            }
          ],
          "location": "加热板前方、台面中央偏右",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；关键事实置信度 0.60 低于 0.70",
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
          "severity": "medium",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且检查完整",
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
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.85
              }
            }
          ],
          "location": "加热板前方、台面中央偏右",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
