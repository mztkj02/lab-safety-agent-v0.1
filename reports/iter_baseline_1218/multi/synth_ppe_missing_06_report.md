# 安全分析报告：synth_ppe_missing_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:39:03
- 处理耗时：15496 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 2，uncertain 1
- 等级分布：medium 2，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面左侧，坐姿，手持细长透明玻璃管 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.88
- 位置 / 来源帧：画面右侧，坐姿，侧身面向左侧人物 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部偏右，桌面中央透明塑料瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态为无法辨认，但同时存在可读标签文本
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：标签事实冲突；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 12 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.80 | 画面右侧，桌面后方 | synth_ppe_missing_06.jpg | 右侧桌面后方有蓝色支架，支架上插放多支试管，外观为试管架。 |
| 漏斗 | 其他仪器 | 0.76 | 画面右侧，桌面后方 | synth_ppe_missing_06.jpg | 右侧桌面后方可见一个橙红色漏斗状容器，位于试管架附近。 |
| 其他仪器 | 其他仪器 | 0.62 | 画面中部偏右，桌面后方 | synth_ppe_missing_06.jpg | 透明塑料瓶前方有一个小型金属圆筒状容器，开口朝上，外观类似金属杯或小型容器。；金属圆筒右侧有一个红色塑料漏斗状或锥形罩状物，底部较宽，顶部较窄。；透明塑料瓶后方可见一个白色不透明瓶状容器，部分被遮挡。；白色瓶状容器前方可见一个橙红色小瓶或容器，部分被遮挡。 |
| 试管 | 玻璃与塑料器皿 | 0.82 | 画面右侧，桌面后方试管架内 | synth_ppe_missing_06.jpg | 右侧桌面后方有试管架，架上竖直放置多支透明玻璃试管。 |
| 样品瓶 | 玻璃与塑料器皿 | 0.78 | 画面中部偏右，桌面中央 | synth_ppe_missing_06.jpg | 桌面中央有一个透明塑料瓶，蓝色螺旋盖，瓶身贴有蓝白色标签，瓶内为透明液体。 |
| 移液管 | 玻璃与塑料器皿 | 0.72 | 画面中部偏左，左侧人物手中 | synth_ppe_missing_06.jpg | 左侧人物手持一根细长透明玻璃管，末端较细，外观符合移液管或玻璃滴管。 |
| 容量瓶 | 玻璃与塑料器皿 | 0.68 | 画面中部偏右，桌面后方 | synth_ppe_missing_06.jpg | 透明塑料瓶后方可见一个细长颈、下部膨大的透明玻璃容器，外观类似容量瓶。 |
| 烧杯 | 玻璃与塑料器皿 | 0.55 | 画面中部偏右，桌面中央偏后 | synth_ppe_missing_06.jpg | 透明塑料瓶后方及右侧可见透明玻璃容器，部分呈杯状，可能为烧杯。 |

### 未确认试剂容器

