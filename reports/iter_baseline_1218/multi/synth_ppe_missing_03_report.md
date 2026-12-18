# 安全分析报告：synth_ppe_missing_03

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_ppe_missing_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:49
- 处理耗时：13639 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：6（其中高风险 0）
- 状态分布：confirmed 3，rejected 3
- 等级分布：medium 3，uncertain 3
- 需人工优先复核：3 条
- Agent 意见分歧：3 处

## 风险明细

### 1. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.90
- 位置 / 来源帧：画面中部至右侧，双手托持圆底烧瓶 / unknown
- 时间维度：单帧图像输入
- 证据：第 2 人清晰可见，未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：护目镜、实验服；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. ppe_missing
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面上部，手持试管 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人清晰可见，未戴手套
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：其余 PPE 项看不清：护目镜、实验服；复核说明：通过阈值复核
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 3. reagent_management
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面右下部桌面 / unknown
- 时间维度：单帧图像输入
- 证据：逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 16 项物品；OCR 完成，读取 1 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.95 | 画面左下部，靠近窗边 | synth_ppe_missing_03.jpg | 透明玻璃圆底烧瓶，球形瓶身、细长瓶颈，被双手托持；透明玻璃圆底烧瓶，球形瓶身和细颈，放在桌面上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；较大的透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左上方；透明玻璃圆底烧瓶，球形瓶身，瓶内可见少量液体；透明玻璃圆底烧瓶，球形瓶身和细颈，位于手臂下方；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；透明玻璃圆底烧瓶，球形瓶身，部分被手臂遮挡；透明玻璃圆底烧瓶，球形瓶身，位于桌面中央偏上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左下方 |
| 量筒 | 玻璃与塑料器皿 | 0.90 | 画面右上部 | synth_ppe_missing_03.jpg | 透明玻璃量筒，圆柱形筒身，带底座，竖直放置 |
| 试管 | 玻璃与塑料器皿 | 0.85 | 画面上部偏左，手持 | synth_ppe_missing_03.jpg | 透明玻璃试管，圆底，被手拿持 |
| 药匙 | 通用工具与耗材 | 0.90 | 画面上部偏左，桌面 | synth_ppe_missing_03.jpg | 金属药匙，长柄，一端为勺状，放在桌面上 |

### 未确认试剂容器

