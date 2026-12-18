# 安全分析报告：synth_ppe_missing_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 02:02:44
- 处理耗时：13739 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：confirmed 1，uncertain 2
- 等级分布：medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.98
- 位置 / 来源帧：画面中央 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴护目镜、手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右上方实验台 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧实验台小瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.60 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 14 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 试剂瓶 | 其他仪器 | 0.85 | 画面右上方实验台 | synth_ppe_missing_04.jpg | 多个透明玻璃瓶，带白色或蓝色瓶盖，部分有标签 |
| volumetric_pipette | 其他仪器 | 0.28 | 画面(49%,50%) | synth_ppe_missing_04.jpg | YOLO 检测到 volumetric_pipette |
| 烧杯 | 玻璃与塑料器皿 | 0.98 | 画面中央人物双手持握 | synth_ppe_missing_04.jpg | 透明玻璃烧杯，杯口有倾倒嘴，内盛黄色液体并插入玻璃棒 |
| 玻璃导管 | 玻璃与塑料器皿 | 0.90 | 画面中央烧杯内并向下延伸 | synth_ppe_missing_04.jpg | 透明玻璃棒/导管插入烧杯中，向下延伸至画面底部 |
| 冷凝管 | 玻璃与塑料器皿 | 0.85 | 画面左侧实验台面 | synth_ppe_missing_04.jpg | 横放的透明玻璃管状器皿，带侧支接口，疑似冷凝管 |
| 锥形瓶 | 玻璃与塑料器皿 | 0.80 | 画面左上方实验台 | synth_ppe_missing_04.jpg | 透明玻璃锥形瓶，位于左侧台面 |
| 试管 | 玻璃与塑料器皿 | 0.75 | 画面左侧实验台 | synth_ppe_missing_04.jpg | 细长透明玻璃管，竖直放置 |
| 样品瓶 | 玻璃与塑料器皿 | 0.70 | 画面左上方实验台 | synth_ppe_missing_04.jpg | 带蓝色盖的透明小瓶 |
| 洗瓶 | 玻璃与塑料器皿 | 0.65 | 画面右上方实验台 | synth_ppe_missing_04.jpg | 白色塑料瓶带弯管喷嘴 |
| 实验服 | 通用工具与耗材 | 0.99 | 画面中央人物身上 | synth_ppe_missing_04.jpg | 白色长袖实验服 |
| 护目镜 | 通用工具与耗材 | 0.98 | 人物颈部/胸前 | synth_ppe_missing_04.jpg | 透明防护眼镜挂在实验服领口，带橙色镜腿 |
| 铁架台 | 通用工具与耗材 | 0.75 | 画面左上方实验台 | synth_ppe_missing_04.jpg | 金属支架结构，用于固定玻璃器皿 |
| 擦镜纸 | 通用工具与耗材 | 0.60 | 画面右上方实验台 | synth_ppe_missing_04.jpg | 白色卷状纸卷 |

### 未确认试剂容器

