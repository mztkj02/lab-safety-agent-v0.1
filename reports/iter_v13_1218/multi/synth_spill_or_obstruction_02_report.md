# 安全分析报告：synth_spill_or_obstruction_02

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_spill_or_obstruction_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:23:01
- 处理耗时：13618 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 3）
- 状态分布：confirmed 3，uncertain 2
- 等级分布：high 3，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面中部偏右通道 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 2. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面中部通道及左侧台面 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面右前方通道 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 4. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右下角 / unknown
- 时间维度：单帧图像输入
- 证据：PPE 预检查置信度不足，不能确认缺失
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：置信度 0.60 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 5. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.40
- 位置 / 来源帧：画面中部推车下层 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.40 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 9 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料周转箱 | 其他仪器 | 0.90 | 画面右前方及右侧台面 | synth_spill_or_obstruction_02.jpg | 右前方堆叠多个米色和黑色塑料周转箱，右侧台面上有蓝色塑料箱。 |
| 实验台 | 其他仪器 | 0.90 | 画面左侧及右侧沿墙 | synth_spill_or_obstruction_02.jpg | 左右两侧均有长条白色台面，左侧台面下方有支架，右侧台面沿墙延伸。 |
| 纸箱 | 其他仪器 | 0.90 | 画面中部及左侧台面 | synth_spill_or_obstruction_02.jpg | 地面和台面上堆放多个棕色纸箱，部分打开。 |
| 推车 | 其他仪器 | 0.85 | 画面中部偏右 | synth_spill_or_obstruction_02.jpg | 中部有一辆金属框架推车，带多层搁板和脚轮，上面放有瓶子和杂物。 |
| 通风橱 | 安全与应急 | 0.55 | 画面左侧实验台区域 | synth_spill_or_obstruction_02.jpg | 左侧可见带立柱和上方排风罩结构的实验台区域，外观类似通风橱或排风罩，但被纸箱和台面遮挡，无法完全确认。 |
| 灭火器 | 安全与应急 | 0.35 | 画面右侧墙面 | synth_spill_or_obstruction_02.jpg | 右侧墙面有一个黑色壁挂箱体，带红色部件，外观可能为灭火器箱或消防设施，但无法确认。 |
| 样品瓶 | 玻璃与塑料器皿 | 0.45 | 画面中部推车上层 | synth_spill_or_obstruction_02.jpg | 推车上可见透明瓶状容器，带瓶盖，外观类似样品瓶或试剂瓶，但标签和细节不清。 |

### 未确认试剂容器

- 画面中部推车下层：容器被遮挡且标签不清，无法确认试剂名称。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.83｜来源帧：synth_spill_or_obstruction_02.jpg
- **Hetero**｜置信度 0.61｜来源帧：synth_spill_or_obstruction_02.jpg
- **Empty**｜置信度 0.59｜来源帧：synth_spill_or_obstruction_02.jpg
- **Homo**｜置信度 0.32｜来源帧：synth_spill_or_obstruction_02.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（4455 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**：确认 3 个，不确定 2 个，驳回误报 0 个，无意见分歧

## 运行配置

