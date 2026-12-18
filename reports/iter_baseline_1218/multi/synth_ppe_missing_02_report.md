# 安全分析报告：synth_ppe_missing_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:52
- 处理耗时：18629 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 2，rejected 1，uncertain 1
- 等级分布：medium 2，uncertain 2
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中央，通风橱前 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面左侧前景 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴护目镜、手套、实验服
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：背景蓝色试剂柜内 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题；容器开闭预检查置信度不足
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.60 低于阈值；置信度不足；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001', 'RR-REAGENT-OPEN-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 17 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| powder_funnel | 其他仪器 | 0.40 | 画面(71%,75%) | synth_ppe_missing_02.jpg | YOLO 检测到 powder_funnel |
| 磁力搅拌加热板 | 加热与温控 | 0.95 | 画面下方中央偏右的实验台面上 | synth_ppe_missing_02.jpg | 白色方形底座，顶部圆形加热盘发出蓝光，前面板有旋钮和开关 |
| 通风橱 | 安全与应急 | 0.98 | 画面右侧，占据右半部 | synth_ppe_missing_02.jpg | 大型白色通风橱，带透明视窗、内部照明、排风栅格和操作台面 |
| 灭火器 | 安全与应急 | 0.85 | 画面中央背景，试剂柜左侧墙面 | synth_ppe_missing_02.jpg | 红色圆柱形灭火器，挂在墙上 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.95 | 通风橱内右侧靠后位置 | synth_ppe_missing_02.jpg | 透明锥形玻璃瓶，内装红色液体，瓶颈细长；透明锥形玻璃瓶，内装红色液体；透明锥形玻璃瓶，内装浅色或无色液体 |
| 烧杯 | 玻璃与塑料器皿 | 0.90 | 通风橱内右侧台面 | synth_ppe_missing_02.jpg | 透明圆柱形玻璃烧杯，带刻度；透明圆柱形玻璃烧杯 |
| 容量瓶 | 玻璃与塑料器皿 | 0.85 | 画面下方中央偏右，锥形瓶旁 | synth_ppe_missing_02.jpg | 透明细长颈玻璃瓶，带磨口塞，瓶身呈梨形 |
| 量筒 | 玻璃与塑料器皿 | 0.80 | 通风橱内右侧靠后位置 | synth_ppe_missing_02.jpg | 透明细长圆柱形玻璃量器，带刻度 |
| 移液管 | 玻璃与塑料器皿 | 0.75 | 画面中央，女子手中 | synth_ppe_missing_02.jpg | 女子手持细长玻璃管状移液器，正在操作 |
| 试剂柜 | 通用工具与耗材 | 0.90 | 画面中央背景，通风橱左侧 | synth_ppe_missing_02.jpg | 蓝色双门柜，内部多层放置多种试剂瓶 |
| 铁架台 | 通用工具与耗材 | 0.85 | 通风橱内右侧 | synth_ppe_missing_02.jpg | 金属支架，带铁夹和铁圈，用于固定玻璃器皿 |
| 铁夹 | 通用工具与耗材 | 0.80 | 通风橱内右侧铁架台上 | synth_ppe_missing_02.jpg | 金属夹持装置，固定在铁架台上 |

### 未确认试剂容器

