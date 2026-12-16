# 安全分析报告：cand_0366_41f600f8c15e

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\fume_hood\cand_0366_41f600f8c15e.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 15:54:41
- 处理耗时：77508 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：4（其中高风险 0）
- 状态分布：rejected 2，uncertain 2
- 等级分布：uncertain 4
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：中间工作台上 / unknown
- 时间维度：单帧图像输入
- 证据：没有可见标签或字迹证据，不能据容器外观认定标签无法辨认
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：需要标签/字迹的可见证据或二次裁剪复核；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 2. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：画面(45%,80%) / unknown
- 时间维度：单帧图像输入
- 证据：有液体线索，但边界或反光排除事实不足
- 建议：隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。
- 不确定性：缺少 liquid_visible/bounded/reflection_only 关键事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-LIQUID-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-LIQUID-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 2 个目标；视觉模型返回 5 项物品；OCR 完成，读取 2 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 水槽 | 其他仪器 | 0.99 | 左侧工作台下方 | cand_0366_41f600f8c15e.jpg | 白色陶瓷材质，带排水口和水龙头 |
| 蓝色垃圾桶 | 其他仪器 | 0.99 | 右侧工作台下方 | cand_0366_41f600f8c15e.jpg | 蓝色塑料材质，带盖子 |
| 黄色垃圾桶 | 其他仪器 | 0.99 | 左侧工作台下方 | cand_0366_41f600f8c15e.jpg | 黄色塑料材质，带盖子 |
| clean_bench | 其他仪器 | 0.48 | 画面(50%,50%) | cand_0366_41f600f8c15e.jpg | YOLO 检测到 clean_bench |
| biosafety_cabinet | 其他仪器 | 0.38 | 画面(57%,74%) | cand_0366_41f600f8c15e.jpg | YOLO 检测到 biosafety_cabinet |

### 未确认试剂容器

- 中间工作台上：标签不清晰；试剂名称未经 OCR 标签或登记表确认
- 中间工作台上：标签不清晰；试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Empty**｜置信度 0.86｜来源帧：cand_0366_41f600f8c15e.jpg
- **Homo**｜置信度 0.44｜来源帧：cand_0366_41f600f8c15e.jpg

## 复核驳回的误报
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级
- spill_or_obstruction：复核判定为误报：确定性规则状态不允许升级

## Agent 意见冲突与仲裁

