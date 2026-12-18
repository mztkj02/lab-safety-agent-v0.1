# 安全分析报告：synth_flammable_near_heat_04

- 输入：`D:\工科导论项目\lab-safety-agent-v0.1-1211noon\data\synth\synth_flammable_near_heat_04.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-18 05:22:26
- 处理耗时：17594 ms
- 模型调用：3 次｜工具调用：1 次

## 结论概览

- 风险条目：5（其中高风险 3）
- 状态分布：confirmed 3，uncertain 2
- 等级分布：high 3，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. flammable_near_heat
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

### 2. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.72
- 位置 / 来源帧：通风橱右侧台面上 / unknown
- 时间维度：单帧图像输入
- 证据：工作中的酒精灯与已确认易燃/可燃物纸张相距 直接接触/紧贴，同台面且无有效防火隔挡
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
- 置信度：0.45
- 位置 / 来源帧：画面右后方实验台及架子上 / unknown
- 时间维度：单帧图像输入
- 证据：标签预检查置信度不足，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：置信度 0.45 低于阈值；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

### 5. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.35
- 位置 / 来源帧：画面右后方实验台上的瓶状容器内 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态来自通用 VLM 或非专用预检查，不能确认标签问题
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要逐容器 label_precheck，不接受自由文本结论；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 18 项物品；OCR 完成，读取 0 个文本块，确认 0 种试剂

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 实验台 | 其他仪器 | 0.80 | 画面下方及右侧 | synth_flammable_near_heat_04.jpg | 白色台面沿画面下方延伸至右侧，台面上放置通风橱、塑料桶和纸张。 |
| 塑料桶 | 其他仪器 | 0.75 | 通风橱右侧实验台上 | synth_flammable_near_heat_04.jpg | 大型半透明白色塑料桶，带提手和瓶口，桶内似有液体。 |
| 纸张 | 其他仪器 | 0.70 | 通风橱右侧台面上 | synth_flammable_near_heat_04.jpg | 一叠白色纸张，上面有打印文字，旁边放有笔。 |
| 笔 | 其他仪器 | 0.65 | 通风橱右侧纸张上 | synth_flammable_near_heat_04.jpg | 纸张上方横放一支浅色笔状物。 |
| 试剂瓶 | 其他仪器 | 0.62 | 画面右后方实验台及架子上 | synth_flammable_near_heat_04.jpg | 可见多个瓶状容器，部分带瓶盖，位于实验台和后方架子上。 |
| 抹布 | 其他仪器 | 0.60 | 通风橱右侧台面、纸张下方 | synth_flammable_near_heat_04.jpg | 一团灰褐色布状物，位于纸张和台面之间。 |
| 带盖容器 | 其他仪器 | 0.55 | 画面左下角前景 | synth_flammable_near_heat_04.jpg | 绿色圆柱形容器，顶部有白色盖子，仅部分入镜。 |
| 玻璃器皿 | 其他仪器 | 0.55 | 画面后方金属架各层 | synth_flammable_near_heat_04.jpg | 架上摆放多件透明玻璃容器和管状器皿，部分呈瓶、管或漏斗状。 |
| biosafety_cabinet | 其他仪器 | 0.53 | 画面(50%,50%) | synth_flammable_near_heat_04.jpg | YOLO 检测到 biosafety_cabinet |
| 通风橱 | 安全与应急 | 0.72 | 画面左侧至中央的实验台上 | synth_flammable_near_heat_04.jpg | 带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置与点燃的灯，前窗可开启。 |
| 圆底烧瓶 | 玻璃与塑料器皿 | 0.90 | 通风橱内左下方 | synth_flammable_near_heat_04.jpg | 透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃管件，瓶内有蓝色液体。 |
| 球形冷凝管 | 玻璃与塑料器皿 | 0.78 | 通风橱内左侧，圆底烧瓶上方 | synth_flammable_near_heat_04.jpg | 竖直玻璃管件，内部可见连续球泡状结构，上下与玻璃装置连接。 |
| 玻璃导管 | 玻璃与塑料器皿 | 0.70 | 通风橱内左侧玻璃装置周围 | synth_flammable_near_heat_04.jpg | 多段透明细玻璃管与竖直玻璃器皿相连或位于其旁。 |
| 铁架台 | 通用工具与耗材 | 0.68 | 通风橱内玻璃装置后方及右侧 | synth_flammable_near_heat_04.jpg | 可见竖直金属杆和底部支撑结构，用于支撑玻璃装置。 |
| 铁夹 | 通用工具与耗材 | 0.55 | 通风橱内玻璃装置附近 | synth_flammable_near_heat_04.jpg | 玻璃装置旁可见金属夹持部件，但轮廓不完整。 |

### 试剂（仅标签 / 登记表确认）

- **乙醇**｜标签：乙醇｜置信度 0.82｜登记号 item_001

### 未确认试剂容器

- 画面右后方实验台上的瓶状容器内：标签不清或不可见，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认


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
- **场景感知 Agent**（9282 ms）：一次 VLM 获取结构化事实，规则候选 5 个，工具调用 1 次
  - 工具调用：crop_region → 成功（申请理由：放大右后方实验台及架子上的瓶状容器，确认是否有可读标签、GHS 标识及容器状态。）
- **风险分析 Agent**（1 ms）：保留规则状态与等级 5 个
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
            "evidence": "带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置与点燃的灯，前窗可开启。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "外观更像带透明罩的通风柜或局部排风罩，具体型号与排风功能无法确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "通风橱",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [],
            "observation": "带倾斜透明前窗和黑色框架的柜体，内部放置玻璃装置与点燃的灯，前窗可开启。",
            "inference": ""
          },
          {
            "name": "圆底烧瓶",
            "category": "玻璃与塑料器皿",
            "confidence": 0.9,
            "location": "通风橱内左下方",
            "evidence": "透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃管件，瓶内有蓝色液体。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "瓶内液体颜色不能用于判断试剂名称。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "圆底烧瓶",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "透明球形瓶体，底部呈圆球状，瓶颈向上连接玻璃管件，瓶内有蓝色液体。",
            "inference": ""
          },
          {
            "name": "球形冷凝管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.78,
            "location": "通风橱内左侧，圆底烧瓶上方",
            "evidence": "竖直玻璃管件，内部可见连续球泡状结构，上下与玻璃装置连接。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分被柜体框架和反光遮挡，连接方式及是否为球形冷凝管不能完全确认。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "球形冷凝管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "竖直玻璃管件，内部可见连续球泡状结构，上下与玻璃装置连接。",
            "inference": ""
          },
          {
            "name": "玻璃导管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.7,
            "location": "通风橱内左侧玻璃装置周围",
            "evidence": "多段透明细玻璃管与竖直玻璃器皿相连或位于其旁。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "部分管件被遮挡，无法逐一确认用途和连接关系。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃导管",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [],
            "observation": "多段透明细玻璃管与竖直玻璃器皿相连或位于其旁。",
            "inference": ""
          },
          {
            "name": "酒精灯",
            "category": "热源",
            "confidence": 0.82,
            "location": "通风橱内中央偏右",
            "evidence": "小型金属灯体上方有明亮火焰，位于玻璃装置右侧；登记表标签文字为“乙醇”。",
            "source": "inventory",
            "label_text": "乙醇",
            "inventory_id": "item_001",
            "uncertainty": "灯体细节较暗，不能完全排除其他小型燃烧灯。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "乙醇",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "小型金属灯体上方有明亮火焰，位于玻璃装置右侧；登记表标签文字为“乙醇”。",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "identity_source": "inventory",
            "material": "金属",
            "near_heat": false,
            "touching": false
          },
          {
            "name": "铁架台",
            "category": "通用工具与耗材",
            "confidence": 0.68,
            "location": "通风橱内玻璃装置后方及右侧",
            "evidence": "可见竖直金属杆和底部支撑结构，用于支撑玻璃装置。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "被玻璃器皿和柜体遮挡，夹具与底座细节不清。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁架台",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "可见竖直金属杆和底部支撑结构，用于支撑玻璃装置。",
            "inference": ""
          },
          {
            "name": "铁夹",
            "category": "通用工具与耗材",
            "confidence": 0.55,
            "location": "通风橱内玻璃装置附近",
            "evidence": "玻璃装置旁可见金属夹持部件，但轮廓不完整。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "遮挡和反光严重，无法确认具体夹型。",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "铁夹",
            "class_id": "",
            "kind": "通用工具与耗材",
            "bbox": [],
            "observation": "玻璃装置旁可见金属夹持部件，但轮廓不完整。",
            "inference": ""
          },
          {
            "name": "塑料桶",
            "category": "易燃可燃物",
            "confidence": 0.75,
            "location": "通风橱右侧实验台上",
            "evidence": "大型半透明白色塑料桶，带提手和瓶口，桶内似有液体。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "桶身标签不可辨，不能确认其用途或内容物。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "塑料桶",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "大型半透明白色塑料桶，带提手和瓶口，桶内似有液体。",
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
            "confidence": 0.35,
            "location": "画面右后方实验台上的瓶状容器内",
            "evidence": "桶内可见液体，但桶身没有可清晰读取的标签。；烧瓶内有蓝色液体，但瓶身无可读标签。；可见瓶状容器，但标签文字无法读取。",
            "source": "vlm_unconfirmed",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "标签不清或不可见，不能确认试剂名称。；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "未确认试剂",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "桶内可见液体，但桶身没有可清晰读取的标签。；烧瓶内有蓝色液体，但瓶身无可读标签。；可见瓶状容器，但标签文字无法读取。",
            "inference": ""
          },
          {
            "name": "试剂瓶",
            "category": "其他仪器",
            "confidence": 0.62,
            "location": "画面右后方实验台及架子上",
            "evidence": "可见多个瓶状容器，部分带瓶盖，位于实验台和后方架子上。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离较远且光线暗，瓶体细节和标签不可辨。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "试剂瓶",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "可见多个瓶状容器，部分带瓶盖，位于实验台和后方架子上。",
            "inference": ""
          },
          {
            "name": "玻璃器皿",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "画面后方金属架各层",
            "evidence": "架上摆放多件透明玻璃容器和管状器皿，部分呈瓶、管或漏斗状。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "距离远、遮挡和反光明显，无法逐件确认具体器皿名称。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "玻璃器皿",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "架上摆放多件透明玻璃容器和管状器皿，部分呈瓶、管或漏斗状。",
            "inference": ""
          },
          {
            "name": "实验台",
            "category": "其他仪器",
            "confidence": 0.8,
            "location": "画面下方及右侧",
            "evidence": "白色台面沿画面下方延伸至右侧，台面上放置通风橱、塑料桶和纸张。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "属于实验室基础设施，具体材质和功能无法确认。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "实验台",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色台面沿画面下方延伸至右侧，台面上放置通风橱、塑料桶和纸张。",
            "inference": ""
          },
          {
            "name": "纸张",
            "category": "易燃可燃物",
            "confidence": 0.7,
            "location": "通风橱右侧台面上",
            "evidence": "一叠白色纸张，上面有打印文字，旁边放有笔。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "文字过小且模糊，无法读取内容。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "纸张",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "一叠白色纸张，上面有打印文字，旁边放有笔。",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "纸",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.65,
            "location": "通风橱右侧纸张上",
            "evidence": "纸张上方横放一支浅色笔状物。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "细节不清，无法确认具体类型。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "笔",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "纸张上方横放一支浅色笔状物。",
            "inference": ""
          },
          {
            "name": "抹布",
            "category": "易燃可燃物",
            "confidence": 0.6,
            "location": "通风橱右侧台面、纸张下方",
            "evidence": "一团灰褐色布状物，位于纸张和台面之间。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "材质和用途无法确认。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "抹布",
            "class_id": "",
            "kind": "flammable",
            "bbox": [],
            "observation": "一团灰褐色布状物，位于纸张和台面之间。",
            "inference": "",
            "active": false,
            "hazard_class": "combustible",
            "identity_source": "vlm",
            "material": "织物",
            "near_heat": true,
            "touching": false
          },
          {
            "name": "带盖容器",
            "category": "其他仪器",
            "confidence": 0.55,
            "location": "画面左下角前景",
            "evidence": "绿色圆柱形容器，顶部有白色盖子，仅部分入镜。",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "容器大部分被画面边缘截断，无法确认具体名称和用途。；不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "id": "带盖容器",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "绿色圆柱形容器，顶部有白色盖子，仅部分入镜。",
            "inference": ""
          }
        ],
        "relations": [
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
          },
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
            "item_id": "试剂瓶",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": false,
            "ghs_visible": false,
            "label_text": "",
            "open": null,
            "sealed": null,
            "placement": "画面右后方实验台及架子上",
            "confidence": 0.45
          }
        ],
        "zones": {
          "通风橱": "通风橱内",
          "圆底烧瓶": "通风橱内",
          "球形冷凝管": "通风橱内",
          "玻璃导管": "通风橱内",
          "乙醇": "通风橱内",
          "铁架台": "通风橱内",
          "铁夹": "通风橱内",
          "塑料桶": "实验台面",
          "纸张": "实验台面",
          "笔": "实验台面",
          "抹布": "实验台面",
          "试剂瓶": "后方实验台及架子",
          "玻璃器皿": "后方金属架",
          "带盖容器": "画面左下角前景"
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
              "source": "vlm",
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
              "source": "vlm",
              "value": {
                "name": "抹布",
                "hazard_class": "combustible",
                "source": "vlm",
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
              "source": "vlm",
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
              "source": "vlm",
              "value": {
                "name": "纸张",
                "hazard_class": "combustible",
                "source": "vlm",
                "verified": true
              }
            }
          ],
          "location": "通风橱右侧台面上",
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
              "source": "vlm",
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
              "source": "vlm",
              "value": {
                "name": "塑料桶",
                "hazard_class": "combustible",
                "source": "vlm",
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
                "location": "画面右后方实验台上的瓶状容器内"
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
          "location": "画面右后方实验台上的瓶状容器内",
          "uncertainty": "需要逐容器 label_precheck，不接受自由文本结论",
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
          "confidence": 0.45,
          "status": "uncertain",
          "evidence": "标签预检查置信度不足，不能确认标签问题",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm",
              "value": {
                "name": "试剂瓶",
                "location": "画面右后方实验台及架子上"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": false,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.45
              }
            }
          ],
          "location": "画面右后方实验台及架子上",
          "uncertainty": "置信度 0.45 低于阈值",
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