```json
{
  "ablation": {
    "use_rules": true,
    "use_memory": true,
    "use_review_agent": true,
    "use_agent_tools": true,
    "use_risk_rules": true,
    "use_risk_forecast": true
  },
  "max_video_frames": 4,
  "model": "DeepSeek-V4.1-Flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "synth_spill_or_obstruction_02.jpg",
      "facts": {
        "items": [
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.55,
            "location": "画面左侧实验台区域",
            "evidence": "左侧可见带立柱和上方排风罩结构的实验台区域，外观类似通风橱或排风罩，但被纸箱和台面遮挡，无法完全确认。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "结构被遮挡，无法确认是否为完整通风橱。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "左侧可见带立柱和上方排风罩结构的实验台区域，外观类似通风橱或排风罩，但被纸箱和台面遮挡，无法完全确认。",
            "inference": ""
          },
          {
            "name": "实验台",
            "category": "其他仪器",
            "confidence": 0.9,
            "location": "画面左侧及右侧沿墙",
            "evidence": "左右两侧均有长条白色台面，左侧台面下方有支架，右侧台面沿墙延伸。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验台",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "左右两侧均有长条白色台面，左侧台面下方有支架，右侧台面沿墙延伸。",
            "inference": ""
          },
          {
            "name": "推车",
            "category": "其他仪器",
            "confidence": 0.85,
            "location": "画面中部偏右",
            "evidence": "中部有一辆金属框架推车，带多层搁板和脚轮，上面放有瓶子和杂物。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "推车",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "中部有一辆金属框架推车，带多层搁板和脚轮，上面放有瓶子和杂物。",
            "inference": ""
          },
          {
            "name": "塑料周转箱",
            "category": "易燃与可燃物",
            "confidence": 0.9,
            "location": "画面右前方及右侧台面",
            "evidence": "右前方堆叠多个米色和黑色塑料周转箱，右侧台面上有蓝色塑料箱。",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料周转箱",
            "class_id": "",
            "kind": "combustible",
            "bbox": [],
            "observation": "右前方堆叠多个米色和黑色塑料周转箱，右侧台面上有蓝色塑料箱。",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "纸箱",
            "category": "易燃与可燃物",
            "confidence": 0.9,
            "location": "画面中部及左侧台面、地面",
            "evidence": "地面和台面上堆放多个棕色纸箱，部分打开。",
            "source": "visual",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "纸箱",
            "class_id": "",
            "kind": "combustible",
            "bbox": [],
            "observation": "地面和台面上堆放多个棕色纸箱，部分打开。",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "纸板",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.45,
            "location": "画面中部推车上层",
            "evidence": "推车上可见透明瓶状容器，带瓶盖，外观类似样品瓶或试剂瓶，但标签和细节不清。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶体较小且模糊，无法确认具体器皿类型。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "推车上可见透明瓶状容器，带瓶盖，外观类似样品瓶或试剂瓶，但标签和细节不清。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.4,
            "location": "画面中部推车下层",
            "evidence": "推车上可见带盖瓶状容器，但标签不可辨认。；推车下层可见小型容器，标签不可辨认。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器被遮挡且标签不清，无法确认试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "推车上可见带盖瓶状容器，但标签不可辨认。；推车下层可见小型容器，标签不可辨认。",
            "inference": ""
          },
          {
            "name": "灭火器",
            "category": "安全与应急",
            "confidence": 0.35,
            "location": "画面右侧墙面",
            "evidence": "右侧墙面有一个黑色壁挂箱体，带红色部件，外观可能为灭火器箱或消防设施，但无法确认。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "箱体细节不清，不能确认是否为灭火器。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "灭火器",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "右侧墙面有一个黑色壁挂箱体，带红色部件，外观可能为灭火器箱或消防设施，但无法确认。",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "纸箱",
            "kind": "obstruction",
            "location": "画面中部通道及左侧台面",
            "confidence": 0.85,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false
          },
          {
            "id": "推车",
            "kind": "obstruction",
            "location": "画面中部偏右通道",
            "confidence": 0.85,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false
          },
          {
            "id": "塑料周转箱",
            "kind": "obstruction",
            "location": "画面右前方通道",
            "confidence": 0.85,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false
          }
        ],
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
            "location": "画面右下角",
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
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "推车上层",
            "confidence": 0.45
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
            "sealed": true,
            "placement": "推车下层",
            "confidence": 0.4
          }
        ],
        "zones": {
          "实验台": "实验台区域",
          "通风橱": "实验台区域",
          "推车": "通道",
          "纸箱": "通道",
          "塑料周转箱": "通道",
          "灭火器": "墙面",
          "样品瓶": "通道",
          "未确认试剂": "通道"
        },
        "scene_zone": "实验室通道",
        "source_image": "synth_spill_or_obstruction_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_02.jpg",
      "findings": [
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
          "location": "画面右下角",
          "uncertainty": "置信度 0.60 低于阈值",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_02.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.4,
          "status": "uncertain",
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面中部推车下层"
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
                "confidence": 0.4
              }
            }
          ],
          "location": "画面中部推车下层",
          "uncertainty": "置信度 0.40 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_02.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "high",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "推车",
                "kind": "obstruction",
                "location": "画面中部偏右通道",
                "confidence": 0.85,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中部偏右通道",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_02.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "high",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "纸箱",
                "kind": "obstruction",
                "location": "画面中部通道及左侧台面",
                "confidence": 0.85,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中部通道及左侧台面",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_02.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "high",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "塑料周转箱",
                "kind": "obstruction",
                "location": "画面右前方通道",
                "confidence": 0.85,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右前方通道",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_02.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
