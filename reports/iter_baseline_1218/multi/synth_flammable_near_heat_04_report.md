# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 01:38:34
- 处理耗时：25621 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：3（其中高风险 0）
- 状态分布：rejected 1，uncertain 2
- 等级分布：uncertain 3
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：后方金属架及右侧台面 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.55 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.35
- 位置 / 来源帧：后方金属架上的多个瓶内 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.35 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 19 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料桶 | 其他仪器 | 0.80 | 通风橱右侧实验台上 | synth_flammable_near_heat_04.jpg | 大型半透明白色塑料桶，带提手和白色瓶盖，桶身有红色标签区域。 |
| 实验台 | 其他仪器 | 0.80 | 画面下方及右侧 | synth_flammable_near_heat_04.jpg | 白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张。 |
| 金属置物架 | 其他仪器 | 0.75 | 画面后方 | synth_flammable_near_heat_04.jpg | 多层深色金属架，放置玻璃器皿和瓶罐。 |
| 纸张 | 其他仪器 | 0.70 | 通风橱右侧台面 | synth_flammable_near_heat_04.jpg | 一叠白色纸张，上面有打印文字，旁边有笔。 |
| 笔 | 其他仪器 | 0.65 | 通风橱右侧纸张上 | synth_flammable_near_heat_04.jpg | 细长笔状物横放在纸张上。 |
| 抹布 | 其他仪器 | 0.60 | 通风橱右侧台面、纸张下方 | synth_flammable_near_heat_04.jpg | 灰褐色布状物，褶皱堆放。 |
| 试剂瓶 | 其他仪器 | 0.55 | 后方金属架及右侧台面 | synth_flammable_near_heat_04.jpg | 可见多个带盖的透明或半透明瓶体。 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 通风橱 | 安全与应急 | 0.72 | 画面左侧至中央的实验台上 | synth_flammable_near_heat_04.jpg | 带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置和点燃的灯，前窗处于开启状态。 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.90 | 通风橱内左下方 | synth_flammable_near_heat_04.jpg | 透明球形瓶体，瓶颈向上连接竖直玻璃管，瓶内可见蓝色液体。 |
| 冷凝管 | 玻璃与塑料器皿 | 0.78 | 通风橱内左侧，圆底烧瓶上方 | synth_flammable_near_heat_04.jpg | 竖直放置的透明玻璃管，内部可见螺旋状或球状结构，下端与烧瓶连接。 |
| 样品瓶 | 玻璃与塑料器皿 | 0.55 | 后方金属架上层及中层 | synth_flammable_near_heat_04.jpg | 架上可见多个小型透明玻璃瓶和容器，部分带瓶盖。 |
| 量筒 | 玻璃与塑料器皿 | 0.50 | 后方金属架上层 | synth_flammable_near_heat_04.jpg | 可见细长透明玻璃容器，部分带刻度状标记。 |
| 烧杯 | 玻璃与塑料器皿 | 0.45 | 后方金属架及右侧台面 | synth_flammable_near_heat_04.jpg | 可见若干透明圆柱形容器，部分带倾倒口状边缘。 |
| 铁架台 | 通用工具与耗材 | 0.75 | 通风橱内左侧玻璃装置后方 | synth_flammable_near_heat_04.jpg | 可见竖直金属杆及支撑玻璃装置的夹持结构。 |

### 试剂（仅标签 / 登记表确认）

- **乙醇**｜标签：乙醇｜置信度 0.68｜登记号 item_001

### 未确认试剂容器

- 后方金属架上的多个瓶内：标签不清或距离过远，无法确认试剂名称。；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Residue**｜置信度 0.27｜来源帧：synth_flammable_near_heat_04.jpg
- **Empty**｜置信度 0.25｜来源帧：synth_flammable_near_heat_04.jpg

## 试剂/物品登记表命中

