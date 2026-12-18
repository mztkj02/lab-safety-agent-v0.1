# 安全分析报告：synth_food_or_drink_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:14:08
- 处理耗时：14442 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，uncertain 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面前景中央玻璃水槽内 / unknown
- 时间维度：单帧图像输入
- 证据：实验区（实验台面）内出现带吸管塑料杯饮品
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 2. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧边缘 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 预检查置信度不足，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：置信度 0.60 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧小型玻璃瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 12 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.90 | 画面右侧 | synth_food_or_drink_04.jpg | 透明材质的多孔试管架，用于固定多支试管 |
| conical_flask | 其他仪器 | 0.83 | 画面(36%,32%) | synth_food_or_drink_04.jpg | YOLO 检测到 conical_flask |
| 塑料杯 | 其他仪器 | 0.80 | 画面前景中央 | synth_food_or_drink_04.jpg | 透明塑料杯，内装乳白色液体和黑色颗粒，插有吸管，非标准实验器皿 |
| 玻璃水槽 | 其他仪器 | 0.70 | 画面前景下方 | synth_food_or_drink_04.jpg | 透明玻璃槽体，内有液体，塑料杯置于其中 |
| 通风橱 | 安全与应急 | 0.70 | 画面上方及背景 | synth_food_or_drink_04.jpg | 实验台上方有照明和排风罩结构，疑似通风橱内部 |
| 试管 | 玻璃与塑料器皿 | 0.95 | 画面右侧的试管架上 | synth_food_or_drink_04.jpg | 多支透明玻璃试管竖直排列在透明试管架中 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.95 | 画面中上部偏左的实验台上 | synth_food_or_drink_04.jpg | 透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线 |
| 样品瓶 | 玻璃与塑料器皿 | 0.75 | 画面左侧铁架台附近 | synth_food_or_drink_04.jpg | 多个小型透明玻璃瓶，带瓶盖，瓶身有标签但文字不清 |
| 玻璃导管 | 玻璃与塑料器皿 | 0.75 | 画面右下方 | synth_food_or_drink_04.jpg | 透明玻璃弯管，连接白色塑料接头 |
| 橡皮塞 | 玻璃与塑料器皿 | 0.60 | 画面右下方玻璃导管连接处 | synth_food_or_drink_04.jpg | 白色塑料/橡胶材质接头部件 |
| 铁架台 | 通用工具与耗材 | 0.85 | 画面左侧实验台上 | synth_food_or_drink_04.jpg | 金属底座和竖直金属杆组成的支架，带有夹持部件 |
| 铁夹 | 通用工具与耗材 | 0.80 | 画面左侧铁架台上 | synth_food_or_drink_04.jpg | 固定在铁架台金属杆上的夹持装置 |

### 未确认试剂容器

