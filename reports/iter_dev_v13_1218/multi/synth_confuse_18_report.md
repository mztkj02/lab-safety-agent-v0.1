# 安全分析报告：synth_confuse_18

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_confuse_18.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:24:21
- 处理耗时：18939 ms
- 模型调用：3 次｜工具调用：1 次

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
- 位置 / 来源帧：画面右下方，弯腰面向地面 / unknown
- 时间维度：单帧图像输入
- 证据：第 1 人可见，但部分 PPE 无法辨认
- 建议：暂停操作，补齐缺失的护目镜、手套或实验服后再继续。
- 不确定性：未知项：护目镜；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-PPE-MISSING-001']；案例 ['case_1795943642263', 'case_1795943642264']
- 规则 ID：RR-PPE-MISSING-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面左侧货架上的透明收纳盒内 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面中央偏下，立式设备前方地面 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物是否阻塞通道或缺少路径影响事实
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少可靠路径影响事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 10 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 压力表 | 其他仪器 | 0.85 | 画面中央上方，铜管管路上 | synth_confuse_18.jpg | 铜管和金属管路系统上安装多个圆形指针式压力表，其中上方一个较大，下方还有数个较小表盘。 |
| 其他仪器 | 其他仪器 | 0.75 | 画面右侧门口，灰色帘布后方 | synth_confuse_18.jpg | 一台大型立式金属设备，正面有控制面板、数字显示区、旋钮和多个接口，上方连接铜管、压力表及软管；外观类似气体或流体控制/供应设备，具体名称无法确认。；可见成组铜管、阀门、接头、压力表和软管组成的管路系统，连接至下方设备；具体系统名称无法确认。；一台白色小型风扇，带圆形网罩和底座，位于货架与门口之间。；大型设备侧面和下方可见黄色警示牌、软管及连接部件；黄色牌面文字不可辨认。；门口悬挂灰色帘布，帘布后方可见部分白色设备和蓝色容器，但被遮挡，无法确认具体仪器。 |
| 实验服 | 通用工具与耗材 | 0.95 | 画面右下方，弯腰人员身上 | synth_confuse_18.jpg | 人员穿着白色长袖实验服，正在地面擦拭液体。 |
| 实验手套 | 通用工具与耗材 | 0.90 | 画面右下方，人员双手 | synth_confuse_18.jpg | 人员双手戴浅色一次性手套，手持白色擦拭物。 |
| 试剂柜 | 通用工具与耗材 | 0.60 | 画面左侧，金属货架 | synth_confuse_18.jpg | 多层金属货架上摆放多个透明塑料收纳盒，盒内可见小瓶、管状物和包装物；货架可能用于存放实验用品，但无法确认是否为专用试剂柜。 |

### 未确认试剂容器

