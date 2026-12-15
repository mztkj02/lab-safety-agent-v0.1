# 安全分析报告：synth_confuse_12

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\synth\synth_confuse_12.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-15 09:48:27
- 处理耗时：29208 ms
- 模型调用：5 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 0）
- 状态分布：rejected 2
- 等级分布：uncertain 2
- 需人工优先复核：2 条
- Agent 意见分歧：2 处

## 风险明细

未识别到明确风险。注意：这不等于场景安全。

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 5 个目标；视觉模型返回 5 项物品；OCR 完成，读取 3 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 笔 | 其他仪器 | 0.99 | 中间偏右 | synth_confuse_12.jpg | 黑色细长物，放在笔记本旁边 |
| 笔记本 | 其他仪器 | 0.99 | 中间偏右 | synth_confuse_12.jpg | 螺旋装订的纸张，放在白色布上 |
| screw_top_glass_bottle | 其他仪器 | 0.83 | 画面(38%,35%) | synth_confuse_12.jpg | YOLO 检测到 screw_top_glass_bottle |
| screw_top_glass_bottle | 其他仪器 | 0.62 | 画面(37%,81%) | synth_confuse_12.jpg | YOLO 检测到 screw_top_glass_bottle |
| screw_top_glass_bottle | 其他仪器 | 0.50 | 画面(31%,43%) | synth_confuse_12.jpg | YOLO 检测到 screw_top_glass_bottle |
| screw_top_glass_bottle | 其他仪器 | 0.33 | 画面(17%,82%) | synth_confuse_12.jpg | YOLO 检测到 screw_top_glass_bottle |
| clean_bench | 其他仪器 | 0.29 | 画面(49%,48%) | synth_confuse_12.jpg | YOLO 检测到 clean_bench |
| 试管 | 玻璃与塑料器皿 | 0.99 | 右下角 | synth_confuse_12.jpg | 透明圆柱形容器，排列整齐 |

### 未确认试剂容器

