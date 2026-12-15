# 安全分析报告：synth_flammable_near_heat_03

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_flammable_near_heat_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 22:19:59
- 处理耗时：93595 ms
- 模型调用：7 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 1）
- 状态分布：confirmed 1，uncertain 3
- 等级分布：high 1，uncertain 3
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：synth_flammable_near_heat_03.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：中央黑色加热板/加热套上放置圆底烧瓶，其左侧紧邻塑料量筒和洗瓶，前方台面有纸巾，均属可燃物且靠近热源。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FLAMMABLE_NEAR_HEAT']；案例 无
- 规则 ID：FOCUSED-DS-FLAMMABLE_NEAR_HEAT

### 2. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：右上角 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左上角 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 4. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.00
- 位置 / 来源帧：左侧 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：关键事实置信度 0.00 低于 0.70；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.80 | 右侧 | synth_flammable_near_heat_03.jpg | 白色管道和阀门，可能用于液体传输 |
| vessel | 其他仪器 | 0.40 | 画面(48%,46%) | synth_flammable_near_heat_03.jpg | YOLO 检测到 vessel |
| 加热板 | 加热与温控 | 0.99 | 底部 | synth_flammable_near_heat_03.jpg | 黑色平面，带有控制旋钮和电线连接 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.99 | 中心 | synth_flammable_near_heat_03.jpg | 透明玻璃材质，底部为圆形，顶部有长颈和刻度 |


## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（40537 ms）：6 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：ppe、flammable、spill
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 3 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_flammable_near_heat_03.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.402,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              323.2,
              406.0,
              553.6,
              766.3
            ],
            "bbox_norm_xyxy": [
              0.3563395810363837,
              0.3171875,
              0.6103638368246969,
              0.598671875
            ],
            "instance_id": "inst_d259e3d6269bb0e8",
            "id": "inst_d259e3d6269bb0e8",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              323.2,
              406.0,
              553.6,
              766.3
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              150.0,
              400.0,
              350.0
            ],
            "bbox_norm_xyxy": [
              0.2205071664829107,
              0.1171875,
              0.4410143329658214,
              0.2734375
            ],
            "instance_id": "inst_ab574ca307eabe58",
            "id": "inst_ab574ca307eabe58",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              200.0,
              150.0,
              400.0,
              350.0
            ],
            "observation": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "底部",
            "evidence": "黑色平面，带有控制旋钮和电线连接",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              450.0,
              500.0,
              550.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.3515625,
              0.5512679162072768,
              0.4296875
            ],
            "instance_id": "inst_983b23c064399f27",
            "id": "inst_983b23c064399f27",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [
              300.0,
              450.0,
              500.0,
              550.0
            ],
            "observation": "黑色平面，带有控制旋钮和电线连接",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "右侧",
            "evidence": "白色管道和阀门，可能用于液体传输",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              600.0,
              250.0,
              700.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.6615214994487321,
              0.1953125,
              0.7717750826901875,
              0.3515625
            ],
            "instance_id": "inst_c6598146704a2cd4",
            "id": "inst_c6598146704a2cd4",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              600.0,
              250.0,
              700.0,
              450.0
            ],
            "observation": "白色管道和阀门，可能用于液体传输",
            "inference": ""
          },
          {
            "id": "heating_plate",
            "name": "加热板",
            "kind": "heat_source",
            "evidence": "黑色平面，带有控制旋钮和电线连接",
            "confidence": 0.9,
            "source": "structured_fact",
            "class_id": "",
            "category": "加热与温控",
            "bbox": [],
            "location": "底部",
            "observation": "黑色平面，带有控制旋钮和电线连接",
            "inference": "",
            "validation_error": "missing_confidence",
            "active": true,
            "hazard_class": "none",
            "material": "unknown"
          },
          {
            "id": "plastic_graduated_cylinder",
            "name": "塑料量筒",
            "kind": "plastic_vessel",
            "evidence": "透明塑料材质，带刻度和细长的圆柱形状",
            "confidence": 0.8,
            "source": "structured_fact",
            "class_id": "",
            "category": "plastic_vessel",
            "bbox": [],
            "location": "",
            "observation": "透明塑料材质，带刻度和细长的圆柱形状",
            "inference": ""
          },
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.402,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "中心",
            "evidence": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "source": "vlm",
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃材质，底部为圆形，顶部有长颈和刻度",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.99,
            "location": "底部",
            "evidence": "黑色平面，带有控制旋钮和电线连接",
            "source": "vlm",
            "id": "加热板",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "黑色平面，带有控制旋钮和电线连接",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "右侧",
            "evidence": "白色管道和阀门，可能用于液体传输",
            "source": "vlm",
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色管道和阀门，可能用于液体传输",
            "inference": ""
          },
          {
            "id": "plastic graduated cylinder",
            "name": "塑料量筒",
            "kind": "塑料器皿",
            "category": "玻璃与塑料器皿",
            "location": "左侧",
            "evidence": "透明塑料材质，带刻度和细长的圆柱形状",
            "confidence": 0.0,
            "validation_error": "missing_confidence",
            "source": "structured_fact",
            "class_id": "",
            "bbox": [],
            "observation": "透明塑料材质，带刻度和细长的圆柱形状",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "heating_plate",
            "right_id": "plastic graduated cylinder",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          },
          {
            "left_id": "heating_plate",
            "right_id": "inst_d259e3d6269bb0e8",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 1.0
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "box1",
            "kind": "纸箱",
            "location": "左上角",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "box2",
            "kind": "纸箱",
            "location": "右上角",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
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
        "reagent_checks": [
          {
            "item_id": "inst_d259e3d6269bb0e8",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "侧面",
            "confidence": 0.402
          },
          {
            "item_id": "inst_ab574ca307eabe58",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "侧面",
            "confidence": 0.99
          },
          {
            "item_id": "inst_983b23c064399f27",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "侧面",
            "confidence": 0.99
          },
          {
            "item_id": "inst_c6598146704a2cd4",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "侧面",
            "confidence": 0.8
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室中有各种化学设备和试剂。",
        "reagent_rechecked": false,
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
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "structured_fact",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "structured_fact",
              "value": {
                "name": "塑料量筒",
                "kind": "塑料器皿"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": 10.0,
                "distance_verified": true,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false,
                "contact_inferred_distance": false,
                "pixel_adjacency_gap": null
              }
            },
            {
              "fact": "化学身份",
              "source": "structured_fact",
              "value": {
                "name": "塑料量筒",
                "hazard_class": "combustible",
                "source": "structured_fact",
                "verified": true
              }
            }
          ],
          "location": "左侧",
          "uncertainty": "关键事实置信度 0.00 低于 0.70",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "plastic graduated cylinder",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "flammable_near_heat",
              "rule_id": "RR-FLAMMABLE-HEAT-001",
              "matched_rule_ids": [
                "RR-FLAMMABLE-HEAT-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
              "location": "左侧",
              "uncertainty": "关键事实置信度 0.00 低于 0.70",
              "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
              "evidence_chain": [
                {
                  "fact": "热源",
                  "source": "structured_fact",
                  "value": {
                    "name": "加热板",
                    "active": true
                  }
                },
                {
                  "fact": "候选易燃物",
                  "source": "structured_fact",
                  "value": {
                    "name": "塑料量筒",
                    "kind": "塑料器皿"
                  }
                },
                {
                  "fact": "距离与空间关系",
                  "source": "structured_fact",
                  "value": {
                    "distance_cm": 10.0,
                    "distance_verified": true,
                    "same_surface": true,
                    "protective_barrier": false,
                    "touching": false,
                    "directly_adjacent": false,
                    "contact_inferred_distance": false,
                    "pixel_adjacency_gap": null
                  }
                },
                {
                  "fact": "化学身份",
                  "source": "structured_fact",
                  "value": {
                    "name": "塑料量筒",
                    "hazard_class": "combustible",
                    "source": "structured_fact",
                    "verified": true
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
                "id": "box2",
                "kind": "纸箱",
                "location": "右上角",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右上角",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "box2",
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
              "location": "右上角",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "box2",
                    "kind": "纸箱",
                    "location": "右上角",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
                "id": "box1",
                "kind": "纸箱",
                "location": "左上角",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左上角",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg",
          "bbox_xyxy": [],
          "instance_id": "box1",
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
              "location": "左上角",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "box1",
                    "kind": "纸箱",
                    "location": "左上角",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_flammable_near_heat_03.jpg"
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
