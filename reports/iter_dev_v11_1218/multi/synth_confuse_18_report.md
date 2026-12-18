# 安全分析报告：synth_confuse_18

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_18.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:15:11
- 处理耗时：10657 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：rejected 1，uncertain 3
- 等级分布：uncertain 4
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. ppe_missing
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右下方，弯腰面向地面液体 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人未戴护目镜，但场景为cleaning，未接触化学品/玻璃器皿
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：非化学品操作场景下的 PPE 缺失不足以确认违规；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中部偏左，前景实验台右侧地面附近 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物观测置信度不足
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：置信度不足；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.35
- 位置 / 来源帧：画面右下方地面 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 8 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 压力表 | 其他仪器 | 0.78 | 画面中部偏左，金属管路和大型设备上方 | synth_confuse_18.jpg | 多只圆形指针式表盘安装在铜管和金属管路上，其中上方一只表盘较大，下方还有数只较小表盘。 |
| 其他仪器 | 其他仪器 | 0.72 | 画面中部偏左，大型设备左侧地面附近 | synth_confuse_18.jpg | 一台大型立式金属设备，正面有控制面板、显示屏、旋钮和接口，上方连接多根铜管、软管及压力表，外观类似实验用气体或流体控制装置。；一台带圆形网罩和支架的小型风扇，位于货架与后方门口之间。；可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。 |
| 实验服 | 通用工具与耗材 | 0.82 | 画面右下方，弯腰人员身上 | synth_confuse_18.jpg | 人员穿着白色长袖实验服，正在地面液体附近操作。 |
| 实验手套 | 通用工具与耗材 | 0.78 | 画面右下方，人员双手 | synth_confuse_18.jpg | 人员双手戴着浅色一次性手套，正接触白色擦拭物。 |
| 试剂柜 | 通用工具与耗材 | 0.45 | 画面左侧，靠墙的多层金属货架 | synth_confuse_18.jpg | 多层金属架上摆放多个透明塑料收纳盒，部分盒内有小瓶或小件物品；画面未显示明确试剂柜标识。 |

### 未确认试剂容器