- 背景蓝色试剂柜内：距离远、标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.41｜来源帧：synth_ppe_missing_02.jpg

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
- **场景感知 Agent**（9142 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 2 个，不确定 1 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "synth_ppe_missing_02.jpg",
      "facts": {
        "items": [
          {
            "name": "powder_funnel",
            "category": "其他仪器",
            "confidence": 0.403,
            "location": "画面(71%,75%)",
            "evidence": "YOLO 检测到 powder_funnel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              597.7,
              849.2,
              687.9,
              1065.4
            ],
            "id": "powder_funnel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              597.7,
              849.2,
              687.9,
              1065.4
            ],
            "observation": "YOLO 检测到 powder_funnel",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.98,
            "location": "画面右侧，占据右半部",
            "evidence": "大型白色通风橱，带透明视窗、内部照明、排风栅格和操作台面",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "大型白色通风橱，带透明视窗、内部照明、排风栅格和操作台面",
            "inference": ""
          },
          {
            "name": "磁力搅拌加热板",
            "category": "加热与温控",
            "confidence": 0.95,
            "location": "画面下方中央偏右的实验台面上",
            "evidence": "白色方形底座，顶部圆形加热盘发出蓝光，前面板有旋钮和开关",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "磁力搅拌加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "白色方形底座，顶部圆形加热盘发出蓝光，前面板有旋钮和开关",
            "inference": "",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "通风橱内右侧靠后位置",
            "evidence": "透明锥形玻璃瓶，内装红色液体，瓶颈细长；透明锥形玻璃瓶，内装红色液体；透明锥形玻璃瓶，内装浅色或无色液体",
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
            "observation": "透明锥形玻璃瓶，内装红色液体，瓶颈细长；透明锥形玻璃瓶，内装红色液体；透明锥形玻璃瓶，内装浅色或无色液体",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "通风橱内右侧台面",
            "evidence": "透明圆柱形玻璃烧杯，带刻度；透明圆柱形玻璃烧杯",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明圆柱形玻璃烧杯，带刻度；透明圆柱形玻璃烧杯",
            "inference": ""
          },
          {
            "name": "容量瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面下方中央偏右，锥形瓶旁",
            "evidence": "透明细长颈玻璃瓶，带磨口塞，瓶身呈梨形",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "容量瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明细长颈玻璃瓶，带磨口塞，瓶身呈梨形",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.8,
            "location": "通风橱内右侧靠后位置",
            "evidence": "透明细长圆柱形玻璃量器，带刻度",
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
            "observation": "透明细长圆柱形玻璃量器，带刻度",
            "inference": ""
          },
          {
            "name": "移液管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面中央，女子手中",
            "evidence": "女子手持细长玻璃管状移液器，正在操作",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "移液管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "女子手持细长玻璃管状移液器，正在操作",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "通风橱内右侧",
            "evidence": "金属支架，带铁夹和铁圈，用于固定玻璃器皿",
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
            "observation": "金属支架，带铁夹和铁圈，用于固定玻璃器皿",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.8,
            "location": "通风橱内右侧铁架台上",
            "evidence": "金属夹持装置，固定在铁架台上",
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
            "observation": "金属夹持装置，固定在铁架台上",
            "inference": ""
          },
          {
            "name": "试剂柜",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面中央背景，通风橱左侧",
            "evidence": "蓝色双门柜，内部多层放置多种试剂瓶",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂柜",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "蓝色双门柜，内部多层放置多种试剂瓶",
            "inference": ""
          },
          {
            "name": "灭火器",
            "category": "安全与应急",
            "confidence": 0.85,
            "location": "画面中央背景，试剂柜左侧墙面",
            "evidence": "红色圆柱形灭火器，挂在墙上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "灭火器",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "红色圆柱形灭火器，挂在墙上",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.5,
            "location": "背景蓝色试剂柜内",
            "evidence": "锥形瓶内红色液体，无清晰标签；锥形瓶内红色液体，无清晰标签；柜内多个试剂瓶，标签文字模糊不可辨",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离远、标签不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "锥形瓶内红色液体，无清晰标签；锥形瓶内红色液体，无清晰标签；柜内多个试剂瓶，标签文字模糊不可辨",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "磁力搅拌加热板",
            "right_id": "锥形瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
          },
          {
            "left_id": "磁力搅拌加热板",
            "right_id": "容量瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
          },
          {
            "left_id": "磁力搅拌加热板",
            "right_id": "未确认试剂",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.6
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面左侧前景",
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
            "person_id": "person_2",
            "location": "画面中央，通风橱前",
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
          }
        ],
        "reagent_checks": [
          {
            "item_id": "锥形瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": false,
            "placement": "通风橱内右侧靠后位置",
            "confidence": 0.8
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
            "placement": "通风橱内右侧台面",
            "confidence": 0.8
          },
          {
            "item_id": "容量瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "画面下方中央偏右，锥形瓶旁",
            "confidence": 0.8
          },
          {
            "item_id": "量筒",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "通风橱内右侧靠后位置",
            "confidence": 0.75
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": false,
            "placement": "背景蓝色试剂柜内",
            "confidence": 0.6
          }
        ],
        "zones": {
          "通风橱": "fume_hood",
          "磁力搅拌加热板": "bench",
          "锥形瓶": "fume_hood",
          "烧杯": "fume_hood",
          "容量瓶": "bench",
          "量筒": "fume_hood",
          "移液管": "bench",
          "铁架台": "fume_hood",
          "铁夹": "fume_hood",
          "试剂柜": "storage",
          "灭火器": "wall",
          "未确认试剂": "storage"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_ppe_missing_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_02.jpg",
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
          "evidence": "热源与候选易燃物明确不在同一台面",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "磁力搅拌加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "kind": "试剂"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": true,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "hazard_class": "",
                "source": "vlm_unconfirmed",
                "verified": false
              }
            }
          ],
          "location": "背景蓝色试剂柜内",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_02.jpg"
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
          "location": "画面中央，通风橱前",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_02.jpg"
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
          "location": "画面左侧前景",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_02.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签预检查置信度不足，不能确认标签问题；容器开闭预检查置信度不足",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "背景蓝色试剂柜内"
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
                "confidence": 0.6
              }
            },
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "未确认试剂",
                "open": false,
                "sealed": false,
                "confidence": 0.6
              }
            },
            {
              "fact": "危害类别",
              "source": "vlm_unconfirmed",
              "value": {
                "hazard_class": "",
                "verified": false
              }
            }
          ],
          "location": "背景蓝色试剂柜内",
          "uncertainty": "置信度 0.60 低于阈值；置信度不足",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_02.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