- 画面中部偏右，桌面中央透明塑料瓶内：标签不清，不能根据容器或液体外观判断试剂名称。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.54｜来源帧：synth_ppe_missing_06.jpg
- **Homo**｜置信度 0.26｜来源帧：synth_ppe_missing_06.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（5176 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 2 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_ppe_missing_06.jpg",
      "facts": {
        "items": [
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.72,
            "location": "画面中部偏左，左侧人物手中",
            "evidence": "左侧人物手持一根细长透明玻璃管，末端较细，外观符合移液管或玻璃滴管。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅见细长玻璃管，无法确认具体规格及是否为移液管。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "左侧人物手持一根细长透明玻璃管，末端较细，外观符合移液管或玻璃滴管。",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.78,
            "location": "画面中部偏右，桌面中央",
            "evidence": "桌面中央有一个透明塑料瓶，蓝色螺旋盖，瓶身贴有蓝白色标签，瓶内为透明液体。",
            "source": "vlm",
            "label_text": "标签可见但文字无法辨认",
            "inventory_id": "",
            "uncertainty": "瓶身标签文字不清，无法确认瓶内物质；容器可辨认为样品瓶或试剂瓶。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "桌面中央有一个透明塑料瓶，蓝色螺旋盖，瓶身贴有蓝白色标签，瓶内为透明液体。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.35,
            "location": "画面中部偏右，桌面中央透明塑料瓶内",
            "evidence": "透明塑料瓶内装有透明液体，瓶身有蓝白色标签，但标签文字无法清晰辨认。",
            "source": "vlm_unconfirmed",
            "label_text": "无法辨认",
            "inventory_id": "",
            "uncertainty": "标签不清，不能根据容器或液体外观判断试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "透明塑料瓶内装有透明液体，瓶身有蓝白色标签，但标签文字无法清晰辨认。",
            "inference": ""
          },
          {
            "name": "容量瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.68,
            "location": "画面中部偏右，桌面后方",
            "evidence": "透明塑料瓶后方可见一个细长颈、下部膨大的透明玻璃容器，外观类似容量瓶。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器部分被前方塑料瓶遮挡，无法确认刻度及具体类型。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "容量瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明塑料瓶后方可见一个细长颈、下部膨大的透明玻璃容器，外观类似容量瓶。",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.82,
            "location": "画面右侧，桌面后方试管架内",
            "evidence": "右侧桌面后方有试管架，架上竖直放置多支透明玻璃试管。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分试管被遮挡，无法准确计数。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "右侧桌面后方有试管架，架上竖直放置多支透明玻璃试管。",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面右侧，桌面后方",
            "evidence": "右侧桌面后方有蓝色支架，支架上插放多支试管，外观为试管架。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被试管和人物遮挡。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "右侧桌面后方有蓝色支架，支架上插放多支试管，外观为试管架。",
            "inference": ""
          },
          {
            "name": "漏斗",
            "category": "其他仪器",
            "confidence": 0.76,
            "location": "画面右侧，桌面后方",
            "evidence": "右侧桌面后方可见一个橙红色漏斗状容器，位于试管架附近。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "漏斗部分被遮挡，无法确认材质和具体类型。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "漏斗",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "右侧桌面后方可见一个橙红色漏斗状容器，位于试管架附近。",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.55,
            "location": "画面中部偏右，桌面中央偏后",
            "evidence": "透明塑料瓶后方及右侧可见透明玻璃容器，部分呈杯状，可能为烧杯。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器被前方物品遮挡，无法确认是否为烧杯。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明塑料瓶后方及右侧可见透明玻璃容器，部分呈杯状，可能为烧杯。",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.62,
            "location": "画面中部偏右，桌面后方",
            "evidence": "透明塑料瓶前方有一个小型金属圆筒状容器，开口朝上，外观类似金属杯或小型容器。；金属圆筒右侧有一个红色塑料漏斗状或锥形罩状物，底部较宽，顶部较窄。；透明塑料瓶后方可见一个白色不透明瓶状容器，部分被遮挡。；白色瓶状容器前方可见一个橙红色小瓶或容器，部分被遮挡。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认容器类型及内容物。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明塑料瓶前方有一个小型金属圆筒状容器，开口朝上，外观类似金属杯或小型容器。；金属圆筒右侧有一个红色塑料漏斗状或锥形罩状物，底部较宽，顶部较窄。；透明塑料瓶后方可见一个白色不透明瓶状容器，部分被遮挡。；白色瓶状容器前方可见一个橙红色小瓶或容器，部分被遮挡。",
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
            "person_id": "person_left",
            "location": "画面左侧，坐姿，手持细长透明玻璃管",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.9,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_right",
            "location": "画面右侧，坐姿，侧身面向左侧人物",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.88,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "标签可见但文字无法辨认",
            "open": false,
            "sealed": true,
            "placement": "桌面中央，直立放置",
            "confidence": 0.82
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "无法辨认",
            "open": false,
            "sealed": true,
            "placement": "桌面中央透明塑料瓶内",
            "confidence": 0.8
          }
        ],
        "zones": {
          "移液管": "workbench",
          "样品瓶": "workbench",
          "未确认试剂": "workbench",
          "容量瓶": "workbench",
          "试管": "workbench",
          "试管架": "workbench",
          "漏斗": "workbench",
          "烧杯": "workbench",
          "其他仪器": "workbench"
        },
        "scene_zone": "workbench",
        "source_image": "synth_ppe_missing_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_06.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.88,
          "status": "confirmed",
          "evidence": "第 2 人清晰可见，未戴护目镜、手套、实验服",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": true,
                "hands_visible": true,
                "body_visible": true,
                "goggles": false,
                "gloves": false,
                "coat": false
              }
            }
          ],
          "location": "画面右侧，坐姿，侧身面向左侧人物",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_06.jpg"
        },
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴护目镜、手套、实验服",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": true,
                "hands_visible": true,
                "body_visible": true,
                "goggles": false,
                "gloves": false,
                "coat": false
              }
            }
          ],
          "location": "画面左侧，坐姿，手持细长透明玻璃管",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_06.jpg"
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
                "location": "画面中部偏右，桌面中央透明塑料瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_text": "无法辨认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.8
              }
            }
          ],
          "location": "画面中部偏右，桌面中央透明塑料瓶内",
          "uncertainty": "标签事实冲突",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_06.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