| 风险类型 | 风险分析 Agent | 证据复核 Agent | 分歧 | 仲裁结论 |
| --- | --- | --- | --- | --- |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |
| spill_or_obstruction | uncertain | rejected | 风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报（确定性规则状态不允许升级） | 采纳复核意见，判定为误报，交人工确认 |

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（41089 ms）：5 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：ppe、flammable、spill
  - 补漏后缺失 confidence 定点重试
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
  "model": "glm-4v-flash",
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "cand_0366_41f600f8c15e.jpg",
      "facts": {
        "items": [
          {
            "name": "clean_bench",
            "category": "其他仪器",
            "confidence": 0.477,
            "location": "画面(50%,50%)",
            "evidence": "YOLO 检测到 clean_bench",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              2.3,
              20.1,
              960.0,
              519.6
            ],
            "bbox_norm_xyxy": [
              0.002395833333333333,
              0.037222222222222226,
              1.0,
              0.9622222222222223
            ],
            "instance_id": "inst_5eda0ec16a3b258d",
            "id": "inst_5eda0ec16a3b258d",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 clean_bench",
            "inference": ""
          },
          {
            "name": "biosafety_cabinet",
            "category": "其他仪器",
            "confidence": 0.382,
            "location": "画面(57%,74%)",
            "evidence": "YOLO 检测到 biosafety_cabinet",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              325.9,
              258.0,
              776.7,
              539.6
            ],
            "bbox_norm_xyxy": [
              0.33947916666666667,
              0.4777777777777778,
              0.8090625,
              0.9992592592592593
            ],
            "instance_id": "inst_c98e26ed4c0c2a2b",
            "id": "inst_c98e26ed4c0c2a2b",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "YOLO 检测到 biosafety_cabinet",
            "inference": ""
          },
          {
            "name": "水槽",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧工作台下方",
            "evidence": "白色陶瓷材质，带排水口和水龙头",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_818e8af28c361707",
            "id": "inst_818e8af28c361707",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "白色陶瓷材质，带排水口和水龙头",
            "inference": ""
          },
          {
            "name": "蓝色垃圾桶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "右侧工作台下方",
            "evidence": "蓝色塑料材质，带盖子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_503f25fc00217eda",
            "id": "inst_503f25fc00217eda",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "蓝色塑料材质，带盖子",
            "inference": ""
          },
          {
            "name": "黄色垃圾桶",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "左侧工作台下方",
            "evidence": "黄色塑料材质，带盖子",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_a83c99a535a0744d",
            "id": "inst_a83c99a535a0744d",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [],
            "observation": "黄色塑料材质，带盖子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.8,
            "location": "中间工作台上",
            "evidence": "绿色液体，可能是清洁剂",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签不清晰；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_d8739d9d0abd9d8a",
            "id": "inst_d8739d9d0abd9d8a",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "绿色液体，可能是清洁剂",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.8,
            "location": "中间工作台上",
            "evidence": "白色液体，可能是洗涤剂",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签不清晰；试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [],
            "bbox_norm_xyxy": [],
            "instance_id": "inst_532f648c11cffea1",
            "id": "inst_532f648c11cffea1",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "白色液体，可能是洗涤剂",
            "inference": ""
          },
          {
            "id": "heat_source_1",
            "name": "酒精灯",
            "kind": "heat_source",
            "confidence": 0.0,
            "validation_error": "missing_confidence",
            "source": "structured_fact",
            "class_id": "",
            "category": "其他仪器",
            "bbox": [],
            "location": "画面(65%,75%)",
            "evidence": "",
            "observation": "",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "material": "乙醇"
          }
        ],
        "relations": [
          {
            "left_id": "heat_source_1",
            "right_id": "inst_818e8af28c361707",
            "distance_cm": 10,
            "distance_verified": true,
            "same_surface": false,
            "protective_barrier": true,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 0.8
          }
        ],
        "spills": [
          {
            "id": "spill_1",
            "kind": "液体滩",
            "location": "画面(45%,80%)",
            "confidence": 0.7,
            "liquid_visible": true,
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
        "obstructions": [
          {
            "id": "1",
            "kind": "bench",
            "location": "center",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "bin",
            "location": "left corner",
            "confidence": 1,
            "obstructs": false,
            "in_walkway": false,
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
        "reagent_checks": [
          {
            "item_id": "inst_d8739d9d0abd9d8a",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.8
          },
          {
            "item_id": "inst_532f648c11cffea1",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "",
            "sealed": true,
            "placement": "桌面",
            "confidence": 0.8
          }
        ],
        "zones": {},
        "scene_zone": "wet_lab",
        "scene_description": "实验室内有多个工作台，配备有水槽、垃圾桶和各种试剂。",
        "reagent_rechecked": false,
        "source_image": "cand_0366_41f600f8c15e.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0366_41f600f8c15e.jpg",
      "findings": [
        {
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "中间工作台上"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.8
              }
            }
          ],
          "location": "中间工作台上",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0366_41f600f8c15e.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_d8739d9d0abd9d8a",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
              "location": "中间工作台上",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "中间工作台上"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "illegible",
                    "label_check_complete": true,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.8
                  }
                }
              ],
              "source_image": "cand_0366_41f600f8c15e.jpg"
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
          "risk_type": "reagent_management",
          "rule_id": "RR-REAGENT-LABEL-001",
          "matched_rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "中间工作台上"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "illegible",
                "label_check_complete": true,
                "label_region_visible": true,
                "label_text": "",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.8
              }
            }
          ],
          "location": "中间工作台上",
          "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0366_41f600f8c15e.jpg",
          "bbox_xyxy": [],
          "instance_id": "inst_532f648c11cffea1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "reagent_management",
              "rule_id": "RR-REAGENT-LABEL-001",
              "matched_rule_ids": [
                "RR-REAGENT-LABEL-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
              "location": "中间工作台上",
              "uncertainty": "需要标签/字迹的可见证据或二次裁剪复核",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "中间工作台上"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "illegible",
                    "label_check_complete": true,
                    "label_region_visible": true,
                    "label_text": "",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.8
                  }
                }
              ],
              "source_image": "cand_0366_41f600f8c15e.jpg"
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
          "confidence": 0.0,
          "status": "rejected",
          "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "bench",
                "location": "center",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0366_41f600f8c15e.jpg",
          "bbox_xyxy": [],
          "instance_id": "1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
              "location": "center",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "bench",
                    "location": "center",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0366_41f600f8c15e.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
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
              "source": "obstruction_precheck",
              "value": {
                "id": "2",
                "kind": "bin",
                "location": "left corner",
                "confidence": 1,
                "obstructs": false,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "left corner",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0366_41f600f8c15e.jpg",
          "bbox_xyxy": [],
          "instance_id": "2",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-OBSTRUCTION-001",
              "matched_rule_ids": [
                "RR-SPILL-OBSTRUCTION-001"
              ],
              "status": "rejected",
              "severity": "uncertain",
              "confidence": 0.0,
              "evidence": "该物品明确不构成通道阻塞",
              "location": "left corner",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "bin",
                    "location": "left corner",
                    "confidence": 1,
                    "obstructs": false,
                    "in_walkway": false,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0366_41f600f8c15e.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        },
        {
          "risk_type": "spill_or_obstruction",
          "rule_id": "RR-SPILL-LIQUID-001",
          "matched_rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "severity": "uncertain",
          "confidence": 0.49,
          "status": "uncertain",
          "evidence": "有液体线索，但边界或反光排除事实不足",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "structured_fact",
              "value": {
                "id": "spill_1",
                "kind": "液体滩",
                "location": "画面(45%,80%)",
                "confidence": 0.7,
                "liquid_visible": true,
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
          "location": "画面(45%,80%)",
          "uncertainty": "缺少 liquid_visible/bounded/reflection_only 关键事实",
          "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
          "rule_ids": [
            "RR-SPILL-LIQUID-001"
          ],
          "needs_human_review": true,
          "source_image": "cand_0366_41f600f8c15e.jpg",
          "bbox_xyxy": [],
          "instance_id": "spill_1",
          "track_id": "",
          "arbitration": {
            "input": {
              "source": "deterministic_rules",
              "risk_type": "spill_or_obstruction",
              "rule_id": "RR-SPILL-LIQUID-001",
              "matched_rule_ids": [
                "RR-SPILL-LIQUID-001"
              ],
              "status": "uncertain",
              "severity": "uncertain",
              "confidence": 0.49,
              "evidence": "有液体线索，但边界或反光排除事实不足",
              "location": "画面(45%,80%)",
              "uncertainty": "缺少 liquid_visible/bounded/reflection_only 关键事实",
              "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "structured_fact",
                  "value": {
                    "id": "spill_1",
                    "kind": "液体滩",
                    "location": "画面(45%,80%)",
                    "confidence": 0.7,
                    "liquid_visible": true,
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
              "source_image": "cand_0366_41f600f8c15e.jpg"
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