- 画面右下部桌面：无标签，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.79｜来源帧：synth_ppe_missing_03.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（6138 ms）：一次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 3 个，不确定 0 个，驳回误报 3 个，与风险分析 Agent 存在 3 处分歧
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
  - [冲突] spill_or_obstruction：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
      "frame": "synth_ppe_missing_03.jpg",
      "facts": {
        "items": [
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面左下部，靠近窗边",
            "evidence": "透明玻璃圆底烧瓶，球形瓶身、细长瓶颈，被双手托持；透明玻璃圆底烧瓶，球形瓶身和细颈，放在桌面上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；较大的透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左上方；透明玻璃圆底烧瓶，球形瓶身，瓶内可见少量液体；透明玻璃圆底烧瓶，球形瓶身和细颈，位于手臂下方；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；透明玻璃圆底烧瓶，球形瓶身，部分被手臂遮挡；透明玻璃圆底烧瓶，球形瓶身，位于桌面中央偏上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左下方",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明玻璃圆底烧瓶，球形瓶身、细长瓶颈，被双手托持；透明玻璃圆底烧瓶，球形瓶身和细颈，放在桌面上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；较大的透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左上方；透明玻璃圆底烧瓶，球形瓶身，瓶内可见少量液体；透明玻璃圆底烧瓶，球形瓶身和细颈，位于手臂下方；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝上；透明玻璃圆底烧瓶，球形瓶身，部分被手臂遮挡；透明玻璃圆底烧瓶，球形瓶身，位于桌面中央偏上；透明玻璃圆底烧瓶，球形瓶身，瓶颈朝左下方",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面右上部",
            "evidence": "透明玻璃量筒，圆柱形筒身，带底座，竖直放置",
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
            "observation": "透明玻璃量筒，圆柱形筒身，带底座，竖直放置",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面上部偏左，手持",
            "evidence": "透明玻璃试管，圆底，被手拿持",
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
            "observation": "透明玻璃试管，圆底，被手拿持",
            "inference": ""
          },
          {
            "name": "药匙",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面上部偏左，桌面",
            "evidence": "金属药匙，长柄，一端为勺状，放在桌面上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "药匙",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "金属药匙，长柄，一端为勺状，放在桌面上",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.3,
            "location": "画面右下部桌面",
            "evidence": "透明容器内装有白色液体或乳状物，无清晰标签；桌面散落白色粉末状物质，无标签；桌面散落白色粉末和少量棕色颗粒状物质，无标签",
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
            "observation": "透明容器内装有白色液体或乳状物，无清晰标签；桌面散落白色粉末状物质，无标签；桌面散落白色粉末和少量棕色颗粒状物质，无标签",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "spill_white_powder_upper",
            "kind": "powder_spill",
            "location": "台面上部偏左，药匙右侧及试管下方",
            "confidence": 0.9,
            "liquid_visible": false,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          },
          {
            "id": "spill_white_powder_lower",
            "kind": "powder_spill",
            "location": "台面下部偏右",
            "confidence": 0.9,
            "liquid_visible": false,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": false,
            "maintenance": false,
            "isolated": false,
            "warning_sign": false
          },
          {
            "id": "spill_brown_granules",
            "kind": "granule_spill",
            "location": "台面右下部，白色粉末附近",
            "confidence": 0.85,
            "liquid_visible": false,
            "bounded": false,
            "reflection_only": false,
            "contained": false,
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
        "ppe_checks": [
          {
            "person_id": "person_1",
            "location": "画面上部，手持试管",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": false,
            "goggles": null,
            "gloves": false,
            "coat": null,
            "confidence": 0.85,
            "check_type": "ppe",
            "source": "ppe_precheck"
          },
          {
            "person_id": "person_2",
            "location": "画面中部至右侧，双手托持圆底烧瓶",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": false,
            "goggles": null,
            "gloves": false,
            "coat": null,
            "confidence": 0.9,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [
          {
            "item_id": "未确认试剂",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "台面右上部，透明容器直立",
            "confidence": 0.85
          }
        ],
        "zones": {
          "圆底烧瓶": "实验台面",
          "量筒": "实验台面",
          "试管": "实验台面",
          "药匙": "实验台面",
          "未确认试剂": "实验台面"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_ppe_missing_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_ppe_missing_03.jpg",
      "findings": [
        {
          "risk_type": "ppe_missing",
          "rule_id": "RR-PPE-MISSING-001",
          "matched_rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "severity": "medium",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "第 1 人清晰可见，未戴手套",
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
          "location": "画面上部，手持试管",
          "uncertainty": "其余 PPE 项看不清：护目镜、实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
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
          "location": "画面中部至右侧，双手托持圆底烧瓶",
          "uncertainty": "其余 PPE 项看不清：护目镜、实验服",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "medium",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右下部桌面"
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
                "confidence": 0.85
              }
            }
          ],
          "location": "画面右下部桌面",
          "uncertainty": "",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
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
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_white_powder_upper",
                "kind": "powder_spill",
                "location": "台面上部偏左，药匙右侧及试管下方",
                "confidence": 0.9,
                "liquid_visible": false,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "台面上部偏左，药匙右侧及试管下方",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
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
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_white_powder_lower",
                "kind": "powder_spill",
                "location": "台面下部偏右",
                "confidence": 0.9,
                "liquid_visible": false,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "台面下部偏右",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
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
          "evidence": "观测明确看不到液体",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_brown_granules",
                "kind": "granule_spill",
                "location": "台面右下部，白色粉末附近",
                "confidence": 0.85,
                "liquid_visible": false,
                "bounded": false,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": false,
                "maintenance": false,
                "isolated": false,
                "warning_sign": false
              }
            }
          ],
          "location": "台面右下部，白色粉末附近",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_ppe_missing_03.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