- 画面右下方地面：液体来源和成分不明，不能根据颜色或位置判断试剂名称。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.67｜来源帧：synth_confuse_18.jpg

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
- **场景感知 Agent**（3428 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 3 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_confuse_18.jpg",
      "facts": {
        "items": [
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.72,
            "location": "画面中部偏左，大型设备左侧地面附近",
            "evidence": "一台大型立式金属设备，正面有控制面板、显示屏、旋钮和接口，上方连接多根铜管、软管及压力表，外观类似实验用气体或流体控制装置。；一台带圆形网罩和支架的小型风扇，位于货架与后方门口之间。；可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认其具体用途及是否为实验室安全设施。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "一台大型立式金属设备，正面有控制面板、显示屏、旋钮和接口，上方连接多根铜管、软管及压力表，外观类似实验用气体或流体控制装置。；一台带圆形网罩和支架的小型风扇，位于货架与后方门口之间。；可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
            "inference": ""
          },
          {
            "name": "压力表",
            "category": "其他仪器",
            "confidence": 0.78,
            "location": "画面中部偏左，金属管路和大型设备上方",
            "evidence": "多只圆形指针式表盘安装在铜管和金属管路上，其中上方一只表盘较大，下方还有数只较小表盘。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "表盘刻度和量程不可辨认。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "压力表",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多只圆形指针式表盘安装在铜管和金属管路上，其中上方一只表盘较大，下方还有数只较小表盘。",
            "inference": ""
          },
          {
            "name": "试剂柜",
            "category": "通用工具与耗材",
            "confidence": 0.45,
            "location": "画面左侧，靠墙的多层金属货架",
            "evidence": "多层金属架上摆放多个透明塑料收纳盒，部分盒内有小瓶或小件物品；画面未显示明确试剂柜标识。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "更接近储物货架，是否为试剂柜无法确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂柜",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "多层金属架上摆放多个透明塑料收纳盒，部分盒内有小瓶或小件物品；画面未显示明确试剂柜标识。",
            "inference": ""
          },
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.82,
            "location": "画面右下方，弯腰人员身上",
            "evidence": "人员穿着白色长袖实验服，正在地面液体附近操作。",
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
            "observation": "人员穿着白色长袖实验服，正在地面液体附近操作。",
            "inference": ""
          },
          {
            "name": "实验手套",
            "category": "通用工具与耗材",
            "confidence": 0.78,
            "location": "画面右下方，人员双手",
            "evidence": "人员双手戴着浅色一次性手套，正接触白色擦拭物。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验手套",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "人员双手戴着浅色一次性手套，正接触白色擦拭物。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.35,
            "location": "画面右下方地面",
            "evidence": "地面有一滩棕褐色液体，人员正在用白色材料擦拭；画面中没有可读的容器标签或登记信息。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "液体来源和成分不明，不能根据颜色或位置判断试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "地面有一滩棕褐色液体，人员正在用白色材料擦拭；画面中没有可读的容器标签或登记信息。",
            "inference": ""
          },
          {
            "id": "白色擦拭物",
            "kind": "combustible",
            "name": "白色擦拭物",
            "category": "通用工具与耗材",
            "confidence": 0.78,
            "location": "画面右下方，人员双手与地面液体接触处",
            "evidence": "人员双手戴浅色一次性手套，正接触白色擦拭物并在地面液体附近擦拭。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "织物",
            "near_heat": false,
            "touching": true,
            "source": "unknown",
            "class_id": "",
            "bbox": [],
            "observation": "人员双手戴浅色一次性手套，正接触白色擦拭物并在地面液体附近擦拭。",
            "inference": ""
          },
          {
            "id": "黄色折叠式警示牌",
            "kind": "obstacle",
            "name": "黄色折叠式警示牌",
            "category": "其他仪器",
            "confidence": 0.62,
            "location": "画面中部偏左，前景实验台右侧地面附近",
            "evidence": "可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "unknown",
            "near_heat": false,
            "touching": false,
            "source": "unknown",
            "class_id": "",
            "bbox": [],
            "observation": "可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [
          {
            "id": "spill_1",
            "kind": "liquid",
            "location": "画面右下方地面，人员脚前及擦拭物附近",
            "confidence": 0.9,
            "liquid_visible": true,
            "bounded": true,
            "reflection_only": false,
            "contained": false,
            "leaking": false,
            "in_walkway": true,
            "maintenance": true,
            "isolated": false,
            "warning_sign": true
          }
        ],
        "obstructions": [
          {
            "id": "obstruction_1",
            "kind": "obstacle",
            "location": "画面中部偏左，前景实验台右侧地面附近",
            "confidence": 0.55,
            "obstructs": false,
            "in_walkway": false,
            "blocks_path": false,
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
            "location": "画面右下方，弯腰面向地面液体",
            "visible": true,
            "face_visible": true,
            "hands_visible": true,
            "body_visible": true,
            "goggles": false,
            "gloves": true,
            "coat": true,
            "confidence": 0.86,
            "activity": "cleaning",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": false,
            "check_type": "ppe",
            "source": "ppe_precheck"
          }
        ],
        "reagent_checks": [],
        "zones": {
          "其他仪器": "设备区",
          "压力表": "设备区",
          "试剂柜": "储物区",
          "实验服": "地面清理区",
          "实验手套": "地面清理区",
          "未确认试剂": "地面清理区",
          "白色擦拭物": "地面清理区",
          "黄色折叠式警示牌": "地面清理区"
        },
        "scene_zone": "实验室",
        "source_image": "synth_confuse_18.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_18.jpg",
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
          "evidence": "第 1 人未戴护目镜，但场景为cleaning，未接触化学品/玻璃器皿",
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
                "gloves": true,
                "coat": true
              }
            },
            {
              "fact": "人员活动场景",
              "source": "ppe_precheck",
              "value": {
                "activity": "cleaning",
                "chemical_handling": false
              }
            }
          ],
          "location": "画面右下方，弯腰面向地面液体",
          "uncertainty": "非化学品操作场景下的 PPE 缺失不足以确认违规",
          "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
          "rule_ids": [
            "RR-PPE-MISSING-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_18.jpg"
        },
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.35,
          "status": "uncertain",
          "evidence": "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面右下方地面"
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
                "confidence": 0.35
              }
            }
          ],
          "location": "画面右下方地面",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_18.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "该物品明确不构成通道阻塞",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "obstruction_1",
                "kind": "obstacle",
                "location": "画面中部偏左，前景实验台右侧地面附近",
                "confidence": 0.55,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中部偏左，前景实验台右侧地面附近",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_18.jpg"
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "障碍物观测置信度不足",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "unknown",
              "value": {
                "id": "黄色折叠式警示牌",
                "kind": "obstacle",
                "name": "黄色折叠式警示牌",
                "category": "其他仪器",
                "confidence": 0.62,
                "location": "画面中部偏左，前景实验台右侧地面附近",
                "evidence": "可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "unknown",
                "material": "unknown",
                "near_heat": false,
                "touching": false,
                "source": "unknown",
                "class_id": "",
                "bbox": [],
                "observation": "可见黄色折叠式警示牌或支架，部分被前景桌面遮挡。",
                "inference": ""
              }
            }
          ],
          "location": "画面中部偏左，前景实验台右侧地面附近",
          "uncertainty": "置信度不足",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_confuse_18.jpg"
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
          "evidence": "有警示标识的正常维护清理，不按洒漏报警",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "liquid",
                "location": "画面右下方地面，人员脚前及擦拭物附近",
                "confidence": 0.9,
                "liquid_visible": true,
                "bounded": true,
                "reflection_only": false,
                "contained": false,
                "leaking": false,
                "in_walkway": true,
                "maintenance": true,
                "isolated": false,
                "warning_sign": true
              }
            }
          ],
          "location": "画面右下方地面，人员脚前及擦拭物附近",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_18.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
