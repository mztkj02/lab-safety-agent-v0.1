# 安全分析报告：synth_flammable_near_heat_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:25:15
- 处理耗时：11482 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：3（其中高风险 3）
- 状态分布：confirmed 3
- 等级分布：high 3
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.75
- 位置 / 来源帧：画面右侧不锈钢台面上 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物白色塑料袋相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：画面中央偏下、加热板前方的台面上 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物喷雾瓶相距 0 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：画面左侧台面、加热板左后方 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 4 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.72 | 画面上方、台面上方 | synth_flammable_near_heat_06.jpg | 红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘及前方物体遮挡。；长条形白色灯具，安装在工作台上方，发出白光，照亮后方瓷砖墙面。 |
| clean_bench | 其他仪器 | 0.42 | 画面(50%,49%) | synth_flammable_near_heat_06.jpg | YOLO 检测到 clean_bench |
| 加热板 | 加热与温控 | 0.93 | 画面中央偏左的不锈钢台面上 | synth_flammable_near_heat_06.jpg | 黑色台式双头电加热器，顶部有两个圆形电热盘，盘内可见红色螺旋加热丝，前面板有旋钮和指示灯。 |

### 未确认试剂容器

- 画面中央偏下、加热板前方的台面上：标签不清，不能根据液体颜色或容器形状判断试剂名称。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（7840 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：喷雾瓶标签文字过小且模糊，需放大确认是否有可读文字或GHS标识。）
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 3 个，不确定 0 个，驳回误报 0 个，无意见分歧

## 运行配置

```json
{
  "ablation": {
    "use_rules": true,
    "use_memory": true,
    "use_review_agent": true,
    "use_agent_tools": true,
    "use_risk_rules": true,
    "use_risk_forecast": true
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
            "evidence": "黑色台式双头电加热器，两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认具体型号或是否兼具其他功能。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "黑色台式双头电加热器，两个圆形电热盘内可见红色螺旋加热丝，前面板指示灯亮。",
            "inference": "",
            "active": true,
            "hazard_class": "heat",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.72,
            "location": "画面上方、台面上方",
            "evidence": "红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘及前方物体遮挡。；长条形白色灯具，安装在工作台上方，发出白光，照亮后方瓷砖墙面。",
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
            "observation": "红色箱体设备，正面有白色面板、旋钮和圆形表盘，部分被画面边缘及前方物体遮挡。；长条形白色灯具，安装在工作台上方，发出白光，照亮后方瓷砖墙面。",
            "inference": ""
          },
          {
            "name": "喷雾瓶",
            "category": "其他仪器",
            "confidence": 0.72,
            "location": "画面中央偏下、加热板前方的台面上",
            "evidence": "透明喷雾瓶，红色喷头，瓶内可见浅黄色液体，瓶身标签文字模糊无法辨认；喷雾瓶按可燃物上报，身份不明。",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清，不能根据液体颜色或容器形状判断试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "透明喷雾瓶，红色喷头，瓶内可见浅黄色液体，瓶身标签文字模糊无法辨认；喷雾瓶按可燃物上报，身份不明。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": true,
            "touching": true
          },
          {
            "id": "白色塑料袋",
            "kind": "flammable",
            "name": "白色塑料袋",
            "category": "其他仪器",
            "confidence": 0.86,
            "location": "画面右侧不锈钢台面上",
            "evidence": "白色半透明塑料袋，袋口敞开，位于加热板右侧台面。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "白色半透明塑料袋，袋口敞开，位于加热板右侧台面。",
            "inference": ""
          },
          {
            "id": "台面纸张",
            "kind": "flammable",
            "name": "纸张",
            "category": "其他仪器",
            "confidence": 0.78,
            "location": "画面左侧台面、加热板左后方",
            "evidence": "台面上可见白色纸张及纸片，部分被加热板遮挡。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "台面上可见白色纸张及纸片，部分被加热板遮挡。",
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
            "confidence": 0.9
          },
          {
            "left_id": "加热板",
            "right_id": "白色塑料袋",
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
            "right_id": "台面纸张",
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
          "白色塑料袋": "实验台面",
          "台面纸张": "实验台面",
          "clean_bench": "实验台面"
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
          "evidence": "工作中的加热板与已确认易燃/可燃物喷雾瓶相距 0 cm，同台面且无有效防火隔挡",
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
                "name": "喷雾瓶",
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
                "name": "喷雾瓶",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "画面中央偏下、加热板前方的台面上",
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
          "severity": "high",
          "confidence": 0.75,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物白色塑料袋相距 直接接触/紧贴，同台面且无有效防火隔挡",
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
                "name": "白色塑料袋",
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
                "name": "白色塑料袋",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面右侧不锈钢台面上",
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
          "severity": "high",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡",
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
                "name": "纸张",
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
                "name": "纸张",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面左侧台面、加热板左后方",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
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
