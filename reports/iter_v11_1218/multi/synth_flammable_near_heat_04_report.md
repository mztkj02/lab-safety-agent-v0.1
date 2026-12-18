# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:13:53
- 处理耗时：9884 ms
- 模型调用：2 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 3）
- 状态分布：confirmed 3，uncertain 1
- 等级分布：high 3，uncertain 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：通风橱右侧台面 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的酒精灯与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 2. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：通风橱右侧台面、纸张下方 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的酒精灯与已确认易燃/可燃物抹布相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 3. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：通风橱右侧实验台上 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的酒精灯与已确认易燃/可燃物塑料桶相距 直接接触/紧贴，同台面且无有效防火隔挡
- 建议：立即停止加热并移开易燃物，按实验室火灾应急流程处理。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-FLAMMABLE-HEAT-001']；案例 ['case_1795944757711', 'case_1795944757711']
- 规则 ID：RR-FLAMMABLE-HEAT-001

### 4. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.35
- 位置 / 来源帧：画面右侧后方实验台上的瓶装容器 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 15 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料桶 | 其他仪器 | 0.70 | 通风橱右侧实验台上 | synth_flammable_near_heat_04.jpg | 大型半透明白色塑料桶，带提手和瓶盖，桶内似有液体 |
| 实验台 | 其他仪器 | 0.65 | 画面下方及右侧 | synth_flammable_near_heat_04.jpg | 白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张 |
| 纸张 | 其他仪器 | 0.60 | 通风橱右侧台面 | synth_flammable_near_heat_04.jpg | 一叠白色纸张，上面有打印文字，旁边有笔 |
| 其他仪器 | 其他仪器 | 0.55 | 画面后方金属货架上 | synth_flammable_near_heat_04.jpg | 货架上摆放多件玻璃仪器和容器，包括竖直玻璃管、瓶状器皿及金属架结构，但多数被遮挡或距离较远 |
| 笔 | 其他仪器 | 0.55 | 通风橱右侧纸张上 | synth_flammable_near_heat_04.jpg | 细长笔状物横放在纸张上 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 抹布 | 其他仪器 | 0.50 | 通风橱右侧台面、纸张下方 | synth_flammable_near_heat_04.jpg | 灰褐色布状物，褶皱堆放 |
| 绿色容器 | 其他仪器 | 0.45 | 画面左下角 | synth_flammable_near_heat_04.jpg | 绿色圆柱形容器，顶部有白色盖子，仅部分入镜 |
| 通风橱 | 安全与应急 | 0.72 | 画面左侧至中央的实验台上 | synth_flammable_near_heat_04.jpg | 带倾斜透明前窗和黑色框架的柜体，内部可见实验装置，前窗处于开启状态 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.90 | 通风橱内部左下方 | synth_flammable_near_heat_04.jpg | 透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃装置，瓶内有蓝色液体 |
| 球形冷凝管 | 玻璃与塑料器皿 | 0.78 | 通风橱内部，圆底烧瓶上方 | synth_flammable_near_heat_04.jpg | 竖直玻璃管，内部可见连续球泡状结构，与下方烧瓶连接 |
| 铁架台 | 通用工具与耗材 | 0.75 | 通风橱内部及后方 | synth_flammable_near_heat_04.jpg | 可见金属立杆和支撑结构，用于固定玻璃装置 |

### 试剂（仅标签 / 登记表确认）

- **乙醇**｜标签：乙醇｜置信度 0.82｜登记号 item_001

### 未确认试剂容器

- 画面右侧后方实验台上的瓶装容器：无法确认标签文字，不能确定试剂名称；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 试剂/物品登记表命中

