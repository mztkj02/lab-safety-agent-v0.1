# 安全分析报告：synth_confuse_15

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_15.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:01:13
- 处理耗时：16472 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：rejected 1
- 等级分布：uncertain 1
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 7 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| muffle_furnace | 其他仪器 | 0.59 | 画面(50%,50%) | synth_confuse_15.jpg | YOLO 检测到 muffle_furnace |
| 其他仪器 | 其他仪器 | 0.55 | 画面右下部实验台面上 | synth_confuse_15.jpg | 白色多层抽屉式设备，正面有多个抽屉和把手，顶部有红色按钮及电源线，具体用途无法确认；灰色矩形壁挂箱体，表面有螺钉和标签痕迹，可能是配电箱或控制箱；白色墙面插座，带圆形插孔；两个纸箱内装有大量白色塑料或纸质小件，形状细长或片状，具体物品无法确认 |
| 烘箱 | 加热与温控 | 0.86 | 画面中部偏左的实验台面上 | synth_confuse_15.jpg | 白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.95 | 画面中下部实验台面上、烘箱前方 | synth_confuse_15.jpg | 透明玻璃锥形瓶，细颈、锥形瓶身，瓶口敞开 |
| 烧杯 | 玻璃与塑料器皿 | 0.90 | 画面中下部实验台面上、锥形瓶右后方 | synth_confuse_15.jpg | 透明玻璃烧杯，圆柱形杯身，杯口敞开，底部呈绿色反光 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.96｜来源帧：synth_confuse_15.jpg
- **Empty**｜置信度 0.92｜来源帧：synth_confuse_15.jpg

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
- **场景感知 Agent**（4566 ms）：一次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 1 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 0 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_confuse_15.jpg",
      "facts": {
        "items": [
          {
            "name": "muffle_furnace",
            "category": "其他仪器",
            "confidence": 0.586,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 muffle_furnace",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              47.7,
              0.0,
              853.6,
              1280.0
            ],
            "id": "muffle_furnace",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              47.7,
              0.0,
              853.6,
              1280.0
            ],
            "observation": "YOLO 检测到 muffle_furnace",
            "inference": ""
          },
          {
            "name": "烘箱",
            "category": "加热与温控",
            "confidence": 0.86,
            "location": "画面中部偏左的实验台面上",
            "evidence": "白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱；未见工作指示或加热状态证据",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "未见清晰型号或名称标签，具体类型可能为干燥箱或烘箱",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烘箱",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱；未见工作指示或加热状态证据",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "unknown",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "纸箱",
            "category": "障碍物",
            "confidence": 0.78,
            "location": "画面右下部实验台面上",
            "evidence": "两个纸箱放在台面右侧，内装大量白色细长或片状小件；未见其占用地面通道、门口或出口",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认箱内物品名称，不能作为试剂或器皿确认；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "obstruction",
            "bbox": [],
            "observation": "两个纸箱放在台面右侧，内装大量白色细长或片状小件；未见其占用地面通道、门口或出口",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "纸板",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面中下部实验台面上、烘箱前方",
            "evidence": "透明玻璃锥形瓶，细颈、锥形瓶身，瓶口敞开",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "锥形瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃锥形瓶，细颈、锥形瓶身，瓶口敞开",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面中下部实验台面上、锥形瓶右后方",
            "evidence": "透明玻璃烧杯，圆柱形杯身，杯口敞开，底部呈绿色反光",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "未见刻度或标签，绿色可能来自底部或背景反光",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，圆柱形杯身，杯口敞开，底部呈绿色反光",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "烘箱",
            "right_id": "锥形瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.82
          },
          {
            "left_id": "烘箱",
            "right_id": "烧杯",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.82
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "其他仪器",
            "kind": "cardboard_box",
            "location": "画面右下部实验台面上",
            "confidence": 0.78,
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
            "item_id": "锥形瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "实验台面",
            "confidence": 0.9
          },
          {
            "item_id": "烧杯",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "实验台面",
            "confidence": 0.88
          }
        ],
        "zones": {
          "烘箱": "实验台面",
          "锥形瓶": "实验台面",
          "烧杯": "实验台面",
          "其他仪器": "实验台面",
          "muffle_furnace": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_confuse_15.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_15.jpg",
      "findings": [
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
                "id": "其他仪器",
                "kind": "cardboard_box",
                "location": "画面右下部实验台面上",
                "confidence": 0.78,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右下部实验台面上",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_15.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
