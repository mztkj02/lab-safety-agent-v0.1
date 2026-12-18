# 安全分析报告：synth_flammable_near_heat_03

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:48
- 处理耗时：41742 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：confirmed 3，rejected 1，uncertain 1
- 等级分布：medium 3，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.78
- 位置 / 来源帧：画面左下，量筒左侧 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：画面右上后方 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 3. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.70
- 位置 / 来源帧：画面右上后方，另一白色大瓶左侧 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签无法辨认，且检查完整
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 4. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右上及后方架面 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型物品识别失败：无法从模型返回中解析 JSON：{"items": [{"name": "圆底烧瓶", "category": "玻璃与塑料器皿", "confidence": 0.98, "location": "画面中央", "evidence": "透明玻璃圆底烧瓶置于黑色加热装置上，瓶内盛有透明液体，瓶颈处有侧口连接软管。", "label_text": "", "uncertainty": ""}, {"name": "温度计", "；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| vessel | 其他仪器 | 0.48 | 画面(48%,46%) | synth_flammable_near_heat_03.jpg | YOLO 检测到 vessel |


## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（25712 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大左侧深色液体瓶的瓶身和瓶盖区域，确认是否有可读标签、GHS 标识及容器是否密封。）
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 3 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
      "frame": "synth_flammable_near_heat_03.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.483,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "id": "heating_device",
            "kind": "heat_source",
            "name": "黑色加热设备",
            "category": "热源",
            "confidence": 0.86,
            "location": "画面中央偏下，圆底烧瓶下方",
            "evidence": "黑色底座上承托圆底烧瓶，正面可见红色旋钮和绿色指示部件；无法确认是否正在加热",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "unknown",
            "near_heat": false,
            "touching": true,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "黑色底座上承托圆底烧瓶，正面可见红色旋钮和绿色指示部件；无法确认是否正在加热",
            "inference": ""
          },
          {
            "id": "dark_liquid_wash_bottle",
            "kind": "reagent_container",
            "name": "深色液体洗瓶",
            "category": "试剂容器",
            "confidence": 0.82,
            "location": "画面左下，量筒左侧",
            "evidence": "半透明塑料瓶内为深色液体，瓶口有白色尖嘴盖；标签文字不可辨",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "unknown",
            "class_id": "",
            "bbox": [],
            "observation": "半透明塑料瓶内为深色液体，瓶口有白色尖嘴盖；标签文字不可辨",
            "inference": ""
          },
          {
            "id": "graduated_cylinder",
            "kind": "glassware",
            "name": "量筒",
            "category": "玻璃器皿",
            "confidence": 0.88,
            "location": "画面左下偏中，洗瓶右侧",
            "evidence": "透明带刻度量筒，底部有底座，未见明确液面",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic_or_glass",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "透明带刻度量筒，底部有底座，未见明确液面",
            "inference": ""
          },
          {
            "id": "rear_white_jug_red_cap",
            "kind": "reagent_container",
            "name": "白色带红盖大瓶",
            "category": "试剂容器",
            "confidence": 0.78,
            "location": "画面右上后方",
            "evidence": "白色塑料大瓶，红色瓶盖，瓶身有标签但文字不可辨",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "unknown",
            "class_id": "",
            "bbox": [],
            "observation": "白色塑料大瓶，红色瓶盖，瓶身有标签但文字不可辨",
            "inference": ""
          },
          {
            "id": "rear_white_jug_red_cap_2",
            "kind": "reagent_container",
            "name": "白色带红盖大瓶",
            "category": "试剂容器",
            "confidence": 0.76,
            "location": "画面右上后方，另一白色大瓶左侧",
            "evidence": "白色塑料大瓶，红色瓶盖，瓶身标签文字不可辨",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "plastic",
            "near_heat": false,
            "touching": false,
            "source": "unknown",
            "class_id": "",
            "bbox": [],
            "observation": "白色塑料大瓶，红色瓶盖，瓶身标签文字不可辨",
            "inference": ""
          },
          {
            "id": "cardboard_boxes",
            "kind": "obstacle",
            "name": "纸箱",
            "category": "障碍物",
            "confidence": 0.8,
            "location": "画面右上及后方架面",
            "evidence": "多个棕色纸箱堆放在后方架面，未见明确占用通道",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "cardboard",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "多个棕色纸箱堆放在后方架面，未见明确占用通道",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "heating_device",
            "right_id": "vessel",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.86
          },
          {
            "left_id": "heating_device",
            "right_id": "dark_liquid_wash_bottle",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.72
          },
          {
            "left_id": "heating_device",
            "right_id": "graduated_cylinder",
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
        "reagent_checks": [
          {
            "item_id": "vessel",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": false,
            "placement": "实验台加热设备上",
            "confidence": 0.82
          },
          {
            "item_id": "dark_liquid_wash_bottle",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台左侧",
            "confidence": 0.78
          },
          {
            "item_id": "rear_white_jug_red_cap",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "后方架面",
            "confidence": 0.72
          },
          {
            "item_id": "rear_white_jug_red_cap_2",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "后方架面",
            "confidence": 0.7
          }
        ],
        "zones": {
          "vessel": "实验台",
          "heating_device": "实验台",
          "dark_liquid_wash_bottle": "实验台",
          "graduated_cylinder": "实验台",
          "rear_white_jug_red_cap": "后方架面",
          "rear_white_jug_red_cap_2": "后方架面",
          "cardboard_boxes": "后方架面"
        },
        "scene_zone": "实验台",
        "source_image": "synth_flammable_near_heat_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_03.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "热源明确未工作，不构成加热附近的火灾风险",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "visual",
              "value": {
                "name": "黑色加热设备",
                "active": false
              }
            },
            {
              "fact": "候选易燃物",
              "source": "unknown",
              "value": {
                "name": "深色液体洗瓶",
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
                "name": "深色液体洗瓶",
                "hazard_class": "unknown",
                "source": "unknown",
                "verified": false
              }
            }
          ],
          "location": "画面左下，量筒左侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且检查完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "unknown",
              "value": {
                "name": "白色带红盖大瓶",
                "location": "画面右上后方"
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
                "confidence": 0.72
              }
            }
          ],
          "location": "画面右上后方",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.7,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且检查完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "unknown",
              "value": {
                "name": "白色带红盖大瓶",
                "location": "画面右上后方，另一白色大瓶左侧"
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
                "confidence": 0.7
              }
            }
          ],
          "location": "画面右上后方，另一白色大瓶左侧",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.78,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签无法辨认，且检查完整",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "unknown",
              "value": {
                "name": "深色液体洗瓶",
                "location": "画面左下，量筒左侧"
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
                "confidence": 0.78
              }
            }
          ],
          "location": "画面左下，量筒左侧",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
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
                "id": "cardboard_boxes",
                "kind": "obstacle",
                "name": "纸箱",
                "category": "障碍物",
                "confidence": 0.8,
                "location": "画面右上及后方架面",
                "evidence": "多个棕色纸箱堆放在后方架面，未见明确占用通道",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "cardboard",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "多个棕色纸箱堆放在后方架面，未见明确占用通道",
                "inference": ""
              }
            }
          ],
          "location": "画面右上及后方架面",
          "uncertainty": "缺少可靠路径影响事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
