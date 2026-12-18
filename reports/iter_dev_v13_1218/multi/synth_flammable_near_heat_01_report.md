# 安全分析报告：synth_flammable_near_heat_01

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_01.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:25:13
- 处理耗时：14502 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：6（其中高风险 3）
- 状态分布：confirmed 3，rejected 1，uncertain 2
- 等级分布：high 3，uncertain 3
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中央偏右、加热板后方 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物纸箱相距 0 cm，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面下方中央偏右、纸张前方台面 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物纸巾相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面右下方、加热板右前方台面 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 4. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧及加热板周围台面 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 5. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.40
- 位置 / 来源帧：画面左侧中部、台架下方红色物体附近 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 7 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.75 | 画面左侧中部、台架下方 | synth_flammable_near_heat_01.jpg | 黑色箱式电子仪器，正面有蓝色显示屏、按键和旋钮，连接多根线缆；外观类似电源或控制仪器，但具体型号与用途不可辨。；浅色箱式设备，正面可见接口、旋钮和连接线，部分被纸箱遮挡。；可见另一台浅色仪器的一部分，带黑色接口或旋钮，主体被画面边缘和前方设备遮挡。；一个敞口不锈钢盆状容器，内壁反光，位于实验台面前缘。；可见红色圆筒状物体的一部分，被台架和线缆遮挡。 |
| 加热板 | 加热与温控 | 0.95 | 画面中央偏下、黑色实验台面上 | synth_flammable_near_heat_01.jpg | 圆形金属加热盘，盘面中央呈红热状态，带电源线和侧面旋钮，位于纸箱前方。 |

### 未确认试剂容器

- 画面左侧中部、台架下方红色物体附近：无法读取清晰标签，不能根据颜色或位置判断试剂名称。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（6001 ms）：一次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 3 个，不确定 2 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
      "frame": "synth_flammable_near_heat_01.jpg",
      "facts": {
        "items": [
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.95,
            "location": "画面中央偏下、黑色实验台面上",
            "evidence": "圆形金属加热盘，盘面中央呈红热状态，带电源线和侧面旋钮，位于纸箱前方。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是否同时具备磁力搅拌功能。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "圆形金属加热盘，盘面中央呈红热状态，带电源线和侧面旋钮，位于纸箱前方。",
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
            "confidence": 0.75,
            "location": "画面左侧中部、台架下方",
            "evidence": "黑色箱式电子仪器，正面有蓝色显示屏、按键和旋钮，连接多根线缆；外观类似电源或控制仪器，但具体型号与用途不可辨。；浅色箱式设备，正面可见接口、旋钮和连接线，部分被纸箱遮挡。；可见另一台浅色仪器的一部分，带黑色接口或旋钮，主体被画面边缘和前方设备遮挡。；一个敞口不锈钢盆状容器，内壁反光，位于实验台面前缘。；可见红色圆筒状物体的一部分，被台架和线缆遮挡。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观不足以确认是否为灭火器或其他设备。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色箱式电子仪器，正面有蓝色显示屏、按键和旋钮，连接多根线缆；外观类似电源或控制仪器，但具体型号与用途不可辨。；浅色箱式设备，正面可见接口、旋钮和连接线，部分被纸箱遮挡。；可见另一台浅色仪器的一部分，带黑色接口或旋钮，主体被画面边缘和前方设备遮挡。；一个敞口不锈钢盆状容器，内壁反光，位于实验台面前缘。；可见红色圆筒状物体的一部分，被台架和线缆遮挡。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.4,
            "location": "画面左侧中部、台架下方红色物体附近",
            "evidence": "可见带红色区域的容器或物体，但标签被遮挡且文字不可辨。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法读取清晰标签，不能根据颜色或位置判断试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "可见带红色区域的容器或物体，但标签被遮挡且文字不可辨。",
            "inference": ""
          },
          {
            "id": "纸箱",
            "kind": "flammable",
            "name": "纸箱",
            "category": "易燃/可燃物",
            "confidence": 0.95,
            "location": "画面中央偏右、加热板后方",
            "evidence": "棕色瓦楞纸箱，底部紧邻加热板后缘，位于同一黑色实验台面上。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸板",
            "near_heat": true,
            "touching": true,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "棕色瓦楞纸箱，底部紧邻加热板后缘，位于同一黑色实验台面上。",
            "inference": ""
          },
          {
            "id": "纸张",
            "kind": "flammable",
            "name": "纸张",
            "category": "易燃/可燃物",
            "confidence": 0.95,
            "location": "画面右下方、加热板右前方台面",
            "evidence": "多张带横线的白色纸张叠放在加热板右侧台面上，与加热板之间无明显隔挡。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "多张带横线的白色纸张叠放在加热板右侧台面上，与加热板之间无明显隔挡。",
            "inference": ""
          },
          {
            "id": "纸巾",
            "kind": "flammable",
            "name": "纸巾",
            "category": "易燃/可燃物",
            "confidence": 0.9,
            "location": "画面下方中央偏右、纸张前方台面",
            "evidence": "一团揉皱的白色纸巾，位于加热板前方台面，与加热板之间无隔挡。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "一团揉皱的白色纸巾，位于加热板前方台面，与加热板之间无隔挡。",
            "inference": ""
          },
          {
            "id": "线缆",
            "kind": "obstruction",
            "name": "线缆",
            "category": "障碍物",
            "confidence": 0.85,
            "location": "画面左侧及加热板周围台面",
            "evidence": "多根白色和黑色电源线、连接线在台面上缠绕，部分靠近加热板底座。",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "塑料/金属",
            "near_heat": true,
            "touching": true,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "多根白色和黑色电源线、连接线在台面上缠绕，部分靠近加热板底座。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "纸箱",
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
            "right_id": "纸张",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.85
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
            "confidence": 0.85
          },
          {
            "left_id": "加热板",
            "right_id": "线缆",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.85
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "线缆",
            "kind": "cable",
            "location": "画面左侧及加热板周围台面",
            "confidence": 0.85,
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
            "placement": "画面左侧中部、台架下方红色物体附近",
            "confidence": 0.4
          }
        ],
        "zones": {
          "加热板": "实验台面",
          "纸箱": "实验台面",
          "纸张": "实验台面",
          "纸巾": "实验台面",
          "其他仪器": "实验台面",
          "未确认试剂": "实验台面",
          "线缆": "实验台面"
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
          "severity": "high",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物纸巾相距 直接接触/紧贴，同台面且无有效防火隔挡",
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
                "name": "纸巾",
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
                "name": "纸巾",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面下方中央偏右、纸张前方台面",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物纸箱相距 0 cm，同台面且无有效防火隔挡",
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
                "name": "纸箱",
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
              "source": "vlm",
              "value": {
                "name": "纸箱",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面中央偏右、加热板后方",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.85,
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
          "location": "画面右下方、加热板右前方台面",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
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
                "name": "线缆",
                "kind": "obstruction"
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
              "source": "vlm",
              "value": {
                "name": "线缆",
                "hazard_class": "unknown",
                "source": "vlm",
                "verified": false
              }
            }
          ],
          "location": "画面左侧及加热板周围台面",
          "uncertainty": "未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_01.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.4,
          "status": "uncertain",
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左侧中部、台架下方红色物体附近"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "vlm_unconfirmed",
              "value": {
                "label_status": "",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": null,
                "ocr_complete": null,
                "confidence": 0.4
              }
            }
          ],
          "location": "画面左侧中部、台架下方红色物体附近",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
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
                "id": "线缆",
                "kind": "cable",
                "location": "画面左侧及加热板周围台面",
                "confidence": 0.85,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面左侧及加热板周围台面",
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
