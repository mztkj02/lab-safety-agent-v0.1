# 安全分析报告：synth_food_or_drink_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_food_or_drink_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:40
- 处理耗时：16735 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：6（其中高风险 0）
- 状态分布：confirmed 1，uncertain 5
- 等级分布：medium 1，uncertain 5
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.78
- 位置 / 来源帧：画面左侧中部，样品瓶后方 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：护目镜、实验服；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面前景中央，疑似水浴装置上方 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：热源是否正在工作未知；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. food_or_drink
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面前景中央，塑料杯内 / unknown
- 时间维度：单帧图像输入
- 证据：已看到食品饮料，但无法确认其位于实验区
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：缺少可靠区域事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 4. food_or_drink
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面前景中央，疑似水浴装置上方 / unknown
- 时间维度：单帧图像输入
- 证据：已看到食品饮料，但无法确认其位于实验区
- 建议：将食品饮料移出实验区，清洁台面后再继续实验。
- 不确定性：缺少可靠区域事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FOOD-LAB-001']；案例 ['case_1792743295682', 'case_1792743650783']
- 规则 ID：RR-FOOD-LAB-001

### 5. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左上角边缘 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人可见，但部分 PPE 无法辨认
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：未知项：护目镜、手套、实验服；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 6. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中上部，锥形瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.62 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 11 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试管架 | 其他仪器 | 0.95 | 画面右侧，实验台面上 | synth_food_or_drink_04.jpg | 透明塑料或玻璃材质的多孔试管架，用于固定多支试管 |
| 吸管 | 其他仪器 | 0.90 | 画面前景中央，塑料杯内 | synth_food_or_drink_04.jpg | 粗塑料吸管插入塑料杯中 |
| 塑料杯 | 其他仪器 | 0.90 | 画面前景中央 | synth_food_or_drink_04.jpg | 透明一次性塑料杯，内装乳白色液体和黑色颗粒，插有粗吸管 |
| conical_flask | 其他仪器 | 0.83 | 画面(36%,32%) | synth_food_or_drink_04.jpg | YOLO 检测到 conical_flask |
| 水浴锅 | 加热与温控 | 0.75 | 画面中下部，实验台面上 | synth_food_or_drink_04.jpg | 透明玻璃槽体，内部有液体，槽体侧面连接透明软管和阀门，疑似水浴装置 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.98 | 画面中上部偏左，实验台面上 | synth_food_or_drink_04.jpg | 透明玻璃锥形瓶，瓶内装有透明液体，瓶身可见刻度线 |
| 试管 | 玻璃与塑料器皿 | 0.97 | 画面右侧，试管架内 | synth_food_or_drink_04.jpg | 多支透明玻璃试管竖直排列在透明试管架中 |
| 样品瓶 | 玻璃与塑料器皿 | 0.85 | 画面左侧中部，金属支架上 | synth_food_or_drink_04.jpg | 多个小型透明玻璃瓶，带瓶盖，放置在金属支架上 |
| 铁架台 | 通用工具与耗材 | 0.90 | 画面左侧中部 | synth_food_or_drink_04.jpg | 金属底座和竖直金属杆组成的支架，用于固定实验装置 |
| 铁夹 | 通用工具与耗材 | 0.85 | 画面左侧中部，铁架台上 | synth_food_or_drink_04.jpg | 金属夹固定在铁架台竖杆上，用于夹持玻璃器皿 |

### 未确认试剂容器