- 乙醇（liquid）｜危害类别：flammable｜存放：试剂柜A-1｜备注：易燃，闪点约 13 ℃，易挥发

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
- **场景感知 Agent**（15085 ms）：一次 VLM 获取结构化事实，规则候选 3 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大塑料桶标签区域，确认是否有可读文字或 GHS 标识。）
- **风险分析 Agent**：保留规则状态与等级 3 个
- **证据复核 Agent**：确认 0 个，不确定 2 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
            "evidence": "带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置和点燃的灯，前窗处于开启状态。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观类似通风橱或带透明罩的防护柜，无法确认其具体型号及是否具备排风功能。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置和点燃的灯，前窗处于开启状态。",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "通风橱内左下方",
            "evidence": "透明球形瓶体，瓶颈向上连接竖直玻璃管，瓶内可见蓝色液体。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶内蓝色液体不能据此判断试剂名称。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明球形瓶体，瓶颈向上连接竖直玻璃管，瓶内可见蓝色液体。",
            "inference": ""
          },
          {
            "name": "冷凝管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.78,
            "location": "通风橱内左侧，圆底烧瓶上方",
            "evidence": "竖直放置的透明玻璃管，内部可见螺旋状或球状结构，下端与烧瓶连接。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "可见螺旋状内管，可能是球形冷凝管或类似冷凝装置，具体类型无法完全确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "冷凝管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "竖直放置的透明玻璃管，内部可见螺旋状或球状结构，下端与烧瓶连接。",
            "inference": ""
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.75,
            "location": "通风橱内左侧玻璃装置后方",
            "evidence": "可见竖直金属杆及支撑玻璃装置的夹持结构。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被玻璃装置和柜体遮挡。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "可见竖直金属杆及支撑玻璃装置的夹持结构。",
            "inference": ""
          },
          {
            "name": "乙醇",
            "category": "热源",
            "confidence": 0.68,
            "location": "通风橱内中央偏右",
            "evidence": "小型金属灯体上方有明亮火焰，位于玻璃装置右侧；登记表标签为乙醇。",
            "source": "inventory",
            "label_text": "乙醇",
            "inventory_id": "item_001",
            "uncertainty": "灯体被遮挡且外观较暗，无法完全排除其他小型燃烧灯。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "乙醇",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "小型金属灯体上方有明亮火焰，位于玻璃装置右侧；登记表标签为乙醇。",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "identity_source": "inventory",
            "material": "金属灯体",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "塑料桶",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "通风橱右侧实验台上",
            "evidence": "大型半透明白色塑料桶，带提手和白色瓶盖，桶身有红色标签区域；标签文字不可辨认，桶内物质不能确认。",
            "source": "unknown",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签文字不可辨认，不能确认桶内物质。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料桶",
            "class_id": "",
            "kind": "flammable_or_combustible",
            "bbox": [],
            "observation": "大型半透明白色塑料桶，带提手和白色瓶盖，桶身有红色标签区域；标签文字不可辨认，桶内物质不能确认。",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "unknown",
            "material": "塑料",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.35,
            "location": "后方金属架上的多个瓶内",
            "evidence": "桶身可见红色标签区域，但文字无法辨认。；烧瓶内可见蓝色液体，但无清晰标签。；绿色容器带白色盖子，仅部分进入画面，无清晰标签。；瓶体可见但标签文字无法辨认。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清或距离过远，无法确认试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "桶身可见红色标签区域，但文字无法辨认。；烧瓶内可见蓝色液体，但无清晰标签。；绿色容器带白色盖子，仅部分进入画面，无清晰标签。；瓶体可见但标签文字无法辨认。",
            "inference": ""
          },
          {
            "name": "样品瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.55,
            "location": "后方金属架上层及中层",
            "evidence": "架上可见多个小型透明玻璃瓶和容器，部分带瓶盖。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远且光线较暗，具体瓶型及数量无法逐一确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "样品瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "架上可见多个小型透明玻璃瓶和容器，部分带瓶盖。",
            "inference": ""
          },
          {
            "name": "量筒",
            "category": "玻璃与塑料器皿",
            "confidence": 0.5,
            "location": "后方金属架上层",
            "evidence": "可见细长透明玻璃容器，部分带刻度状标记。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "被架体和其他玻璃器皿遮挡，无法确认具体规格。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "量筒",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "可见细长透明玻璃容器，部分带刻度状标记。",
            "inference": ""
          },
          {
            "name": "烧杯",
            "category": "玻璃与塑料器皿",
            "confidence": 0.45,
            "location": "后方金属架及右侧台面",
            "evidence": "可见若干透明圆柱形容器，部分带倾倒口状边缘。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远、遮挡较多，无法逐一确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "烧杯",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "可见若干透明圆柱形容器，部分带倾倒口状边缘。",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "后方金属架及右侧台面",
            "evidence": "可见多个带盖的透明或半透明瓶体。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不可辨认，不能确认瓶内试剂。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见多个带盖的透明或半透明瓶体。",
            "inference": ""
          },
          {
            "name": "实验台",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面下方及右侧",
            "evidence": "白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "属于实验室家具，非仪器。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验台",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色台面，下方有柜体，台面上放置通风橱、塑料桶和纸张。",
            "inference": ""
          },
          {
            "name": "金属置物架",
            "category": "其他仪器",
            "confidence": 0.75,
            "location": "画面后方",
            "evidence": "多层深色金属架，放置玻璃器皿和瓶罐。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "属于实验室家具，非仪器。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "金属置物架",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多层深色金属架，放置玻璃器皿和瓶罐。",
            "inference": ""
          },
          {
            "name": "纸张",
            "category": "其他仪器",
            "confidence": 0.7,
            "location": "通风橱右侧台面",
            "evidence": "一叠白色纸张，上面有打印文字，旁边有笔。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "文字不可辨认，无法确认是否为实验记录。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "纸张",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "一叠白色纸张，上面有打印文字，旁边有笔。",
            "inference": ""
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.65,
            "location": "通风橱右侧纸张上",
            "evidence": "细长笔状物横放在纸张上。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "具体类型无法确认。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "笔",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "细长笔状物横放在纸张上。",
            "inference": ""
          },
          {
            "name": "抹布",
            "category": "其他仪器",
            "confidence": 0.6,
            "location": "通风橱右侧台面、纸张下方",
            "evidence": "灰褐色布状物，褶皱堆放。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "无法确认材质和用途。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "抹布",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "灰褐色布状物，褶皱堆放。",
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
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.72
          },
          {
            "left_id": "乙醇",
            "right_id": "纸张",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": true,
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
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.68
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
        "reagent_checks": [
          {
            "item_id": "乙醇",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "乙醇",
            "open": false,
            "sealed": false,
            "placement": "通风橱内中央偏右",
            "confidence": 0.68
          },
          {
            "item_id": "塑料桶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "通风橱右侧实验台上",
            "confidence": 0.8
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
            "placement": "后方金属架上的多个瓶内",
            "confidence": 0.35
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
            "placement": "后方金属架及右侧台面",
            "confidence": 0.55
          }
        ],
        "zones": {
          "通风橱": "通风橱内",
          "圆底烧瓶": "通风橱内",
          "冷凝管": "通风橱内",
          "铁架台": "通风橱内",
          "乙醇": "通风橱内",
          "塑料桶": "实验台面",
          "纸张": "实验台面",
          "笔": "实验台面",
          "抹布": "实验台面",
          "金属置物架": "后方储物区",
          "样品瓶": "后方储物区",
          "量筒": "后方储物区",
          "烧杯": "后方储物区",
          "试剂瓶": "后方储物区",
          "未确认试剂": "后方储物区"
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
          "severity": "uncertain",
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "两者之间存在有效防火隔挡",
          "evidence_chain": [
            {
              "fact": "热源",
              "source": "inventory",
              "value": {
                "name": "乙醇",
                "active": true
              }
            },
            {
              "fact": "候选易燃物",
              "source": "unknown",
              "value": {
                "name": "塑料桶",
                "kind": "flammable_or_combustible"
              }
            },
            {
              "fact": "距离与空间关系",
              "source": "structured_fact",
              "value": {
                "distance_cm": null,
                "distance_verified": false,
                "same_surface": true,
                "protective_barrier": true,
                "touching": false,
                "directly_adjacent": false
              }
            },
            {
              "fact": "化学身份",
              "source": "unknown",
              "value": {
                "name": "塑料桶",
                "hazard_class": "unknown",
                "source": "unknown",
                "verified": false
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
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "后方金属架上的多个瓶内"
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
                "confidence": 0.35
              }
            }
          ],
          "location": "后方金属架上的多个瓶内",
          "uncertainty": "置信度 0.35 低于阈值",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_flammable_near_heat_04.jpg"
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
                "location": "后方金属架及右侧台面"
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
          "location": "后方金属架及右侧台面",
          "uncertainty": "置信度 0.55 低于阈值",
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