- 画面左侧实验台小瓶内：标签不可辨认，不能根据颜色猜测；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.26｜来源帧：synth_ppe_missing_04.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3474 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 3 个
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
      "frame": "synth_ppe_missing_04.jpg",
      "facts": {
        "items": [
          {
            "name": "volumetric_pipette",
            "category": "其他仪器",
            "confidence": 0.279,
            "location": "画面(49%,50%)",
            "evidence": "YOLO 检测到 volumetric_pipette",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              41.9,
              23.0,
              844.4,
              1267.6
            ],
            "id": "volumetric_pipette",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              41.9,
              23.0,
              844.4,
              1267.6
            ],
            "observation": "YOLO 检测到 volumetric_pipette",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面中央人物双手持握",
            "evidence": "透明玻璃烧杯，杯口有倾倒嘴，内盛黄色液体并插入玻璃棒",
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
            "observation": "透明玻璃烧杯，杯口有倾倒嘴，内盛黄色液体并插入玻璃棒",
            "inference": ""
          },
          {
            "name": "玻璃导管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面中央烧杯内并向下延伸",
            "evidence": "透明玻璃棒/导管插入烧杯中，向下延伸至画面底部",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认是玻璃棒还是玻璃导管",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃导管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃棒/导管插入烧杯中，向下延伸至画面底部",
            "inference": ""
          },
          {
            "name": "护目镜",
            "category": "通用工具与耗材",
            "confidence": 0.98,
            "location": "人物颈部/胸前",
            "evidence": "透明防护眼镜挂在实验服领口，带橙色镜腿",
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
            "observation": "透明防护眼镜挂在实验服领口，带橙色镜腿",
            "inference": ""
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.99,
            "location": "画面中央人物身上",
            "evidence": "白色长袖实验服",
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
            "observation": "白色长袖实验服",
            "inference": ""
          },
          {
            "name": "冷凝管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面左侧实验台面",
            "evidence": "横放的透明玻璃管状器皿，带侧支接口，疑似冷凝管",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被遮挡，具体类型无法完全确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "冷凝管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "横放的透明玻璃管状器皿，带侧支接口，疑似冷凝管",
            "inference": ""
          },
          {
            "name": "锥形瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.8,
            "location": "画面左上方实验台",
            "evidence": "透明玻璃锥形瓶，位于左侧台面",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远，细节不清",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "锥形瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃锥形瓶，位于左侧台面",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面左侧实验台",
            "evidence": "细长透明玻璃管，竖直放置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远，无法确认具体类型",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "细长透明玻璃管，竖直放置",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.7,
            "location": "画面左上方实验台",
            "evidence": "带蓝色盖的透明小瓶",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远，无法确认具体用途",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "带蓝色盖的透明小瓶",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.85,
            "location": "画面右上方实验台",
            "evidence": "多个透明玻璃瓶，带白色或蓝色瓶盖，部分有标签",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不可辨认；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个透明玻璃瓶，带白色或蓝色瓶盖，部分有标签",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面左侧实验台小瓶内",
            "evidence": "透明瓶内无色液体，瓶身有红白标签但文字模糊；小瓶内有红棕色液体，标签不清",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不可辨认，不能根据颜色猜测；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "透明瓶内无色液体，瓶身有红白标签但文字模糊；小瓶内有红棕色液体，标签不清",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.75,
            "location": "画面左上方实验台",
            "evidence": "金属支架结构，用于固定玻璃器皿",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被遮挡",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "金属支架结构，用于固定玻璃器皿",
            "inference": ""
          },
          {
            "name": "洗瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.65,
            "location": "画面右上方实验台",
            "evidence": "白色塑料瓶带弯管喷嘴",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远，无法完全确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洗瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色塑料瓶带弯管喷嘴",
            "inference": ""
          },
          {
            "name": "擦镜纸",
            "category": "通用工具与耗材",
            "confidence": 0.6,
            "location": "画面右上方实验台",
            "evidence": "白色卷状纸卷",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认具体用途",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "擦镜纸",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "白色卷状纸卷",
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
            "location": "画面中央",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": false,
            "coat": true,
            "confidence": 0.98,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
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
            "placement": "人物双手持握",
            "confidence": 0.9
          },
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "左侧实验台小瓶内",
            "confidence": 0.6
          },
          {
            "item_id": "试剂瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "右上方实验台",
            "confidence": 0.55
          },
          {
            "item_id": "样品瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "左上方实验台",
            "confidence": 0.5
          }
        ],
        "zones": {
          "烧杯": "实验台前操作区",
          "玻璃导管": "实验台前操作区",
          "护目镜": "人物颈部",
          "实验服": "人物身上",
          "冷凝管": "左侧实验台面",
          "锥形瓶": "左上方实验台",
          "试管": "左侧实验台",
          "样品瓶": "左上方实验台",
          "试剂瓶": "右上方实验台",
          "未确认试剂": "左侧实验台",
          "铁架台": "左上方实验台",
          "洗瓶": "右上方实验台",
          "擦镜纸": "右上方实验台"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_ppe_missing_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_04.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.98,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴护目镜、手套",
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
                "coat": true
              }
            }
          ],
          "location": "画面中央",
          "uncertainty": "",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_04.jpg"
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
              "source": "vlm",
              "value": {
                "name": "试剂瓶",
                "location": "画面右上方实验台"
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
          "location": "画面右上方实验台",
          "uncertainty": "置信度 0.55 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_04.jpg"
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
                "location": "画面左侧实验台小瓶内"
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
            }
          ],
          "location": "画面左侧实验台小瓶内",
          "uncertainty": "置信度 0.60 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_ppe_missing_04.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