- 乙醇（liquid）｜危害类别：flammable｜存放：试剂柜A-1｜备注：易燃，闪点约 13 ℃，易挥发

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（3906 ms）：一次 VLM 获取结构化事实，规则候选 4 个，工具调用 0 次
- **风险分析 Agent**（1 ms）：保留规则状态与等级 4 个
- **证据复核 Agent**：确认 3 个，不确定 1 个，驳回误报 0 个，无意见分歧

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
      "frame": "synth_flammable_near_heat_04.jpg",
      "facts": {
        "items": [
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.532,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              41.4,
              10.6,
              857.7,
              1260.3
            ],
            "id": "biosafety_cabinet",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              41.4,
              10.6,
              857.7,
              1260.3
            ],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          },
          {
            "name": "通风橱",
            "category": "安全与应急",
            "confidence": 0.72,
            "location": "画面左侧至中央的实验台上",
            "evidence": "带倾斜透明前窗和黑色框架的柜体，内部可见实验装置，前窗处于开启状态",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观类似通风橱或局部排风罩，但未见清晰标识，无法完全确认其类型",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "带倾斜透明前窗和黑色框架的柜体，内部可见实验装置，前窗处于开启状态",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "通风橱内部左下方",
            "evidence": "透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃装置，瓶内有蓝色液体",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶内液体颜色不作为试剂判断依据",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃装置，瓶内有蓝色液体",
            "inference": ""
          },
          {
            "name": "球形冷凝管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.78,
            "location": "通风橱内部，圆底烧瓶上方",
            "evidence": "竖直玻璃管，内部可见连续球泡状结构，与下方烧瓶连接",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "玻璃反光和遮挡使接口细节不完全清晰",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "球形冷凝管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "竖直玻璃管，内部可见连续球泡状结构，与下方烧瓶连接",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.75,
            "location": "通风橱内部及后方",
            "evidence": "可见金属立杆和支撑结构，用于固定玻璃装置",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被玻璃装置和柜体遮挡",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "可见金属立杆和支撑结构，用于固定玻璃装置",
            "inference": ""
          },
          {
            "name": "酒精灯",
            "category": "热源",
            "confidence": 0.82,
            "location": "通风橱内部右侧台面",
            "evidence": "小型金属灯体，顶部有燃烧的灯芯火焰；登记表标签文字为“乙醇”，按设备名酒精灯上报热源",
            "source": "inventory",
            "label_text": "乙醇",
            "inventory_id": "item_001",
            "uncertainty": "灯体部分被柜框遮挡，但火焰和灯芯结构可见",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "乙醇",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "小型金属灯体，顶部有燃烧的灯芯火焰；登记表标签文字为“乙醇”，按设备名酒精灯上报热源",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "identity_source": "inventory",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "塑料桶",
            "category": "易燃/可燃物",
            "confidence": 0.7,
            "location": "通风橱右侧实验台上",
            "evidence": "大型半透明白色塑料桶，带提手和瓶盖，桶内似有液体；桶身标签不可辨认",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "词表无对应名称；桶身标签不可辨认，不能确认用途或内容物；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料桶",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "大型半透明白色塑料桶，带提手和瓶盖，桶内似有液体；桶身标签不可辨认",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.35,
            "location": "画面右侧后方实验台上的瓶装容器",
            "evidence": "桶内可见液体，但桶身标签被遮挡或不可读；烧瓶内有蓝色液体，但无清晰标签；可见多个瓶状容器，但标签模糊或被遮挡",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认标签文字，不能确定试剂名称；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "桶内可见液体，但桶身标签被遮挡或不可读；烧瓶内有蓝色液体，但无清晰标签；可见多个瓶状容器，但标签模糊或被遮挡",
            "inference": ""
          },
          {
            "name": "其他仪器",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "画面后方金属货架上",
            "evidence": "货架上摆放多件玻璃仪器和容器，包括竖直玻璃管、瓶状器皿及金属架结构，但多数被遮挡或距离较远",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "具体仪器类型无法逐一确认；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "其他仪器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "货架上摆放多件玻璃仪器和容器，包括竖直玻璃管、瓶状器皿及金属架结构，但多数被遮挡或距离较远",
            "inference": ""
          },
          {
            "name": "实验台",
            "category": "其他仪器",
            "confidence": 0.65,
            "location": "画面下方及右侧",
            "evidence": "白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "词表无对应名称，作为实验室设施补充；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验台",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张",
            "inference": ""
          },
          {
            "name": "纸张",
            "category": "易燃/可燃物",
            "confidence": 0.6,
            "location": "通风橱右侧台面",
            "evidence": "一叠白色纸张，上面有打印文字，旁边有笔",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "文字不可辨认，无法确认是否为实验记录或登记表；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "纸张",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "一叠白色纸张，上面有打印文字，旁边有笔",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "纸",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "通风橱右侧纸张上",
            "evidence": "细长笔状物横放在纸张上",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "仅能确认外观为笔，具体类型不明；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "笔",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "细长笔状物横放在纸张上",
            "inference": ""
          },
          {
            "name": "抹布",
            "category": "易燃/可燃物",
            "confidence": 0.5,
            "location": "通风橱右侧台面、纸张下方",
            "evidence": "灰褐色布状物，褶皱堆放",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "词表无对应名称，外观类似抹布或清洁布；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "抹布",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "灰褐色布状物，褶皱堆放",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "unknown",
            "material": "织物",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "绿色容器",
            "category": "其他仪器",
            "confidence": 0.45,
            "location": "画面左下角",
            "evidence": "绿色圆柱形容器，顶部有白色盖子，仅部分入镜",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器类型和用途无法确认，标签不可见；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "绿色容器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "绿色圆柱形容器，顶部有白色盖子，仅部分入镜",
            "inference": ""
          }
        ],
        "relations": [
          {
            "left_id": "乙醇",
            "right_id": "塑料桶",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.7
          },
          {
            "left_id": "乙醇",
            "right_id": "纸张",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.7
          },
          {
            "left_id": "乙醇",
            "right_id": "抹布",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.65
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
        "ppe_checks": [],
        "reagent_checks": [],
        "zones": {
          "通风橱": "fume_hood",
          "圆底烧瓶": "fume_hood",
          "球形冷凝管": "fume_hood",
          "铁架台": "fume_hood",
          "乙醇": "fume_hood",
          "塑料桶": "bench",
          "纸张": "bench",
          "笔": "bench",
          "抹布": "bench",
          "实验台": "bench",
          "其他仪器": "shelf",
          "绿色容器": "bench"
        },
        "scene_zone": "chemistry_lab",
        "source_image": "synth_flammable_near_heat_04.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_flammable_near_heat_04.jpg",
      "findings": [
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "工作中的酒精灯与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "inventory",
              "value": {
                "name": "酒精灯",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "unknown",
              "value": {
                "name": "纸张",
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
              "source": "unknown",
              "value": {
                "name": "纸张",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "通风橱右侧台面",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "工作中的酒精灯与已确认易燃/可燃物抹布相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "inventory",
              "value": {
                "name": "酒精灯",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "unknown",
              "value": {
                "name": "抹布",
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
              "source": "unknown",
              "value": {
                "name": "抹布",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "通风橱右侧台面、纸张下方",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg"
        },
        {
          "risk_type": "flammable_near_heat",
          "rule_id": "RR-FLAMMABLE-HEAT-001",
          "matched_rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "severity": "high",
          "confidence": 0.72,
          "status": "confirmed",
          "evidence": "工作中的酒精灯与已确认易燃/可燃物塑料桶相距 直接接触/紧贴，同台面且无有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "inventory",
              "value": {
                "name": "酒精灯",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "unknown",
              "value": {
                "name": "塑料桶",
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
              "source": "unknown",
              "value": {
                "name": "塑料桶",
                "hazard_class": "combustible",
                "source": "unknown",
                "verified": true
              }
            }
          ],
          "location": "通风橱右侧实验台上",
          "uncertainty": "",
          "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
          "rule_ids": [
            "RR-FLAMMABLE-HEAT-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_flammable_near_heat_04.jpg"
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
                "location": "画面右侧后方实验台上的瓶装容器"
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
          "location": "画面右侧后方实验台上的瓶装容器",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_04.jpg"
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