- 右上角：试剂名称未经 OCR 标签或登记表确认
- 左上角：试剂名称未经 OCR 标签或登记表确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.83｜来源帧：synth_confuse_12.jpg
- **Empty**｜置信度 0.40｜来源帧：synth_confuse_12.jpg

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
- **场景感知 Agent**（21202 ms）：5 次 VLM 获取结构化事实，规则候选 2 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**（1 ms）：保留规则状态与等级 2 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 2 个，与风险分析 Agent 存在 2 处分歧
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
      "frame": "synth_confuse_12.jpg",
      "facts": {
        "items": [
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.829,
            "location": "画面(38%,35%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              282.9,
              318.9,
              405.7,
              572.4
            ],
            "bbox_norm_xyxy": [
              0.31190738699007714,
              0.24914062499999998,
              0.44729878721058436,
              0.44718749999999996
            ],
            "instance_id": "inst_16b7ae239ead2b41",
            "id": "inst_16b7ae239ead2b41",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              282.9,
              318.9,
              405.7,
              572.4
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.62,
            "location": "画面(37%,81%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              270.8,
              934.5,
              395.9,
              1140.0
            ],
            "bbox_norm_xyxy": [
              0.29856670341786107,
              0.730078125,
              0.4364939360529217,
              0.890625
            ],
            "instance_id": "inst_4c56767e164be7ca",
            "id": "inst_4c56767e164be7ca",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              270.8,
              934.5,
              395.9,
              1140.0
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.501,
            "location": "画面(31%,43%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              215.7,
              445.9,
              342.6,
              656.4
            ],
            "bbox_norm_xyxy": [
              0.23781697905181917,
              0.34835937499999997,
              0.37772877618522605,
              0.5128125
            ],
            "instance_id": "inst_b8b1d63ed39151bf",
            "id": "inst_b8b1d63ed39151bf",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              215.7,
              445.9,
              342.6,
              656.4
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "screw_top_glass_bottle",
            "category": "其他仪器",
            "confidence": 0.328,
            "location": "画面(17%,82%)",
            "evidence": "YOLO 检测到 screw_top_glass_bottle",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              16.1,
              844.4,
              289.9,
              1249.1
            ],
            "bbox_norm_xyxy": [
              0.017750826901874312,
              0.6596875,
              0.31962513781697904,
              0.975859375
            ],
            "instance_id": "inst_9df8fff4674567c6",
            "id": "inst_9df8fff4674567c6",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              16.1,
              844.4,
              289.9,
              1249.1
            ],
            "observation": "YOLO 检测到 screw_top_glass_bottle",
            "inference": ""
          },
          {
            "name": "clean_bench",
            "category": "其他仪器",
            "confidence": 0.293,
            "location": "画面(49%,48%)",
            "evidence": "YOLO 检测到 clean_bench",
            "source": "yolo",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              36.2,
              38.1,
              850.3,
              1188.8
            ],
            "bbox_norm_xyxy": [
              0.03991179713340684,
              0.029765625,
              0.9374862183020948,
              0.92875
            ],
            "instance_id": "inst_c6a6f03eecdcd082",
            "id": "inst_c6a6f03eecdcd082",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              36.2,
              38.1,
              850.3,
              1188.8
            ],
            "observation": "YOLO 检测到 clean_bench",
            "inference": ""
          },
          {
            "name": "试管",
            "category": "玻璃与塑料器皿",
            "confidence": 0.99,
            "location": "右下角",
            "evidence": "透明圆柱形容器，排列整齐",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              400.0,
              500.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.33076074972436603,
              0.3125,
              0.5512679162072768,
              0.46875
            ],
            "instance_id": "inst_cebc64d896688633",
            "id": "inst_cebc64d896688633",
            "class_id": "",
            "kind": "玻璃与塑料器皿",
            "bbox": [
              300.0,
              400.0,
              500.0,
              600.0
            ],
            "observation": "透明圆柱形容器，排列整齐",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "左上角",
            "evidence": "带有不同颜色盖子的瓶子，上面有标签",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              150.0,
              200.0,
              250.0
            ],
            "bbox_norm_xyxy": [
              0.05512679162072767,
              0.1171875,
              0.2205071664829107,
              0.1953125
            ],
            "instance_id": "inst_68d4cebf84f1d6e6",
            "id": "inst_68d4cebf84f1d6e6",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "带有不同颜色盖子的瓶子，上面有标签",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm_unconfirmed"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "右上角",
            "evidence": "带有红色盖子的瓶子，上面有标签",
            "source": "vlm_unconfirmed",
            "label_text": "BIO BASIC",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或登记表确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              350.0,
              100.0,
              450.0,
              200.0
            ],
            "bbox_norm_xyxy": [
              0.38588754134509373,
              0.078125,
              0.4961411245865491,
              0.15625
            ],
            "instance_id": "inst_5240fed042ed5d4d",
            "id": "inst_5240fed042ed5d4d",
            "class_id": "",
            "kind": "试剂",
            "bbox": [],
            "observation": "带有红色盖子的瓶子，上面有标签",
            "inference": "",
            "active": false,
            "hazard_class": "unknown",
            "identity_source": "vlm_unconfirmed"
          },
          {
            "name": "笔记本",
            "category": "heat_source",
            "confidence": 0.9,
            "location": "中间偏右",
            "evidence": "螺旋装订的纸张，放在白色布上",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              250.0,
              200.0,
              400.0,
              300.0
            ],
            "bbox_norm_xyxy": [
              0.2756339581036384,
              0.15625,
              0.4410143329658214,
              0.234375
            ],
            "instance_id": "inst_25030d6db2d83660",
            "id": "inst_25030d6db2d83660",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "螺旋装订的纸张，放在白色布上",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "",
            "material": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "笔",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "中间偏右",
            "evidence": "黑色细长物，放在笔记本旁边",
            "source": "vlm",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              320.0,
              220.0,
              340.0,
              260.0
            ],
            "bbox_norm_xyxy": [
              0.3528114663726571,
              0.171875,
              0.3748621830209482,
              0.203125
            ],
            "instance_id": "inst_c3fac47193a23b20",
            "id": "inst_c3fac47193a23b20",
            "class_id": "",
            "kind": "其他仪器",
            "bbox": [
              320.0,
              220.0,
              340.0,
              260.0
            ],
            "observation": "黑色细长物，放在笔记本旁边",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "bottle",
            "location": "left side of the image",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
            "blocks_exit": false,
            "source": "obstruction_precheck"
          },
          {
            "id": "2",
            "kind": "notebook",
            "location": "center right of the image",
            "confidence": 1,
            "obstructs": true,
            "in_walkway": true,
            "blocks_path": true,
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
            "item_id": "inst_68d4cebf84f1d6e6",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "BIO BASIC",
            "open": false,
            "sealed": true,
            "placement": "on_bench",
            "confidence": 0.99
          },
          {
            "item_id": "inst_5240fed042ed5d4d",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "BIO BASIC",
            "open": false,
            "sealed": true,
            "placement": "on_bench",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "lab",
        "scene_description": "实验室中有多个试剂瓶、试管、笔记本和笔。",
        "reagent_rechecked": false,
        "source_image": "synth_confuse_12.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "synth_confuse_12.jpg",
      "findings": [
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
                "id": "2",
                "kind": "notebook",
                "location": "center right of the image",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "center right of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_12.jpg",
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
              "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
              "location": "center right of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "2",
                    "kind": "notebook",
                    "location": "center right of the image",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_12.jpg"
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
          "evidence": "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选",
          "evidence_chain": [
            {
              "fact": "现场观测",
              "source": "obstruction_precheck",
              "value": {
                "id": "1",
                "kind": "bottle",
                "location": "left side of the image",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "left side of the image",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "synth_confuse_12.jpg",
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
              "location": "left side of the image",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "bottle",
                    "location": "left side of the image",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "synth_confuse_12.jpg"
            },
            "review_opinion": {
              "verdict": "rejected",
              "reason": "确定性规则状态不允许升级",
              "source": "deterministic"
            },
            "selected_source": "rules",
            "reason": "调度采纳复核驳回：确定性规则状态不允许升级"
          }
        }
      ]
    }
  ]
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
