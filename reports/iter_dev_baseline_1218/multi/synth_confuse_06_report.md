# 安全分析报告：synth_confuse_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:01:01
- 处理耗时：19022 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：uncertain 2
- 等级分布：uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面上方背景台面 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.65 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面上方背景台面白色瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态为无法辨认，但同时存在可读标签文本
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：标签事实冲突；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 3 个目标；视觉模型返回 7 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 其他仪器 | 其他仪器 | 0.70 | 画面上方背景台面 | synth_confuse_06.jpg | 蓝白色塑料盒状装置，正面有白色标签，外观类似实验用盒式设备或耗材盒 |
| vessel | 其他仪器 | 0.66 | 画面(93%,7%) | synth_confuse_06.jpg | YOLO 检测到 vessel |
| 试剂瓶 | 其他仪器 | 0.65 | 画面上方背景台面 | synth_confuse_06.jpg | 白色或半透明塑料瓶，带标签，位于背景架上 |
| measuring_cylinder | 其他仪器 | 0.44 | 画面(11%,42%) | synth_confuse_06.jpg | YOLO 检测到 measuring_cylinder |
| 量筒 | 玻璃与塑料器皿 | 0.98 | 画面左侧前景，竖直放置于台面 | synth_confuse_06.jpg | 透明玻璃量筒，带刻度线和底座，筒身可见数字刻度 |
| 样品瓶 | 玻璃与塑料器皿 | 0.95 | 画面中央前景台面 | synth_confuse_06.jpg | 透明玻璃试剂瓶，蓝色螺旋盖，瓶内有无色透明液体，瓶身贴有危险品标签 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.75 | 画面左下前景，部分虚化 | synth_confuse_06.jpg | 透明玻璃球形瓶体，位于量筒前方，部分被画面边缘裁切且失焦 |

### 未确认试剂容器

- 画面上方背景台面白色瓶内：标签失焦且部分遮挡，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.93｜来源帧：synth_confuse_06.jpg
- **Empty**｜置信度 0.83｜来源帧：synth_confuse_06.jpg
- **Residue**｜置信度 0.64｜来源帧：synth_confuse_06.jpg
- **Hetero**｜置信度 0.51｜来源帧：synth_confuse_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（7426 ms）：一次 VLM 获取结构化事实，规则候选 2 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：背景白色试剂瓶和蓝白色盒状装置失焦且标签文字模糊，需放大确认标签是否可读及容器类型。）
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_confuse_06.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.659,
            "location": "画面(93%,7%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              781.7,
              0.0,
              906.1,
              182.6
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              781.7,
              0.0,
              906.1,
              182.6
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "measuring_cylinder",
            "category": "其他仪器",
            "confidence": 0.437,
            "location": "画面(11%,42%)",
            "evidence": "YOLO 检测到 measuring_cylinder",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              12.3,
              0.0,
              190.3,
              1075.6
            ],
            "id": "measuring_cylinder",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              12.3,
              0.0,
              190.3,
              1075.6
            ],
            "observation": "YOLO 检测到 measuring_cylinder",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面左侧前景，竖直放置于台面",
            "evidence": "透明玻璃量筒，带刻度线和底座，筒身可见数字刻度",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃量筒，带刻度线和底座，筒身可见数字刻度",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面中央前景台面",
            "evidence": "透明玻璃试剂瓶，蓝色螺旋盖，瓶内有无色透明液体，瓶身贴有危险品标签",
            "source": "vlm",
            "label_text": "TOXIC / CORROSIVE",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃试剂瓶，蓝色螺旋盖，瓶内有无色透明液体，瓶身贴有危险品标签",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.9,
            "location": "画面上方背景台面白色瓶内",
            "evidence": "瓶内为无色透明液体，瓶身仅见骷髅和腐蚀性危险标识，无清晰试剂名称标签；背景白色瓶身有标签，但文字模糊不可读",
            "source": "vlm_unconfirmed",
            "label_text": "TOXIC / CORROSIVE",
            "inventory_id": "",
            "uncertainty": "标签失焦且部分遮挡，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "瓶内为无色透明液体，瓶身仅见骷髅和腐蚀性危险标识，无清晰试剂名称标签；背景白色瓶身有标签，但文字模糊不可读",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面左下前景，部分虚化",
            "evidence": "透明玻璃球形瓶体，位于量筒前方，部分被画面边缘裁切且失焦",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "前景虚化且仅见部分瓶体，具体规格无法确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃球形瓶体，位于量筒前方，部分被画面边缘裁切且失焦",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "画面上方背景台面",
            "evidence": "蓝白色塑料盒状装置，正面有白色标签，外观类似实验用盒式设备或耗材盒",
            "source": "vlm",
            "label_text": "标签文字模糊不可辨",
            "inventory_id": "",
            "uncertainty": "背景失焦，无法确认具体设备类型；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "蓝白色塑料盒状装置，正面有白色标签，外观类似实验用盒式设备或耗材盒",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.65,
            "location": "画面上方背景台面",
            "evidence": "白色或半透明塑料瓶，带标签，位于背景架上",
            "source": "vlm",
            "label_text": "标签文字模糊不可辨",
            "inventory_id": "",
            "uncertainty": "背景失焦，瓶体部分被遮挡，无法确认具体类型和标签内容；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色或半透明塑料瓶，带标签，位于背景架上",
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
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": false,
            "ghs_visible": true,
            "label_text": "TOXIC / CORROSIVE",
            "open": false,
            "sealed": true,
            "placement": "实验台面中央前景，直立放置",
            "confidence": 0.9
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": true,
            "label_text": "TOXIC / CORROSIVE",
            "open": null,
            "sealed": null,
            "placement": "画面上方背景台面白色瓶内",
            "confidence": 0.72
          },
          {
            "item_id": "试剂瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "标签文字模糊不可辨",
            "open": null,
            "sealed": null,
            "placement": "画面上方背景架上",
            "confidence": 0.65
          }
        ],
        "zones": {
          "量筒": "实验台面",
          "样品瓶": "实验台面",
          "圆底烧瓶": "实验台面",
          "未确认试剂": "背景试剂架",
          "其他仪器": "背景试剂架",
          "试剂瓶": "背景试剂架",
          "vessel": "背景试剂架",
          "measuring_cylinder": "实验台面"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_confuse_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_06.jpg",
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm",
              "value": {
                "name": "试剂瓶",
                "location": "画面上方背景台面"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": false,
                "label_text": "标签文字模糊不可辨",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.65
              }
            }
          ],
          "location": "画面上方背景台面",
          "uncertainty": "置信度 0.65 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_06.jpg"
        },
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
                "location": "画面上方背景台面白色瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": false,
                "label_text": "TOXIC / CORROSIVE",
                "ghs_visible": true,
                "ocr_complete": null,
                "confidence": 0.72
              }
            }
          ],
          "location": "画面上方背景台面白色瓶内",
          "uncertainty": "标签事实冲突",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