- 画面左侧小型玻璃瓶内：标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.57｜来源帧：synth_food_or_drink_04.jpg
- **Empty**｜置信度 0.28｜来源帧：synth_food_or_drink_04.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3091 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
- **风险分析 Agent**：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 1 个，不确定 2 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_food_or_drink_04.jpg",
      "facts": {
        "items": [
          {
            "name": "conical_flask",
            "category": "其他仪器",
            "confidence": 0.83,
            "location": "画面(36%,32%)",
            "evidence": "YOLO 检测到 conical_flask",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              222.9,
              212.1,
              433.2,
              613.2
            ],
            "id": "conical_flask",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              222.9,
              212.1,
              433.2,
              613.2
            ],
            "observation": "YOLO 检测到 conical_flask",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面中上部偏左的实验台上",
            "evidence": "透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线",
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
            "observation": "透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面右侧的试管架上",
            "evidence": "多支透明玻璃试管竖直排列在透明试管架中",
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
            "observation": "多支透明玻璃试管竖直排列在透明试管架中",
            "inference": ""
          },
          {
            "name": "试管架",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "画面右侧",
            "evidence": "透明材质的多孔试管架，用于固定多支试管",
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
            "observation": "透明材质的多孔试管架，用于固定多支试管",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面左侧实验台上",
            "evidence": "金属底座和竖直金属杆组成的支架，带有夹持部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "金属底座和竖直金属杆组成的支架，带有夹持部件",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.8,
            "location": "画面左侧铁架台上",
            "evidence": "固定在铁架台金属杆上的夹持装置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁夹",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "固定在铁架台金属杆上的夹持装置",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面左侧铁架台附近",
            "evidence": "多个小型透明玻璃瓶，带瓶盖，瓶身有标签但文字不清",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字模糊，无法确认瓶内试剂",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多个小型透明玻璃瓶，带瓶盖，瓶身有标签但文字不清",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.5,
            "location": "画面左侧小型玻璃瓶内",
            "evidence": "瓶身有标签但字符模糊不可辨",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "瓶身有标签但字符模糊不可辨",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.7,
            "location": "画面上方及背景",
            "evidence": "实验台上方有照明和排风罩结构，疑似通风橱内部",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅见局部结构，无法完全确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "实验台上方有照明和排风罩结构，疑似通风橱内部",
            "inference": ""
          },
          {
            "name": "带吸管塑料杯饮品",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面前景中央玻璃水槽内",
            "evidence": "透明塑料杯，内装乳白色液体和黑色颗粒，插有吸管，疑似奶茶类饮品",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "非实验室标准器皿，内容物不明；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料杯",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明塑料杯，内装乳白色液体和黑色颗粒，插有吸管，疑似奶茶类饮品",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "玻璃水槽",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "画面前景下方",
            "evidence": "透明玻璃槽体，内有液体，塑料杯置于其中",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃水槽",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "透明玻璃槽体，内有液体，塑料杯置于其中",
            "inference": ""
          },
          {
            "name": "玻璃导管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面右下方",
            "evidence": "透明玻璃弯管，连接白色塑料接头",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃导管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃弯管，连接白色塑料接头",
            "inference": ""
          },
          {
            "name": "橡皮塞",
            "category": "玻璃与塑料器皿",
            "confidence": 0.6,
            "location": "画面右下方玻璃导管连接处",
            "evidence": "白色塑料/橡胶材质接头部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "材质和具体用途不完全确定",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "橡皮塞",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色塑料/橡胶材质接头部件",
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
            "location": "画面左侧边缘",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": false,
            "goggles": null,
            "gloves": null,
            "coat": null,
            "confidence": 0.6,
            "activity": "other",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": true,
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
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "实验台面左侧铁架台附近",
            "confidence": 0.75
          }
        ],
        "zones": {
          "conical_flask": "实验台面",
          "锥形瓶": "实验台面",
          "试管": "实验台面",
          "试管架": "实验台面",
          "铁架台": "实验台面",
          "铁夹": "实验台面",
          "样品瓶": "实验台面",
          "未确认试剂": "实验台面",
          "通风橱": "通风橱",
          "塑料杯": "实验台面",
          "玻璃水槽": "实验台面",
          "玻璃导管": "实验台面",
          "橡皮塞": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_food_or_drink_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_food_or_drink_04.jpg",
      "findings": [
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "medium",
          "confidence": 0.9,
          "status": "confirmed",
          "evidence": "实验区（实验台面）内出现带吸管塑料杯饮品",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "带吸管塑料杯饮品",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面前景中央玻璃水槽内",
          "uncertainty": "",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_food_or_drink_04.jpg"
        },
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "PPE 预检查置信度不足，不能确认缺失",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": true,
                "body_visible": false,
                "goggles": null,
                "gloves": null,
                "coat": null
              }
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "other",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面左侧边缘",
          "uncertainty": "置信度 0.60 低于阈值",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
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
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左侧小型玻璃瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "vlm_unconfirmed",
              "value": {
                "label_status": "",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": null,
                "ocr_complete": null,
                "confidence": 0.5
              }
            }
          ],
          "location": "画面左侧小型玻璃瓶内",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
