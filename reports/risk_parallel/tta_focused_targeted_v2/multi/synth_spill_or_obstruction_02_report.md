# 安全分析报告：synth_spill_or_obstruction_02

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_spill_or_obstruction_02.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 01:37:36
- 处理耗时：31056 ms
- 模型调用：4 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 1）
- 状态分布：confirmed 2，uncertain 2
- 等级分布：high 1，medium 1，uncertain 2
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. spill_or_obstruction
- 等级：high
- 状态：confirmed
- 置信度：1.00
- 位置 / 来源帧：中间过道 / unknown
- 时间维度：单帧图像输入
- 证据：物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：复核说明：通过阈值复核
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：复核未改变规则结论，调度保留确定性规则状态与等级（来源 rules）

### 2. food_or_drink
- 等级：medium
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：synth_spill_or_obstruction_02.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：画面中部金属推车上层可见一个透明塑料瓶，疑似饮料瓶。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FOOD_OR_DRINK']；案例 无
- 规则 ID：FOCUSED-DS-FOOD_OR_DRINK

### 3. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：右侧工作台前方 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 4. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：左侧工作台下方 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 2 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 塑料篮子 | 其他仪器 | 0.99 | 房间右侧墙边 | synth_spill_or_obstruction_02.jpg | 多个塑料篮子叠放在一起 |
| 纸箱 | 其他仪器 | 0.99 | 房间左侧墙边 | synth_spill_or_obstruction_02.jpg | 多个不同大小的纸箱堆放在墙边 |
| fire_blanket | 其他仪器 | 0.42 | 画面(48%,49%) | synth_spill_or_obstruction_02.jpg | YOLO 检测到 fire_blanket |
| 紧急洗眼器 | 安全与应急 | 0.53 | 画面(48%,50%) | synth_spill_or_obstruction_02.jpg | YOLO 检测到 eyewash |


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
- **场景感知 Agent**（12476 ms）：3 次 VLM 获取结构化事实，规则候选 3 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核：1 人，未见明确未佩戴护目镜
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
  "model": "glm-4v-flash",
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
            "name": "紧急洗眼器",
            "category": "安全与应急",
            "confidence": 0.534,
            "location": "画面(48%,50%)",
            "evidence": "YOLO 检测到 eyewash",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              26.6,
              17.6,
              848.7,
              1253.8
            ],
            "bbox_norm_xyxy": [
              0.029327453142227122,
              0.013750000000000002,
              0.9357221609702315,
              0.97953125
            ],
            "instance_id": "inst_32e80060986bdbd4",
            "id": "inst_32e80060986bdbd4",
            "class_id": "",
            "kind": "安全与应急",
            "bbox": [
              26.6,
              17.6,
              848.7,
              1253.8
            ],
            "observation": "YOLO 检测到 eyewash",
            "inference": ""
          },
          {
            "name": "fire_blanket",
            "category": "其他仪器",
            "confidence": 0.418,
            "location": "画面(48%,49%)",
            "evidence": "YOLO 检测到 fire_blanket",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              20.8,
              7.2,
              853.9,
              1242.3
            ],
            "bbox_norm_xyxy": [
              0.022932745314222715,
              0.005625,
              0.9414553472987872,
              0.9705468749999999
            ],
            "instance_id": "inst_1c6e293c7a95023d",
            "id": "inst_1c6e293c7a95023d",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              20.8,
              7.2,
              853.9,
              1242.3
            ],
            "observation": "YOLO 检测到 fire_blanket",
            "inference": ""
          },
          {
            "name": "纸箱",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "房间左侧墙边",
            "evidence": "多个不同大小的纸箱堆放在墙边",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_0eefd2aba9ff88d7",
            "id": "inst_0eefd2aba9ff88d7",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个不同大小的纸箱堆放在墙边",
            "inference": ""
          },
          {
            "name": "塑料篮子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "房间右侧墙边",
            "evidence": "多个塑料篮子叠放在一起",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_aea95b6af5a20a30",
            "id": "inst_aea95b6af5a20a30",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个塑料篮子叠放在一起",
            "inference": ""
          },
          {
            "name": "纸箱",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "房间左侧墙边",
            "evidence": "多个不同大小的纸箱堆放在墙边",
            "source": "vlm",
            "id": "纸箱",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个不同大小的纸箱堆放在墙边",
            "inference": ""
          },
          {
            "name": "塑料篮子",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "房间右侧墙边",
            "evidence": "多个塑料篮子叠放在一起",
            "source": "vlm",
            "id": "塑料篮子",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "多个塑料篮子叠放在一起",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "box1",
            "kind": "纸箱",
            "location": "左侧工作台下方",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "box2",
            "kind": "纸箱",
            "location": "中间过道",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "crate1",
            "kind": "塑料筐",
            "location": "右侧工作台前方",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": false,
            "blocks_exit": false,
            "source": "obstruction_precheck"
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室内部，地面和墙壁上有许多杂物，如纸箱、塑料篮子和各种设备。",
        "reagent_rechecked": false,
        "source_image": "synth_spill_or_obstruction_02.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_spill_or_obstruction_02.jpg",
      "findings": [
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-OBSTRUCTION-001",
          "matched_rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "severity": "high",
          "confidence": 1.0,
          "status": "confirmed",
          "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "box2",
                "kind": "纸箱",
                "location": "中间过道",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "中间过道",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_spill_or_obstruction_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "box2",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "confirmed",
              "severity": "high",
              "confidence": 1.0,
              "evidence": "物品明确阻塞通道、行走路径或出口，且通过独立障碍物专项预检",
              "location": "中间过道",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "box2",
                    "kind": "纸箱",
                    "location": "中间过道",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_spill_or_obstruction_02.jpg"
            },
            "review_opinion": {
              "verdict": "confirmed",
              "reason": "通过阈值复核",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "复核未改变规则结论，调度保留确定性规则状态与等级"
          }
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
          "evidence": "障碍物声明缺少场景或物品清单交叉印证",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "crate1",
                "kind": "塑料筐",
                "location": "右侧工作台前方",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "右侧工作台前方",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "crate1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "障碍物声明缺少场景或物品清单交叉印证",
              "location": "右侧工作台前方",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "crate1",
                    "kind": "塑料筐",
                    "location": "右侧工作台前方",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_spill_or_obstruction_02.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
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
          "evidence": "障碍物声明缺少场景或物品清单交叉印证",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "box1",
                "kind": "纸箱",
                "location": "左侧工作台下方",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左侧工作台下方",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "synth_spill_or_obstruction_02.jpg",
          "bbox_xyxy": [],
          "instance_id": "box1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "障碍物声明缺少场景或物品清单交叉印证",
              "location": "左侧工作台下方",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "box1",
                    "kind": "纸箱",
                    "location": "左侧工作台下方",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_spill_or_obstruction_02.jpg"
            },
            "review_opinion": {
              "verdict": "uncertain",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核降级：确定性规则状态不允许升级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
