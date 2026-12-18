# 安全分析报告：synth_flammable_near_heat_03

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_03.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:18:44
- 处理耗时：12748 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：6（其中高风险 3）
- 状态分布：confirmed 3，rejected 2，uncertain 1
- 等级分布：high 3，uncertain 3
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：画面左下方，加热板左侧 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物量筒相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：画面下方前景，加热板前方台面 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物纸巾相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.80
- 位置 / 来源帧：画面左下方量筒左侧 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的加热板与已确认易燃/可燃物洗瓶相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 4. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面右上方架子上的另一白色塑料瓶 / unknown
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
| 其他仪器 | 其他仪器 | 0.70 | 画面右侧 | synth_flammable_near_heat_03.jpg | 灰色大型箱式设备，正面贴有白色标签，标签文字模糊不可读；白色管状设备及连接软管，部分被遮挡 |
| vessel | 其他仪器 | 0.48 | 画面(48%,46%) | synth_flammable_near_heat_03.jpg | YOLO 检测到 vessel |
| 加热板 | 加热与温控 | 0.90 | 画面中央下方 | synth_flammable_near_heat_03.jpg | 黑色方形底座，顶部有圆形加热盘，侧面有红色旋钮和绿色开关，圆底烧瓶置于其上 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.98 | 画面中央 | synth_flammable_near_heat_03.jpg | 透明玻璃圆底烧瓶，瓶颈带侧口，置于黑色加热装置上，瓶内有无色液体 |
| 量筒 | 玻璃与塑料器皿 | 0.95 | 画面左下方 | synth_flammable_near_heat_03.jpg | 半透明塑料量筒，带刻度，竖直放置于台面 |
| 洗瓶 | 玻璃与塑料器皿 | 0.90 | 画面左下方量筒左侧 | synth_flammable_near_heat_03.jpg | 半透明塑料瓶，带白色尖嘴瓶盖，瓶内为深色液体 |
| 橡胶管 | 玻璃与塑料器皿 | 0.85 | 画面中央至右侧 | synth_flammable_near_heat_03.jpg | 白色软管连接圆底烧瓶侧口并延伸至右侧设备 |
| 温度计 | 称量与测量 | 0.95 | 画面中央圆底烧瓶瓶颈内 | synth_flammable_near_heat_03.jpg | 细长玻璃温度计竖直插入烧瓶瓶颈，可见刻度 |
| 铁架台 | 通用工具与耗材 | 0.60 | 画面中央后方 | synth_flammable_near_heat_03.jpg | 可见金属支架结构，部分被烧瓶和加热装置遮挡 |

### 未确认试剂容器

- 画面右上方架子上的另一白色塑料瓶：标签文字不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认


