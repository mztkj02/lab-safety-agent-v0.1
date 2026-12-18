# 安全分析报告：synth_ppe_missing_06

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_06.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:19:03
- 处理耗时：7884 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 2，uncertain 2
- 等级分布：medium 2，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面左侧，坐在实验台旁 / unknown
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
- 位置 / 来源帧：画面右侧，坐在实验台旁 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. food_or_drink
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部偏右，桌面上的大透明瓶前方 / unknown
- 时间维度：单帧图像输入
- 证据：食品饮料识别置信度不足
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 4. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部偏右，大透明瓶后方偏左 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 12 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 漏斗 | 其他仪器 | 0.80 | 画面右上方背景，桌面后方 | synth_ppe_missing_06.jpg | 桌面有一个红色锥形漏斗，宽口朝上、细管朝下。；背景中可见一个橙红色锥形漏斗状物，细管向下。 |
| 试管架 | 其他仪器 | 0.70 | 画面右侧中部，试管下方 | synth_ppe_missing_06.jpg | 可见支撑多支试管的架状结构，部分呈蓝色和白色。 |
| 其他仪器 | 其他仪器 | 0.55 | 画面中部偏右，桌面上的大透明瓶前方 | synth_ppe_missing_06.jpg | 可见一个小型金属杯状容器，开口朝上，位于透明瓶前方。 |
| 试管 | 玻璃与塑料器皿 | 0.82 | 画面右侧中部，桌面上的试管架内 | synth_ppe_missing_06.jpg | 多支细长透明玻璃管竖直排列在架中，管口朝上，外观符合试管。 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.78 | 画面中部偏右，桌面后方 | synth_ppe_missing_06.jpg | 可见透明玻璃容器，具有较宽底部和向上收窄的长颈，外观符合锥形瓶。 |
| 移液管 | 玻璃与塑料器皿 | 0.72 | 画面中部偏左，左侧人物手中 | synth_ppe_missing_06.jpg | 左侧人物手持一根细长透明玻璃管，末端较细，外观符合移液管或玻璃滴管。 |
| 烧杯 | 玻璃与塑料器皿 | 0.58 | 画面中部偏右，桌面上的大透明瓶前方 | synth_ppe_missing_06.jpg | 可见一个透明玻璃容器，开口朝上，位于大透明瓶与红色漏斗之间。 |
| 样品瓶 | 玻璃与塑料器皿 | 0.55 | 画面中部偏右，桌面上的大透明瓶前方 | synth_ppe_missing_06.jpg | 桌面上有一个小型透明玻璃瓶，瓶口较窄，位于大透明瓶与红色漏斗之间。 |

### 未确认试剂容器

- 画面中部偏右，大透明瓶后方偏左：标签不清且被遮挡，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（3630 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 2 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
            "uncertainty": "仅凭外观无法区分移液管与普通玻璃滴管。",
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
            "confidence": 0.55,
            "location": "画面中部偏右，桌面上的大透明瓶前方",
            "evidence": "桌面上有一个小型透明玻璃瓶，瓶口较窄，位于大透明瓶与红色漏斗之间。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶体较小且部分被遮挡，无法确认具体用途。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "桌面上有一个小型透明玻璃瓶，瓶口较窄，位于大透明瓶与红色漏斗之间。",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.78,
            "location": "画面中部偏右，桌面后方",
            "evidence": "可见透明玻璃容器，具有较宽底部和向上收窄的长颈，外观符合锥形瓶。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶身部分被前方物品遮挡，底部形状不完全清晰。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "锥形瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "可见透明玻璃容器，具有较宽底部和向上收窄的长颈，外观符合锥形瓶。",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.82,
            "location": "画面右侧中部，桌面上的试管架内",
            "evidence": "多支细长透明玻璃管竖直排列在架中，管口朝上，外观符合试管。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分试管被前方物品遮挡，数量无法准确确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多支细长透明玻璃管竖直排列在架中，管口朝上，外观符合试管。",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "画面右侧中部，试管下方",
            "evidence": "可见支撑多支试管的架状结构，部分呈蓝色和白色。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "架体被试管和前景物品遮挡，结构细节不完整。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见支撑多支试管的架状结构，部分呈蓝色和白色。",
            "inference": ""
          },
          {
            "name": "漏斗",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面右上方背景，桌面后方",
            "evidence": "桌面有一个红色锥形漏斗，宽口朝上、细管朝下。；背景中可见一个橙红色锥形漏斗状物，细管向下。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远且部分被遮挡，无法确认是否为实验用漏斗。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "漏斗",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "桌面有一个红色锥形漏斗，宽口朝上、细管朝下。；背景中可见一个橙红色锥形漏斗状物，细管向下。",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.58,
            "location": "画面中部偏右，桌面上的大透明瓶前方",
            "evidence": "可见一个透明玻璃容器，开口朝上，位于大透明瓶与红色漏斗之间。",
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
            "observation": "可见一个透明玻璃容器，开口朝上，位于大透明瓶与红色漏斗之间。",
            "inference": ""
          },
          {
            "name": "金属杯状容器",
            "category": "食品饮料",
            "confidence": 0.55,
            "location": "画面中部偏右，桌面上的大透明瓶前方",
            "evidence": "可见一个小型金属杯状容器，开口朝上，位于透明瓶前方；无法确认内容物。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认其具体名称和用途。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "可见一个小型金属杯状容器，开口朝上，位于透明瓶前方；无法确认内容物。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.35,
            "location": "画面中部偏右，大透明瓶后方偏左",
            "evidence": "大透明塑料瓶带蓝色瓶盖，瓶身有蓝白色标签，但标签文字无法清晰辨认。；可见一个橙红色小瓶，瓶身标签无法辨认。；可见一个白色瓶状容器，标签无法辨认。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清且被遮挡，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "大透明塑料瓶带蓝色瓶盖，瓶身有蓝白色标签，但标签文字无法清晰辨认。；可见一个橙红色小瓶，瓶身标签无法辨认。；可见一个白色瓶状容器，标签无法辨认。",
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
            "location": "画面左侧，坐在实验台旁",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.9,
            "activity": "observing",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "画面右侧，坐在实验台旁",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": false,
            "confidence": 0.88,
            "activity": "discussion",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": true,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台面",
            "confidence": 0.55
          }
        ],
        "zones": {
          "移液管": "实验台",
          "样品瓶": "实验台",
          "锥形瓶": "实验台",
          "试管": "实验台",
          "试管架": "实验台",
          "漏斗": "实验台",
          "烧杯": "实验台",
          "其他仪器": "实验台",
          "未确认试剂": "实验台"
        },
        "scene_zone": "实验台",
        "source_image": "synth_ppe_missing_06.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_06.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "食品饮料识别置信度不足",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "vlm",
              "value": {
                "name": "金属杯状容器",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台"
            }
          ],
          "location": "画面中部偏右，桌面上的大透明瓶前方",
          "uncertainty": "置信度 0.55 低于阈值",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_06.jpg"
        },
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
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "discussion",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面右侧，坐在实验台旁",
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
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "observing",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面左侧，坐在实验台旁",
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面中部偏右，大透明瓶后方偏左"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.55
              }
            }
          ],
          "location": "画面中部偏右，大透明瓶后方偏左",
          "uncertainty": "置信度 0.55 低于阈值",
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
