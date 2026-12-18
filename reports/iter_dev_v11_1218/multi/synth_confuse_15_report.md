# 安全分析报告：synth_confuse_15

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_15.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:15:11
- 处理耗时：13652 ms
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
| 其他仪器 | 其他仪器 | 0.72 | 画面右下方实验台面上 | synth_confuse_15.jpg | 白色多层抽屉式设备，正面有多个抽屉和拉手，顶部有电源线，具体用途无法确认；灰色矩形壁挂箱体，带门板和固定螺钉，可能是配电箱或控制箱；白色墙面插座，带圆形插孔；两个纸箱内装有大量白色塑料或纸质小件，形状细长或片状，具体物品无法确认 |
| muffle_furnace | 其他仪器 | 0.59 | 画面(50%,50%) | synth_confuse_15.jpg | YOLO 检测到 muffle_furnace |
| 烘箱 | 加热与温控 | 0.86 | 画面中部偏左的实验台面上 | synth_confuse_15.jpg | 白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.95 | 画面中下部实验台面上，烘箱前方 | synth_confuse_15.jpg | 透明玻璃锥形瓶，细颈、锥形瓶身，瓶口敞开 |
| 烧杯 | 玻璃与塑料器皿 | 0.93 | 画面中下部实验台面上，锥形瓶右后方 | synth_confuse_15.jpg | 透明玻璃烧杯，圆柱形杯身，杯口敞开，底部可见绿色反光 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.96｜来源帧：synth_confuse_15.jpg
- **Empty**｜置信度 0.92｜来源帧：synth_confuse_15.jpg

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
- **场景感知 Agent**（3460 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
      "frame": "synth_confuse_15.jpg",
      "facts": {
        "items": [
          {
            "name": "muffle_furnace",
            "category": "其他仪器",
            "confidence": 0.586,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 muffle_furnace；画面中未见火焰、红热或工作指示",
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
            "kind": "heat_source",
            "bbox": [],
            "observation": "YOLO 检测到 muffle_furnace；画面中未见火焰、红热或工作指示",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "yolo",
            "material": "unknown",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "烘箱",
            "category": "加热与温控",
            "confidence": 0.86,
            "location": "画面中部偏左的实验台面上",
            "evidence": "白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱；面板未见亮灯或加热指示",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "未见清晰型号或名称标签，具体类型可能为干燥箱/烘箱",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烘箱",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "白色箱体，正面有圆形观察窗和门框，顶部有电源线，外观符合烘箱；面板未见亮灯或加热指示",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面中下部实验台面上，烘箱前方",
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
            "confidence": 0.93,
            "location": "画面中下部实验台面上，锥形瓶右后方",
            "evidence": "透明玻璃烧杯，圆柱形杯身，杯口敞开，底部可见绿色反光",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "绿色可能来自底部或背景反光，不能据此判断内容物",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃烧杯，圆柱形杯身，杯口敞开，底部可见绿色反光",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.72,
            "location": "画面右下方实验台面上",
            "evidence": "白色多层抽屉式设备，正面有多个抽屉和拉手，顶部有电源线，具体用途无法确认；灰色矩形壁挂箱体，带门板和固定螺钉，可能是配电箱或控制箱；白色墙面插座，带圆形插孔；两个纸箱内装有大量白色塑料或纸质小件，形状细长或片状，具体物品无法确认",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "物品无清晰标签，无法确认名称或用途；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色多层抽屉式设备，正面有多个抽屉和拉手，顶部有电源线，具体用途无法确认；灰色矩形壁挂箱体，带门板和固定螺钉，可能是配电箱或控制箱；白色墙面插座，带圆形插孔；两个纸箱内装有大量白色塑料或纸质小件，形状细长或片状，具体物品无法确认",
            "inference": ""
          },
          {
            "id": "纸箱",
            "kind": "flammable",
            "name": "纸箱",
            "category": "易燃与可燃物",
            "confidence": 0.9,
            "location": "画面右下方实验台面上，烘箱右侧",
            "evidence": "两个敞口棕色瓦楞纸箱，内装大量白色细长或片状小件，纸箱紧邻烘箱右侧",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸板",
            "near_heat": true,
            "touching": true,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "两个敞口棕色瓦楞纸箱，内装大量白色细长或片状小件，纸箱紧邻烘箱右侧",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "烘箱",
            "right_id": "纸箱",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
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
            "confidence": 0.8
          },
          {
            "left_id": "烘箱",
            "right_id": "锥形瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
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
          "烘箱": "实验台面",
          "muffle_furnace": "实验台面",
          "锥形瓶": "实验台面",
          "烧杯": "实验台面",
          "纸箱": "实验台面",
          "其他仪器": "实验台面及墙面"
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
              "source": "yolo",
              "value": {
                "name": "muffle_furnace",
                "active": false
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
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": null,
                "protective_barrier": null,
                "touching": true,
                "directly_adjacent": null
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
          "location": "画面右下方实验台面上，烘箱右侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_15.jpg"
        },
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
              "source": "vlm",
              "value": {
                "name": "烘箱",
                "active": false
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
          "location": "画面右下方实验台面上，烘箱右侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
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
