# 安全分析报告：synth_flammable_near_heat_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:24
- 处理耗时：19702 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：confirmed 1，rejected 1，uncertain 2
- 等级分布：medium 1，uncertain 3
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：画面左侧样品瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证；逐容器预检查确认试剂容器敞口未封
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001', 'RR-REAGENT-OPEN-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右侧，实验台面上 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧样品瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：具备热源与候选物品的关系线索，但关键事实不足
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；关键事实置信度 0.60 低于 0.70；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 4 个目标；视觉模型返回 8 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 瓶盖 | 其他仪器 | 0.70 | 画面左下，样品瓶前方 | synth_flammable_near_heat_02.jpg | 半透明塑料圆盖，与左侧样品瓶配套 |
| vessel | 其他仪器 | 0.54 | 画面(50%,60%) | synth_flammable_near_heat_02.jpg | YOLO 检测到 vessel |
| 量筒 | 玻璃与塑料器皿 | 0.90 | 画面中央偏下，置于培养皿内 | synth_flammable_near_heat_02.jpg | 透明玻璃量筒，筒身可见刻度数字，顶部有火焰 |
| 培养皿 | 玻璃与塑料器皿 | 0.85 | 画面中央偏下，量筒下方 | synth_flammable_near_heat_02.jpg | 圆形浅玻璃皿，量筒置于其中 |
| 样品瓶 | 玻璃与塑料器皿 | 0.75 | 画面左侧 | synth_flammable_near_heat_02.jpg | 透明广口塑料瓶，内有白色浑浊液体，瓶口有白色残留 |
| 铁架台 | 通用工具与耗材 | 0.80 | 画面右上背景 | synth_flammable_near_heat_02.jpg | 金属立杆及夹持结构，位于背景中 |
| 铁夹 | 通用工具与耗材 | 0.75 | 画面右上背景，铁架台上 | synth_flammable_near_heat_02.jpg | 黑色金属夹头连接在立杆上 |

### 未确认试剂容器

- 画面左侧样品瓶内：无标签，不能根据颜色或位置推断试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.43｜来源帧：synth_flammable_near_heat_02.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3961 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 1 个，不确定 2 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认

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
      "frame": "synth_flammable_near_heat_02.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.536,
            "location": "画面(50%,60%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              301.4,
              650.2,
              614.3,
              898.1
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              301.4,
              650.2,
              614.3,
              898.1
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面中央偏下，置于培养皿内",
            "evidence": "透明玻璃量筒，筒身可见刻度数字，顶部有火焰",
            "source": "vlm",
            "label_text": "100 80 60",
            "inventory_id": "",
            "uncertainty": "刻度部分被液体和火焰遮挡，但可确认是量筒",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃量筒，筒身可见刻度数字，顶部有火焰",
            "inference": ""
          },
          {
            "name": "培养皿",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面中央偏下，量筒下方",
            "evidence": "圆形浅玻璃皿，量筒置于其中",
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
            "observation": "圆形浅玻璃皿，量筒置于其中",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.75,
            "location": "画面左侧",
            "evidence": "透明广口塑料瓶，内有白色浑浊液体，瓶口有白色残留",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶身无清晰标签，无法确认具体用途",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明广口塑料瓶，内有白色浑浊液体，瓶口有白色残留",
            "inference": ""
          },
          {
            "name": "瓶盖",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "画面左下，样品瓶前方",
            "evidence": "半透明塑料圆盖，与左侧样品瓶配套",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "瓶盖",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "半透明塑料圆盖，与左侧样品瓶配套",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.8,
            "location": "画面右上背景",
            "evidence": "金属立杆及夹持结构，位于背景中",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅部分可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "金属立杆及夹持结构，位于背景中",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.75,
            "location": "画面右上背景，铁架台上",
            "evidence": "黑色金属夹头连接在立杆上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅部分可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁夹",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "黑色金属夹头连接在立杆上",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.6,
            "location": "画面左侧样品瓶内",
            "evidence": "量筒内有淡黄色透明液体，无清晰标签；瓶内有白色浑浊液体，无清晰标签",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无标签，不能根据颜色或位置推断试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "量筒内有淡黄色透明液体，无清晰标签；瓶内有白色浑浊液体，无清晰标签",
            "inference": ""
          },
          {
            "id": "量筒顶部火焰",
            "kind": "heat_source",
            "name": "火焰",
            "category": "热源",
            "confidence": 0.9,
            "location": "画面中央偏下，量筒顶部",
            "evidence": "量筒筒口上方可见明亮火焰",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "",
            "near_heat": true,
            "touching": true,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "量筒筒口上方可见明亮火焰",
            "inference": ""
          },
          {
            "id": "卷纸",
            "kind": "flammable",
            "name": "卷纸",
            "category": "易燃/可燃物",
            "confidence": 0.9,
            "location": "画面右侧，实验台面上",
            "evidence": "白色卷状纸巾，位于量筒火焰右侧",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "白色卷状纸巾，位于量筒火焰右侧",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "量筒顶部火焰",
            "right_id": "卷纸",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          },
          {
            "left_id": "量筒顶部火焰",
            "right_id": "未确认试剂",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.75
          }
        ],
        "spills": [
          {
            "id": "样品瓶口残留",
            "kind": "residue",
            "location": "画面左侧样品瓶瓶口及瓶身内壁",
            "confidence": 0.8,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": true,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          }
        ],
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
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": true,
            "sealed": false,
            "placement": "样品瓶敞口置于实验台面；量筒置于培养皿内",
            "confidence": 0.8
          }
        ],
        "zones": {
          "vessel": "实验台面",
          "量筒": "实验台面",
          "培养皿": "实验台面",
          "样品瓶": "实验台面",
          "瓶盖": "实验台面",
          "铁架台": "实验台面背景",
          "铁夹": "实验台面背景",
          "未确认试剂": "实验台面",
          "量筒顶部火焰": "实验台面",
          "卷纸": "实验台面"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_flammable_near_heat_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_02.jpg",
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
              "source": "visual",
              "value": {
                "name": "火焰",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "visual",
              "value": {
                "name": "卷纸",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "visual",
              "value": {
                "name": "卷纸",
                "hazard_class": "unknown",
                "source": "visual",
                "verified": false
              }
            }
          ],
          "location": "画面右侧，实验台面上",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_02.jpg"
        },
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
              "source": "visual",
              "value": {
                "name": "火焰",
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
                "same_surface": true,
                "protective_barrier": false,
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
          "location": "画面左侧样品瓶内",
          "uncertainty": "缺少可靠的非负距离；未确认试剂身份或危害类别（须 OCR、登记表或人工事实）；关键事实置信度 0.60 低于 0.70",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_02.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "severity": "medium",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证；逐容器预检查确认试剂容器敞口未封",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左侧样品瓶内"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "missing",
                "label_check_complete": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.8
              }
            },
            {
              "fact": "试剂容器状态预检查",
              "source": "label_precheck",
              "value": {
                "name": "未确认试剂",
                "open": true,
                "sealed": false,
                "confidence": 0.8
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
          "location": "画面左侧样品瓶内",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001",
            "RR-REAGENT-OPEN-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "液体在接液容器内且未泄漏，不构成洒漏",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "样品瓶口残留",
                "kind": "residue",
                "location": "画面左侧样品瓶瓶口及瓶身内壁",
                "confidence": 0.8,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": true,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "画面左侧样品瓶瓶口及瓶身内壁",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_02.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
