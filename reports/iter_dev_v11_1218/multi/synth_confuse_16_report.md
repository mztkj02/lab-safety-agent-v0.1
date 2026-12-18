# 安全分析报告：synth_confuse_16

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_16.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:15:11
- 处理耗时：13125 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：0（其中高风险 0）
- 状态分布：无
- 等级分布：无
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 9 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.60 | 洁净工作台下方架层 | synth_confuse_16.jpg | 可见浅色箱式设备及叠放的控制或电源模块，带旋钮、接口和线缆；具体用途无法确认。；可见显示器、键盘及相连的台式设备，显示器显示彩色界面；具体仪器类型无法确认。；架层内可见蓝色塑料箱、线缆和袋装物品，具体设备或耗材无法确认。 |
| 洁净工作台 | 安全与应急 | 0.95 | 画面中央 | synth_confuse_16.jpg | 大型不锈钢工作台，带透明前窗、顶部照明和内部操作区，人员在其中操作。 |
| 培养皿 | 玻璃与塑料器皿 | 0.90 | 洁净工作台内部台面中央 | synth_confuse_16.jpg | 人员双手前方可见多个圆形浅皿叠放或并排。 |
| 移液枪 | 玻璃与塑料器皿 | 0.55 | 洁净工作台内部，人员右手附近 | synth_confuse_16.jpg | 人员手持细长移液工具，前端朝向培养皿；外观可能为移液枪或移液管。 |
| 实验服 | 通用工具与耗材 | 0.95 | 洁净工作台内部人员身上 | synth_confuse_16.jpg | 人员穿着白色长袖实验服。 |
| 实验手套 | 通用工具与耗材 | 0.90 | 洁净工作台内部人员双手 | synth_confuse_16.jpg | 人员双手佩戴浅色手套。 |
| 护目镜 | 通用工具与耗材 | 0.90 | 洁净工作台内部人员面部 | synth_confuse_16.jpg | 人员佩戴透明防护眼镜。 |


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.90｜来源帧：synth_confuse_16.jpg
- **Hetero**｜置信度 0.88｜来源帧：synth_confuse_16.jpg
- **Homo**｜置信度 0.60｜来源帧：synth_confuse_16.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（4030 ms）：一次 VLM 获取结构化事实，规则候选 0 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大人员双手、移液工具和培养皿区域，确认工具类型及是否正在向容器移液或取用化学品。）
  - 规则引擎未产生候选（可能画面正常，也可能结构化事实不足）
- **风险分析 Agent**：保留规则状态与等级 0 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_confuse_16.jpg",
      "facts": {
        "items": [
          {
            "name": "洁净工作台",
            "category": "安全与应急",
            "confidence": 0.95,
            "location": "画面中央",
            "evidence": "大型不锈钢工作台，带透明前窗、顶部照明和内部操作区，人员在其中操作。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法仅凭外观完全排除生物安全柜，但未见明显生物安全柜标识。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洁净工作台",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "大型不锈钢工作台，带透明前窗、顶部照明和内部操作区，人员在其中操作。",
            "inference": ""
          },
          {
            "name": "培养皿",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "洁净工作台内部台面中央",
            "evidence": "人员双手前方可见多个圆形浅皿叠放或并排。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "培养皿",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "人员双手前方可见多个圆形浅皿叠放或并排。",
            "inference": ""
          },
          {
            "name": "移液枪",
            "category": "玻璃与塑料器皿",
            "confidence": 0.55,
            "location": "洁净工作台内部，人员右手附近",
            "evidence": "人员手持细长移液工具，前端朝向培养皿；外观可能为移液枪或移液管。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "工具被手部遮挡，无法确认具体类型。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液枪",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "人员手持细长移液工具，前端朝向培养皿；外观可能为移液枪或移液管。",
            "inference": ""
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.95,
            "location": "洁净工作台内部人员身上",
            "evidence": "人员穿着白色长袖实验服。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验服",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人员穿着白色长袖实验服。",
            "inference": ""
          },
          {
            "name": "护目镜",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "洁净工作台内部人员面部",
            "evidence": "人员佩戴透明防护眼镜。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "护目镜",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人员佩戴透明防护眼镜。",
            "inference": ""
          },
          {
            "name": "实验手套",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "洁净工作台内部人员双手",
            "evidence": "人员双手佩戴浅色手套。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验手套",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人员双手佩戴浅色手套。",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.6,
            "location": "洁净工作台下方架层",
            "evidence": "可见浅色箱式设备及叠放的控制或电源模块，带旋钮、接口和线缆；具体用途无法确认。；可见显示器、键盘及相连的台式设备，显示器显示彩色界面；具体仪器类型无法确认。；架层内可见蓝色塑料箱、线缆和袋装物品，具体设备或耗材无法确认。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "光线较暗且物品被遮挡。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见浅色箱式设备及叠放的控制或电源模块，带旋钮、接口和线缆；具体用途无法确认。；可见显示器、键盘及相连的台式设备，显示器显示彩色界面；具体仪器类型无法确认。；架层内可见蓝色塑料箱、线缆和袋装物品，具体设备或耗材无法确认。",
            "inference": ""
          }
        ],
        "relations": [],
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "洁净工作台内部中央",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": true,
            "gloves": true,
            "coat": true,
            "confidence": 0.9,
            "activity": "biosafety_cabinet",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {
          "洁净工作台": "洁净工作台",
          "培养皿": "洁净工作台内部台面",
          "移液枪": "洁净工作台内部台面",
          "实验服": "洁净工作台内部",
          "护目镜": "洁净工作台内部",
          "实验手套": "洁净工作台内部",
          "其他仪器": "洁净工作台下方架层"
        },
        "scene_zone": "洁净工作台",
        "source_image": "synth_confuse_16.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_16.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
