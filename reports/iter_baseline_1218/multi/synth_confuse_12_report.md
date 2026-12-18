# 安全分析报告：synth_confuse_12

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_12.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:37:14
- 处理耗时：24051 ms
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

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 15 项物品；OCR 完成，读取 3 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.90 | 画面右下方台面 | synth_confuse_12.jpg | 金属丝制成的多孔试管架，用于支撑试管 |
| 实验记录本 | 其他仪器 | 0.85 | 画面中部黑色托盘上 | synth_confuse_12.jpg | 一本螺旋装订的笔记本，页面上有手写记录 |
| 塑料筐 | 其他仪器 | 0.80 | 画面左侧 | synth_confuse_12.jpg | 灰色塑料筐，内装多个样品瓶 |
| 托盘 | 其他仪器 | 0.80 | 画面中部及右侧 | synth_confuse_12.jpg | 黑色塑料托盘，用于放置样品瓶、笔记本和垫纸 |
| 笔 | 其他仪器 | 0.80 | 画面中部黑色托盘上，笔记本左侧 | synth_confuse_12.jpg | 一支黑色笔放置在白色垫纸上 |
| 照明灯 | 其他仪器 | 0.75 | 画面顶部 | synth_confuse_12.jpg | 顶部横向安装的白色条形照明灯 |
| vessel | 其他仪器 | 0.33 | 画面(19%,40%) | synth_confuse_12.jpg | YOLO 检测到 vessel |
| 试管 | 玻璃与塑料器皿 | 0.95 | 画面右下方金属试管架内 | synth_confuse_12.jpg | 多支透明玻璃试管竖直放置在金属试管架中 |
| 样品瓶 | 玻璃与塑料器皿 | 0.90 | 画面左下方台面，较大样品瓶右侧 | synth_confuse_12.jpg | 多个带蓝色、绿色、白色或红色螺旋盖的透明玻璃瓶，瓶身贴有标签；两个带红色螺旋盖的透明玻璃瓶，瓶身贴有红白色标签；一个较大的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有白色标签；一个较小的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有蓝白色标签 |
| 塑料离心管 | 玻璃与塑料器皿 | 0.75 | 画面中部黑色托盘上，笔记本左侧 | synth_confuse_12.jpg | 一个带盖的半透明塑料小容器，外观类似离心管或样品杯 |

### 未确认试剂容器

- 画面左下方台面两个蓝色盖样品瓶：标签仅能确认品牌文字，无法确认具体试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.83｜来源帧：synth_confuse_12.jpg
- **Empty**｜置信度 0.40｜来源帧：synth_confuse_12.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（9183 ms）：一次 VLM 获取结构化事实，规则候选 0 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大左下方蓝色盖样品瓶标签，确认是否可读出具体试剂名称、浓度及 GHS 标识。）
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
      "frame": "synth_confuse_12.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.334,
            "location": "画面(19%,40%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              118.1,
              387.3,
              229.3,
              642.3
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              118.1,
              387.3,
              229.3,
              642.3
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面左下方台面，较大样品瓶右侧",
            "evidence": "多个带蓝色、绿色、白色或红色螺旋盖的透明玻璃瓶，瓶身贴有标签；两个带红色螺旋盖的透明玻璃瓶，瓶身贴有红白色标签；一个较大的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有白色标签；一个较小的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有蓝白色标签",
            "source": "vlm",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "瓶内具体试剂名称无法从标签清晰确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多个带蓝色、绿色、白色或红色螺旋盖的透明玻璃瓶，瓶身贴有标签；两个带红色螺旋盖的透明玻璃瓶，瓶身贴有红白色标签；一个较大的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有白色标签；一个较小的透明玻璃瓶，带蓝色螺旋盖，瓶身贴有蓝白色标签",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右下方金属试管架内",
            "evidence": "多支透明玻璃试管竖直放置在金属试管架中",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多支透明玻璃试管竖直放置在金属试管架中",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "画面右下方台面",
            "evidence": "金属丝制成的多孔试管架，用于支撑试管",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "金属丝制成的多孔试管架，用于支撑试管",
            "inference": ""
          },
          {
            "name": "塑料离心管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面中部黑色托盘上，笔记本左侧",
            "evidence": "一个带盖的半透明塑料小容器，外观类似离心管或样品杯",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器具体类型和规格无法完全确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料离心管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "一个带盖的半透明塑料小容器，外观类似离心管或样品杯",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.8,
            "location": "画面左下方台面两个蓝色盖样品瓶",
            "evidence": "瓶身标签可见 BIO BASIC 字样，但具体试剂名称、浓度等信息不清晰；瓶身标签可见 BIO BASIC 字样，但具体试剂名称不清晰；瓶身标签可见 BIO BASIC 字样，但具体试剂名称不清晰",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "标签仅能确认品牌文字，无法确认具体试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "瓶身标签可见 BIO BASIC 字样，但具体试剂名称、浓度等信息不清晰；瓶身标签可见 BIO BASIC 字样，但具体试剂名称不清晰；瓶身标签可见 BIO BASIC 字样，但具体试剂名称不清晰",
            "inference": ""
          },
          {
            "name": "实验记录本",
            "category": "其他仪器",
            "confidence": 0.85,
            "location": "画面中部黑色托盘上",
            "evidence": "一本螺旋装订的笔记本，页面上有手写记录",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "手写内容无法清晰辨认，不能作为试剂确认依据；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验记录本",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "一本螺旋装订的笔记本，页面上有手写记录",
            "inference": ""
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面中部黑色托盘上，笔记本左侧",
            "evidence": "一支黑色笔放置在白色垫纸上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "笔",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "一支黑色笔放置在白色垫纸上",
            "inference": ""
          },
          {
            "name": "托盘",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面中部及右侧",
            "evidence": "黑色塑料托盘，用于放置样品瓶、笔记本和垫纸",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "托盘",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黑色塑料托盘，用于放置样品瓶、笔记本和垫纸",
            "inference": ""
          },
          {
            "name": "塑料筐",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面左侧",
            "evidence": "灰色塑料筐，内装多个样品瓶",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料筐",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "灰色塑料筐，内装多个样品瓶",
            "inference": ""
          },
          {
            "name": "照明灯",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面顶部",
            "evidence": "顶部横向安装的白色条形照明灯",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "照明灯",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "顶部横向安装的白色条形照明灯",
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
        "ppe_checks": [],
        "reagent_checks": [
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "readable",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "BIO BASIC",
            "open": false,
            "sealed": true,
            "placement": "台面/塑料筐内",
            "confidence": 0.82
          },
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "readable",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "BIO BASIC",
            "open": false,
            "sealed": true,
            "placement": "台面/塑料筐内",
            "confidence": 0.85
          }
        ],
        "zones": {
          "样品瓶": "bench",
          "未确认试剂": "bench",
          "试管": "bench",
          "试管架": "bench",
          "塑料离心管": "bench",
          "实验记录本": "bench",
          "笔": "bench",
          "托盘": "bench",
          "塑料筐": "bench",
          "vessel": "bench",
          "照明灯": "ceiling"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_confuse_12.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_12.jpg",
      "findings": []
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
