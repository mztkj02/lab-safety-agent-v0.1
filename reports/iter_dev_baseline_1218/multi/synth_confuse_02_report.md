# 安全分析报告：synth_confuse_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:01:00
- 处理耗时：18550 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：1（其中高风险 0）
- 状态分布：uncertain 1
- 等级分布：uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧中部样品瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态为无法辨认，但同时存在可读标签文本
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：标签事实冲突；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 8 项物品；OCR 完成，读取 5 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.75 | 画面右侧中部样品瓶后方 | synth_confuse_02.jpg | 红色金属线框支架，呈方形底座和交叉支撑结构，用于托起烧杯。；透明塑料或玻璃箱体，内部可见透明器皿状物体，部分被画面边缘裁切。；透明圆柱形容器，部分被样品瓶和塑料袋遮挡。；白色长条形物体，带黑色部件，部分被样品瓶遮挡。 |
| vessel | 其他仪器 | 0.42 | 画面(36%,50%) | synth_confuse_02.jpg | YOLO 检测到 vessel |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面中央偏左的台面上 | synth_confuse_02.jpg | 大型透明玻璃烧杯，带蓝色刻度线和倾倒嘴，置于红色支架上，内装透明液体。 |
| 培养皿 | 玻璃与塑料器皿 | 0.97 | 画面右下方台面上 | synth_confuse_02.jpg | 圆形透明浅皿，内有棕黄色半透明物质及中央块状物。 |
| 样品瓶 | 玻璃与塑料器皿 | 0.95 | 画面右侧中部台面上 | synth_confuse_02.jpg | 透明玻璃小瓶，白色螺旋盖，外有透明塑料袋，瓶身贴有手写标签。 |

### 未确认试剂容器

- 画面右侧中部样品瓶内：标签不清且部分遮挡，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.52｜来源帧：synth_confuse_02.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（6346 ms）：一次 VLM 获取结构化事实，规则候选 1 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：样品瓶手写标签模糊且部分被遮挡，需放大确认标签文字及是否有 GHS 标识。）
- **风险分析 Agent**（8 ms）：保留规则状态与等级 1 个
- **证据复核 Agent**：确认 0 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_confuse_02.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.416,
            "location": "画面(36%,50%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              135.0,
              359.3,
              510.1,
              914.8
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              135.0,
              359.3,
              510.1,
              914.8
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面中央偏左的台面上",
            "evidence": "大型透明玻璃烧杯，带蓝色刻度线和倾倒嘴，置于红色支架上，内装透明液体。",
            "source": "vlm",
            "label_text": "160 300 200 100 0",
            "inventory_id": "",
            "uncertainty": "无",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "大型透明玻璃烧杯，带蓝色刻度线和倾倒嘴，置于红色支架上，内装透明液体。",
            "inference": ""
          },
          {
            "name": "培养皿",
            "category": "玻璃与塑料器皿",
            "confidence": 0.97,
            "location": "画面右下方台面上",
            "evidence": "圆形透明浅皿，内有棕黄色半透明物质及中央块状物。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "培养皿",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "圆形透明浅皿，内有棕黄色半透明物质及中央块状物。",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右侧中部台面上",
            "evidence": "透明玻璃小瓶，白色螺旋盖，外有透明塑料袋，瓶身贴有手写标签。",
            "source": "vlm",
            "label_text": "手写标签可见部分字符，但整体模糊无法可靠辨认",
            "inventory_id": "",
            "uncertainty": "标签文字模糊，无法确认具体内容",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃小瓶，白色螺旋盖，外有透明塑料袋，瓶身贴有手写标签。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面右侧中部样品瓶内",
            "evidence": "样品瓶内装有无色透明液体，瓶身有手写标签，但标签字符模糊且部分被遮挡。",
            "source": "vlm_unconfirmed",
            "label_text": "手写标签可见部分字符，无法完整辨认",
            "inventory_id": "",
            "uncertainty": "标签不清且部分遮挡，不能确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "样品瓶内装有无色透明液体，瓶身有手写标签，但标签字符模糊且部分被遮挡。",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面右侧中部样品瓶后方",
            "evidence": "红色金属线框支架，呈方形底座和交叉支撑结构，用于托起烧杯。；透明塑料或玻璃箱体，内部可见透明器皿状物体，部分被画面边缘裁切。；透明圆柱形容器，部分被样品瓶和塑料袋遮挡。；白色长条形物体，带黑色部件，部分被样品瓶遮挡。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观不完整，无法确认具体仪器名称；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "红色金属线框支架，呈方形底座和交叉支撑结构，用于托起烧杯。；透明塑料或玻璃箱体，内部可见透明器皿状物体，部分被画面边缘裁切。；透明圆柱形容器，部分被样品瓶和塑料袋遮挡。；白色长条形物体，带黑色部件，部分被样品瓶遮挡。",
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
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "手写标签可见多行字符，但整体模糊且部分被遮挡，无法可靠辨认",
            "open": false,
            "sealed": true,
            "placement": "实验台面，样品瓶外有透明塑料袋",
            "confidence": 0.86
          }
        ],
        "zones": {
          "烧杯": "实验台面",
          "培养皿": "实验台面",
          "样品瓶": "实验台面",
          "其他仪器": "实验台面",
          "vessel": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_confuse_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_02.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签状态为无法辨认，但同时存在可读标签文本",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右侧中部样品瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_text": "手写标签可见多行字符，但整体模糊且部分被遮挡，无法可靠辨认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.86
              }
            }
          ],
          "location": "画面右侧中部样品瓶内",
          "uncertainty": "标签事实冲突",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_02.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