- 画面中上部，锥形瓶内：无标签，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（11344 ms）：一次 VLM 获取结构化事实，规则候选 6 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：样品瓶标签文字模糊，需放大确认是否存在可读标签或 GHS 标识。）
- **风险分析 Agent**（2 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 1 个，不确定 5 个，驳回误报 0 个，无意见分歧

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
            "confidence": 0.98,
            "location": "画面中上部偏左，实验台面上",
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
            "confidence": 0.97,
            "location": "画面右侧，试管架内",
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
            "confidence": 0.95,
            "location": "画面右侧，实验台面上",
            "evidence": "透明塑料或玻璃材质的多孔试管架，用于固定多支试管",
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
            "observation": "透明塑料或玻璃材质的多孔试管架，用于固定多支试管",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面左侧中部，金属支架上",
            "evidence": "多个小型透明玻璃瓶，带瓶盖，放置在金属支架上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶身标签文字模糊，无法确认内容",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多个小型透明玻璃瓶，带瓶盖，放置在金属支架上",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面左侧中部",
            "evidence": "金属底座和竖直金属杆组成的支架，用于固定实验装置",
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
            "observation": "金属底座和竖直金属杆组成的支架，用于固定实验装置",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面左侧中部，铁架台上",
            "evidence": "金属夹固定在铁架台竖杆上，用于夹持玻璃器皿",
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
            "observation": "金属夹固定在铁架台竖杆上，用于夹持玻璃器皿",
            "inference": ""
          },
          {
            "name": "水浴锅",
            "category": "加热与温控",
            "confidence": 0.75,
            "location": "画面中下部，实验台面上",
            "evidence": "透明玻璃槽体，内部有液体，槽体侧面连接透明软管和阀门，疑似水浴装置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "槽体结构部分被前景塑料杯遮挡，无法完全确认其功能",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "水浴锅",
            "class_id": "",
            "kind": "加热与温控",
            "bbox": [],
            "observation": "透明玻璃槽体，内部有液体，槽体侧面连接透明软管和阀门，疑似水浴装置",
            "inference": ""
          },
          {
            "name": "塑料杯",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面前景中央，疑似水浴装置上方",
            "evidence": "透明一次性塑料杯，内装乳白色液体和黑色颗粒，插有粗吸管，外观为饮品容器",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "非标准实验室器皿，可能为个人饮品容器；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料杯",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "透明一次性塑料杯，内装乳白色液体和黑色颗粒，插有粗吸管，外观为饮品容器",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "吸管",
            "category": "食品饮料",
            "confidence": 0.9,
            "location": "画面前景中央，塑料杯内",
            "evidence": "粗塑料吸管插入装有乳白色液体和黑色颗粒的塑料杯中",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "吸管",
            "class_id": "",
            "kind": "drink",
            "bbox": [],
            "observation": "粗塑料吸管插入装有乳白色液体和黑色颗粒的塑料杯中",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "plastic",
            "near_heat": false,
            "touching": true
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面中上部，锥形瓶内",
            "evidence": "样品瓶内可见少量液体或固体，但标签文字模糊不可读；锥形瓶内装有透明液体，无清晰标签",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "样品瓶内可见少量液体或固体，但标签文字模糊不可读；锥形瓶内装有透明液体，无清晰标签",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "塑料杯",
            "right_id": "水浴锅",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.86
          },
          {
            "left_id": "塑料杯",
            "right_id": "锥形瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.72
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
            "location": "画面左上角边缘",
            "visible": true,
            "face_visible": false,
            "hands_visible": false,
            "body_visible": false,
            "goggles": null,
            "gloves": null,
            "coat": null,
            "confidence": 0.82,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "画面左侧中部，样品瓶后方",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": false,
            "goggles": null,
            "gloves": false,
            "coat": null,
            "confidence": 0.78,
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
            "placement": "锥形瓶内及样品瓶中",
            "confidence": 0.62
          },
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "金属支架上",
            "confidence": 0.68
          }
        ],
        "zones": {
          "塑料杯": "实验台面",
          "吸管": "实验台面",
          "锥形瓶": "实验台面",
          "试管": "实验台面",
          "试管架": "实验台面",
          "样品瓶": "实验台面",
          "铁架台": "实验台面",
          "铁夹": "实验台面",
          "水浴锅": "实验台面",
          "未确认试剂": "实验台面"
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
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "具备热源与候选物品的关系线索，但关键事实不足",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "水浴锅",
                "active": null
              }
            },
            {
              "fact": "候选易燃物",
              "source": "visual",
              "value": {
                "name": "塑料杯",
                "kind": "drink"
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
              "source": "visual",
              "value": {
                "name": "塑料杯",
                "hazard_class": "unknown",
                "source": "visual",
                "verified": false
              }
            }
          ],
          "location": "画面前景中央，疑似水浴装置上方",
          "uncertainty": "热源是否正在工作未知；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "已看到食品饮料，但无法确认其位于实验区",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "吸管",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面前景中央，塑料杯内",
          "uncertainty": "缺少可靠区域事实",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        },
        {
          "risk_type": "food_or_drink",
          "rule_id": "RR-FOOD-LAB-001",
          "matched_rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "已看到食品饮料，但无法确认其位于实验区",
          "evidence_chain": [
            {
              "fact": "食品或饮料",
              "source": "visual",
              "value": {
                "name": "塑料杯",
                "kind": "drink"
              }
            },
            {
              "fact": "所在区域",
              "source": "structured_fact",
              "value": "实验台面"
            }
          ],
          "location": "画面前景中央，疑似水浴装置上方",
          "uncertainty": "缺少可靠区域事实",
          "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
          "rule_ids": [
            "RR-FOOD-LAB-001"
          ],
          "needs_human_review": true,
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
          "evidence": "第 1 人可见，但部分 PPE 无法辨认",
          "evidence_chain": [
            {
              "fact": "逐人 PPE 预检查",
              "source": "ppe_precheck",
              "value": {
                "source": "ppe_precheck",
                "check_type": "ppe",
                "visible": true,
                "face_visible": false,
                "hands_visible": false,
                "body_visible": false,
                "goggles": null,
                "gloves": null,
                "coat": null
              }
            }
          ],
          "location": "画面左上角边缘",
          "uncertainty": "未知项：护目镜、手套、实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_food_or_drink_04.jpg"
        },
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.78,
          "status": "confirmed",
          "evidence": "第 2 人清晰可见，未戴手套",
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
                "gloves": false,
                "coat": null
              }
            }
          ],
          "location": "画面左侧中部，样品瓶后方",
          "uncertainty": "其余 PPE 项看不清：护目镜、实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面中上部，锥形瓶内"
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
                "confidence": 0.62
              }
            }
          ],
          "location": "画面中上部，锥形瓶内",
          "uncertainty": "置信度 0.62 低于阈值",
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