- 画面左侧货架上的透明收纳盒内：容器标签不清或被遮挡，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（9627 ms）：一次 VLM 获取结构化事实，规则候选 6 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大左侧货架透明收纳盒，确认容器标签文字及是否为试剂瓶。）
- **风险分析 Agent**（4 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 0 个，不确定 3 个，驳回误报 3 个，与风险分析 Agent 存在 3 处分歧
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
      "frame": "synth_confuse_18.jpg",
      "facts": {
        "items": [
          {
            "name": "实验服",
            "category": "通用工具与耗材",
            "confidence": 0.95,
            "location": "画面右下方，弯腰人员身上",
            "evidence": "人员穿着白色长袖实验服，正在地面擦拭液体。",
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
            "observation": "人员穿着白色长袖实验服，正在地面擦拭液体。",
            "inference": ""
          },
          {
            "name": "实验手套",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面右下方，人员双手",
            "evidence": "人员双手戴浅色一次性手套，手持白色擦拭物。",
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
            "observation": "人员双手戴浅色一次性手套，手持白色擦拭物。",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面右侧门口，灰色帘布后方",
            "evidence": "一台大型立式金属设备，正面有控制面板、数字显示区、旋钮和多个接口，上方连接铜管、压力表及软管；外观类似气体或流体控制/供应设备，具体名称无法确认。；可见成组铜管、阀门、接头、压力表和软管组成的管路系统，连接至下方设备；具体系统名称无法确认。；一台白色小型风扇，带圆形网罩和底座，位于货架与门口之间。；大型设备侧面和下方可见黄色警示牌、软管及连接部件；黄色牌面文字不可辨认。；门口悬挂灰色帘布，帘布后方可见部分白色设备和蓝色容器，但被遮挡，无法确认具体仪器。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "设备被帘布遮挡，仅见局部，无法可靠识别。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "一台大型立式金属设备，正面有控制面板、数字显示区、旋钮和多个接口，上方连接铜管、压力表及软管；外观类似气体或流体控制/供应设备，具体名称无法确认。；可见成组铜管、阀门、接头、压力表和软管组成的管路系统，连接至下方设备；具体系统名称无法确认。；一台白色小型风扇，带圆形网罩和底座，位于货架与门口之间。；大型设备侧面和下方可见黄色警示牌、软管及连接部件；黄色牌面文字不可辨认。；门口悬挂灰色帘布，帘布后方可见部分白色设备和蓝色容器，但被遮挡，无法确认具体仪器。",
            "inference": ""
          },
          {
            "name": "压力表",
            "category": "其他仪器",
            "confidence": 0.85,
            "location": "画面中央上方，铜管管路上",
            "evidence": "铜管和金属管路系统上安装多个圆形指针式压力表，其中上方一个较大，下方还有数个较小表盘。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "压力表",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "铜管和金属管路系统上安装多个圆形指针式压力表，其中上方一个较大，下方还有数个较小表盘。",
            "inference": ""
          },
          {
            "name": "试剂柜",
            "category": "通用工具与耗材",
            "confidence": 0.6,
            "location": "画面左侧，金属货架",
            "evidence": "多层金属货架上摆放多个透明塑料收纳盒，盒内可见小瓶、管状物和包装物；货架可能用于存放实验用品，但无法确认是否为专用试剂柜。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "货架及收纳盒标签不可辨认，无法确认其中物品性质。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂柜",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "多层金属货架上摆放多个透明塑料收纳盒，盒内可见小瓶、管状物和包装物；货架可能用于存放实验用品，但无法确认是否为专用试剂柜。",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.5,
            "location": "画面左侧货架上的透明收纳盒内",
            "evidence": "收纳盒内可见若干小瓶和容器，但标签文字无法辨认。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器标签不清或被遮挡，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "收纳盒内可见若干小瓶和容器，但标签文字无法辨认。",
            "inference": ""
          },
          {
            "id": "地面液体滩",
            "kind": "spill",
            "name": "地面液体滩",
            "category": "液体洒漏",
            "confidence": 0.9,
            "location": "画面右下方地面，人员脚前及擦拭物旁",
            "evidence": "地面可见不规则深色液体滩，边缘清晰，表面有反光，人员正弯腰用白色擦拭物接触其边缘。",
            "active": true,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "液体",
            "near_heat": false,
            "touching": true,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "地面可见不规则深色液体滩，边缘清晰，表面有反光，人员正弯腰用白色擦拭物接触其边缘。",
            "inference": ""
          },
          {
            "id": "白色擦拭物",
            "kind": "flammable",
            "name": "白色擦拭物",
            "category": "易燃/可燃物",
            "confidence": 0.85,
            "location": "画面右下方，人员双手",
            "evidence": "人员双手戴浅色一次性手套，手持白色布状或纸状擦拭物接触地面液体。",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "visual",
            "material": "织物/纸",
            "near_heat": false,
            "touching": true,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "人员双手戴浅色一次性手套，手持白色布状或纸状擦拭物接触地面液体。",
            "inference": ""
          },
          {
            "id": "黄色警示牌",
            "kind": "obstacle",
            "name": "黄色警示牌",
            "category": "障碍物",
            "confidence": 0.8,
            "location": "画面中央偏下，立式设备前方地面",
            "evidence": "设备前方地面立有黄色折叠式警示牌，部分被前景实验台遮挡。",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "visual",
            "material": "塑料",
            "near_heat": false,
            "touching": false,
            "source": "visual",
            "class_id": "",
            "bbox": [],
            "observation": "设备前方地面立有黄色折叠式警示牌，部分被前景实验台遮挡。",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "地面液体滩",
            "right_id": "白色擦拭物",
            "distance_cm": 0,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.9
          },
          {
            "left_id": "地面液体滩",
            "right_id": "实验手套",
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
            "id": "spill_1",
            "kind": "liquid",
            "location": "画面右下方地面，人员脚前及擦拭物旁",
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
            "kind": "warning_sign",
            "location": "画面中央偏下，立式设备前方地面",
            "confidence": 0.8,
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
            "location": "画面右下方，弯腰面向地面",
            "visible": true,
            "face_visible": false,
            "hands_visible": true,
            "body_visible": true,
            "goggles": null,
            "gloves": true,
            "coat": true,
            "confidence": 0.9,
            "activity": "cleaning",
            "chemical_handling": false,
            "holding_reagent": false,
            "bare_arms": false,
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
            "open": null,
            "sealed": null,
            "placement": "画面左侧货架上的透明收纳盒内",
            "confidence": 0.55
          }
        ],
        "zones": {
          "实验服": "cleaning_area",
          "实验手套": "cleaning_area",
          "其他仪器": "equipment_area",
          "压力表": "equipment_area",
          "试剂柜": "storage_area",
          "未确认试剂": "storage_area",
          "地面液体滩": "walkway",
          "白色擦拭物": "cleaning_area",
          "黄色警示牌": "equipment_area"
        },
        "scene_zone": "chemistry_lab",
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
                "hands_visible": true,
                "body_visible": true,
                "goggles": null,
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
          "location": "画面右下方，弯腰面向地面",
          "uncertainty": "未知项：护目镜",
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
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "画面左侧货架上的透明收纳盒内"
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
          "location": "画面左侧货架上的透明收纳盒内",
          "uncertainty": "置信度 0.55 低于阈值",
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
                "kind": "warning_sign",
                "location": "画面中央偏下，立式设备前方地面",
                "confidence": 0.8,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面中央偏下，立式设备前方地面",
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
          "evidence": "障碍物是否阻塞通道或缺少路径影响事实",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "visual",
              "value": {
                "id": "黄色警示牌",
                "kind": "obstacle",
                "name": "黄色警示牌",
                "category": "障碍物",
                "confidence": 0.8,
                "location": "画面中央偏下，立式设备前方地面",
                "evidence": "设备前方地面立有黄色折叠式警示牌，部分被前景实验台遮挡。",
                "active": false,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "塑料",
                "near_heat": false,
                "touching": false,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "设备前方地面立有黄色折叠式警示牌，部分被前景实验台遮挡。",
                "inference": ""
              }
            }
          ],
          "location": "画面中央偏下，立式设备前方地面",
          "uncertainty": "缺少可靠路径影响事实",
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
                "location": "画面右下方地面，人员脚前及擦拭物旁",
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
          "location": "画面右下方地面，人员脚前及擦拭物旁",
          "uncertainty": "",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": false,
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
          "evidence": "证据描述为反光、窗光、阴影或地面纹理，不是液体滩",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "visual",
              "value": {
                "id": "地面液体滩",
                "kind": "spill",
                "name": "地面液体滩",
                "category": "液体洒漏",
                "confidence": 0.9,
                "location": "画面右下方地面，人员脚前及擦拭物旁",
                "evidence": "地面可见不规则深色液体滩，边缘清晰，表面有反光，人员正弯腰用白色擦拭物接触其边缘。",
                "active": true,
                "hazard_class": "unknown",
                "identity_source": "visual",
                "material": "液体",
                "near_heat": false,
                "touching": true,
                "source": "visual",
                "class_id": "",
                "bbox": [],
                "observation": "地面可见不规则深色液体滩，边缘清晰，表面有反光，人员正弯腰用白色擦拭物接触其边缘。",
                "inference": ""
              }
            }
          ],
          "location": "画面右下方地面，人员脚前及擦拭物旁",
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