## 复核驳回的误报
- flammable_near_heat：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| flammable_near_heat | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（5940 ms）：一次 VLM 获取结构化事实，规则候选 6 个，工具调用 0 次
- **风险分析 Agent**（2 ms）：保留规则状态与等级 6 个
- **证据复核 Agent**：确认 3 个，不确定 1 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
  - [冲突] flammable_near_heat：风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） → 仲裁：采纳复核意见，标记为误报并交人工确认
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
      "frame": "synth_flammable_near_heat_03.jpg",
      "facts": {
        "items": [
          {
            "name": "vessel",
            "category": "其他仪器",
            "confidence": 0.483,
            "location": "画面(48%,46%)",
            "evidence": "YOLO 检测到 vessel",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "id": "vessel",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              323.1,
              407.0,
              554.5,
              769.9
            ],
            "observation": "YOLO 检测到 vessel",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.98,
            "location": "画面中央",
            "evidence": "透明玻璃圆底烧瓶，瓶颈带侧口，置于黑色加热装置上，瓶内有无色液体",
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
            "observation": "透明玻璃圆底烧瓶，瓶颈带侧口，置于黑色加热装置上，瓶内有无色液体",
            "inference": ""
          },
          {
            "name": "温度计",
            "category": "称量与测量",
            "confidence": 0.95,
            "location": "画面中央圆底烧瓶瓶颈内",
            "evidence": "细长玻璃温度计竖直插入烧瓶瓶颈，可见刻度",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "温度计",
            "class_id": "",
            "kind": "称量与测量",
            "bbox": [],
            "observation": "细长玻璃温度计竖直插入烧瓶瓶颈，可见刻度",
            "inference": ""
          },
          {
            "name": "加热板",
            "category": "加热与温控",
            "confidence": 0.9,
            "location": "画面中央下方",
            "evidence": "黑色方形底座，顶部圆形加热盘承托圆底烧瓶，侧面可见红色旋钮和绿色指示部件",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "可能为磁力搅拌加热板，但未见明显搅拌功能标识",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "加热板",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "黑色方形底座，顶部圆形加热盘承托圆底烧瓶，侧面可见红色旋钮和绿色指示部件",
            "inference": "",
            "active": true,
            "hazard_class": "heat",
            "identity_source": "vlm",
            "material": "金属/塑料",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.95,
            "location": "画面左下方，加热板左侧",
            "evidence": "半透明塑料量筒，带刻度，竖直放置于台面，紧邻加热板",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "半透明塑料量筒，带刻度，竖直放置于台面，紧邻加热板",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "洗瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "画面左下方量筒左侧",
            "evidence": "半透明塑料瓶，带白色尖嘴瓶盖，瓶内为深色液体，位于加热板旁台面",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶内液体颜色不能用于判断试剂名称",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "洗瓶",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "半透明塑料瓶，带白色尖嘴瓶盖，瓶内为深色液体，位于加热板旁台面",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "塑料",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.5,
            "location": "画面右上方架子上的另一白色塑料瓶",
            "evidence": "洗瓶内装有深色液体，但瓶身无清晰可读标签；白色塑料瓶带红色瓶盖，瓶身有标签但文字模糊不可读；白色塑料瓶带红色瓶盖，瓶身有蓝色标签但文字不可读",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不清，无法确认试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "洗瓶内装有深色液体，但瓶身无清晰可读标签；白色塑料瓶带红色瓶盖，瓶身有标签但文字模糊不可读；白色塑料瓶带红色瓶盖，瓶身有蓝色标签但文字不可读",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "画面右侧",
            "evidence": "灰色大型箱式设备，正面贴有白色标签，标签文字模糊不可读；白色管状设备及连接软管，部分被遮挡",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观不完整，无法确认具体仪器类型；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "灰色大型箱式设备，正面贴有白色标签，标签文字模糊不可读；白色管状设备及连接软管，部分被遮挡",
            "inference": ""
          },
          {
            "name": "橡胶管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.85,
            "location": "画面中央至右侧",
            "evidence": "白色软管连接圆底烧瓶侧口并延伸至右侧设备",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "橡胶管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "白色软管连接圆底烧瓶侧口并延伸至右侧设备",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.6,
            "location": "画面中央后方",
            "evidence": "可见金属支架结构，部分被烧瓶和加热装置遮挡",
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
            "observation": "可见金属支架结构，部分被烧瓶和加热装置遮挡",
            "inference": ""
          },
          {
            "id": "纸巾",
            "kind": "flammable",
            "name": "纸巾",
            "category": "通用工具与耗材",
            "confidence": 0.9,
            "location": "画面下方前景，加热板前方台面",
            "evidence": "白色带蓝色印花的纸巾/擦拭纸，位于加热板前方台面",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "白色带蓝色印花的纸巾/擦拭纸，位于加热板前方台面",
            "inference": ""
          },
          {
            "id": "纸箱",
            "kind": "flammable",
            "name": "纸箱",
            "category": "通用工具与耗材",
            "confidence": 0.85,
            "location": "画面右上方架子及后方",
            "evidence": "多个棕色纸箱堆放在后方架子上，位于加热装置后上方",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸板",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "多个棕色纸箱堆放在后方架子上，位于加热装置后上方",
            "inference": ""
          },
          {
            "id": "铝箔",
            "kind": "other",
            "name": "铝箔",
            "category": "通用工具与耗材",
            "confidence": 0.8,
            "location": "画面左下前景",
            "evidence": "台面前景可见皱褶的银色铝箔",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm",
            "material": "金属",
            "near_heat": false,
            "touching": false,
            "source": "vlm",
            "class_id": "",
            "bbox": [],
            "observation": "台面前景可见皱褶的银色铝箔",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "加热板",
            "right_id": "量筒",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.85
          },
          {
            "left_id": "加热板",
            "right_id": "洗瓶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          },
          {
            "left_id": "加热板",
            "right_id": "纸巾",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": true,
            "confidence": 0.8
          },
          {
            "left_id": "加热板",
            "right_id": "纸箱",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": false,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.7
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "台面电线",
            "kind": "cable",
            "location": "画面右侧及加热板周围台面",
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
        "ppe_checks": [],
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
            "placement": "右上方架子",
            "confidence": 0.5
          }
        ],
        "zones": {
          "加热板": "实验台面",
          "圆底烧瓶": "实验台面",
          "量筒": "实验台面",
          "洗瓶": "实验台面",
          "纸巾": "实验台面",
          "纸箱": "后方架子",
          "其他仪器": "实验台面右侧"
        },
        "scene_zone": "实验台面",
        "source_image": "synth_flammable_near_heat_03.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_03.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物纸巾相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "纸巾",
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
                "directly_adjacent": true
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "纸巾",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面下方前景，加热板前方台面",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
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
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "纸箱",
                "kind": "flammable"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": false,
                "protective_barrier": false,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "纸箱",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面右上方架子及后方",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.8,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物洗瓶相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "洗瓶",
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
              "source": "vlm",
              "value": {
                "name": "洗瓶",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面左下方量筒左侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.85,
          "status": "confirmed",
          "evidence": "工作中的加热板与已确认易燃/可燃物量筒相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "vlm",
              "value": {
                "name": "加热板",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "vlm",
              "value": {
                "name": "量筒",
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
                "directly_adjacent": true
              }
            },
            {
              "fact": "化学身份",
              "source": "vlm",
              "value": {
                "name": "量筒",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "画面左下方，加热板左侧",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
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
                "location": "画面右上方架子上的另一白色塑料瓶"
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
          "location": "画面右上方架子上的另一白色塑料瓶",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_03.jpg"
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
                "id": "台面电线",
                "kind": "cable",
                "location": "画面右侧及加热板周围台面",
                "confidence": 0.8,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false
              }
            }
          ],
          "location": "画面右侧及加热板周围台面",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_03.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
