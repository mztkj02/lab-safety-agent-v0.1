# 安全分析报告：cand_0049_bb6df5f0fc70

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\targeted_candidates\images\flame\cand_0049_bb6df5f0fc70.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-16 16:17:41
- 处理耗时：71550 ms
- 模型调用：7 次｜工具调用：0 次

## 结论概览

- 风险条目：2（其中高风险 1）
- 状态分布：confirmed 1，rejected 1
- 等级分布：high 1，uncertain 1
- 需人工优先复核：1 条
- Agent 意见分歧：1 处

## 风险明细

### 1. flammable_near_heat
- 等级：high
- 状态：confirmed
- 置信度：0.85
- 位置 / 来源帧：cand_0049_bb6df5f0fc70.jpg / unknown
- 时间维度：单帧图像输入
- 证据：Focused DeepSeek 复核：本生灯正在燃烧，其黄色橡胶软管紧邻火焰并盘绕在灯座周围，属于可燃物且距离热源过近。
- 建议：按对应风险类型复核现场并处置。
- 不确定性：无
- 判定依据：规则 ['FOCUSED-DS-FLAMMABLE_NEAR_HEAT']；案例 无
- 规则 ID：FOCUSED-DS-FLAMMABLE_NEAR_HEAT

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 0 个目标；视觉模型返回 3 项物品；OCR 完成，读取 0 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 金属支架 | 其他仪器 | 0.99 | 图片中央 | cand_0049_bb6df5f0fc70.jpg | 银色圆柱形物体，底部有圆形底座 |
| 黄色软管 | 其他仪器 | 0.99 | 图片中央 | cand_0049_bb6df5f0fc70.jpg | 黄色软管连接在本生灯上 |
| 本生灯 | 加热与温控 | 0.99 | 图片中央 | cand_0049_bb6df5f0fc70.jpg | 蓝色火焰和金属支架 |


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
- **场景感知 Agent**（50293 ms）：6 次 VLM 获取结构化事实，规则候选 1 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - 易燃近热专项预检：热源、独立可燃物与关系补漏
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后缺失 confidence 定点重试
- **风险分析 Agent**：保留规则状态与等级 1 个
- **证据复核 Agent**：确认 0 个，不确定 0 个，驳回误报 1 个，与风险分析 Agent 存在 1 处分歧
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
      "frame": "cand_0049_bb6df5f0fc70.jpg",
      "facts": {
        "items": [
          {
            "name": "本生灯",
            "category": "heat_source",
            "confidence": 0.99,
            "location": "图片中央",
            "evidence": "蓝色火焰和金属支架",
            "source": "yellow Hose",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              200.0,
              300.0,
              400.0,
              500.0
            ],
            "bbox_norm_xyxy": [
              0.20833333333333334,
              0.234375,
              0.4166666666666667,
              0.390625
            ],
            "instance_id": "inst_6f10c44cd46d9bca",
            "id": "inst_6f10c44cd46d9bca",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "蓝色火焰和金属支架",
            "inference": "",
            "active": true,
            "hazard_class": "flammable",
            "near_heat": true,
            "touching": true,
            "validation_error": "missing_confidence",
            "identity_source": "yellow Hose",
            "material": "gasoline",
            "relations": [
              {
                "left_id": "inst_6f10c44cd46d9bca",
                "right_id": "inst_62671d68ba4e9dbd",
                "distance_cm": 0,
                "distance_verified": true,
                "same_surface": false,
                "protective_barrier": false,
                "touching": true,
                "directly_adjacent": false,
                "confidence": 1.0
              }
            ]
          },
          {
            "name": "金属支架",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "图片中央",
            "evidence": "银色圆柱形物体，底部有圆形底座",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              350.0,
              250.0,
              450.0
            ],
            "bbox_norm_xyxy": [
              0.15625,
              0.2734375,
              0.2604166666666667,
              0.3515625
            ],
            "instance_id": "inst_74a344122ba8c451",
            "id": "inst_74a344122ba8c451",
            "class_id": "",
            "kind": "other_instrument",
            "bbox": [],
            "observation": "银色圆柱形物体，底部有圆形底座",
            "inference": "",
            "near_heat": true,
            "touching": true,
            "validation_error": "missing_confidence"
          },
          {
            "name": "黄色软管",
            "category": "其他仪器",
            "confidence": 0.99,
            "location": "图片中央",
            "evidence": "黄色软管连接在本生灯上",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "不在内置词表，按开放词汇保留",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              100.0,
              400.0,
              300.0,
              600.0
            ],
            "bbox_norm_xyxy": [
              0.10416666666666667,
              0.3125,
              0.3125,
              0.46875
            ],
            "instance_id": "inst_62671d68ba4e9dbd",
            "id": "inst_62671d68ba4e9dbd",
            "class_id": "",
            "kind": "other_instrument",
            "bbox": [],
            "observation": "黄色软管连接在本生灯上",
            "inference": "",
            "near_heat": true,
            "touching": true,
            "validation_error": "missing_confidence"
          }
        ],
        "relations": [
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "inst_74a344122ba8c451",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.99
          },
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "inst_62671d68ba4e9dbd",
            "distance_cm": null,
            "distance_verified": false,
            "same_surface": true,
            "protective_barrier": false,
            "touching": true,
            "directly_adjacent": true,
            "confidence": 0.99
          },
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "inst_74a344122ba8c451",
            "distance_cm": 5,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 1.0
          },
          {
            "left_id": "inst_6f10c44cd46d9bca",
            "right_id": "inst_62671d68ba4e9dbd",
            "distance_cm": 5,
            "distance_verified": true,
            "same_surface": true,
            "protective_barrier": false,
            "touching": false,
            "directly_adjacent": false,
            "confidence": 1.0
          }
        ],
        "spills": [],
        "obstructions": [
          {
            "id": "1",
            "kind": "试管架",
            "location": "左上角",
            "confidence": 1,
            "obstructs": true,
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
        "reagent_checks": [],
        "zones": {},
        "scene_zone": "lab",
        "scene_description": "实验室中有本生灯、金属支架和黄色软管。",
        "reagent_rechecked": false,
        "source_image": "cand_0049_bb6df5f0fc70.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "cand_0049_bb6df5f0fc70.jpg",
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
                "id": "1",
                "kind": "试管架",
                "location": "左上角",
                "confidence": 1,
                "obstructs": true,
                "in_walkway": false,
                "blocks_path": false,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "左上角",
          "uncertainty": "",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": false,
          "source_image": "cand_0049_bb6df5f0fc70.jpg",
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
              "location": "左上角",
              "uncertainty": "",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "1",
                    "kind": "试管架",
                    "location": "左上角",
                    "confidence": 1,
                    "obstructs": true,
                    "in_walkway": false,
                    "blocks_path": false,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "cand_0049_bb6df5f0fc70.jpg"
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
