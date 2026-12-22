# 安全分析报告：epa_chemicals_above_utensils
- 报告 ID：20261222_080034_470574_epa_chemicals_above_utensils

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\uploads\20261222_080034_470574\epa_chemicals_above_utensils.jpg`
- 场景：chemistry_lab
- 系统形态：多 Agent 协作 + 自主工具调用
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-22 08:01:02
- 处理耗时：28383 ms
- 模型调用：4 次｜工具调用：0 次

## 结论概览

- 风险条目：5（其中高风险 0）
- 状态分布：uncertain 5
- 等级分布：uncertain 5
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：上层架子右数第一个 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 2. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：上层架子右数第二个 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 3. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：上层架子左数第二个 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 4. reagent_management
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：上层架子最左边 / unknown
- 时间维度：单帧图像输入
- 证据：标签状态未知，且没有可见 GHS/可读标签证据
- 建议：停止使用该容器，核对登记表和 SDS，并补贴清晰标签。
- 不确定性：缺少标签正面或完整检查事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-REAGENT-LABEL-001']；案例 ['case_1795944757710', 'case_1795944757711']
- 规则 ID：RR-REAGENT-LABEL-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

### 5. spill_or_obstruction
- 等级：uncertain
- 状态：uncertain
- 置信度：0.49
- 位置 / 来源帧：水槽前 / unknown
- 时间维度：单帧图像输入
- 证据：障碍物声明缺少场景或物品清单交叉印证
- 建议：移走障碍物，恢复通道和出口畅通。
- 不确定性：缺少独立对象事实；复核认为证据不足：确定性规则状态不允许升级
- 判定依据：规则 ['RR-SPILL-OBSTRUCTION-001']；案例 ['case_1795944757707', 'case_1795944757711']
- 规则 ID：RR-SPILL-OBSTRUCTION-001
- 调度仲裁：调度采纳复核降级：确定性规则状态不允许升级（来源 rules）

## 实验室物品识别

> 识别说明：本地 YOLO 检测到 1 个目标；视觉模型返回 6 项物品；OCR 完成，读取 2 个文本块，确认 0 个试剂标签

### 仪器 / 设施

| 物品 | 类别 | 置信度 | 位置 | 来源帧 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 洁净工作台 | 安全与应急 | 0.35 | 画面(50%,51%) | epa_chemicals_above_utensils.jpg | YOLO 检测到 clean_bench |

### 未确认试剂容器

- 上层架子左数第二个：标签被遮挡；试剂名称未经 OCR 标签或人工确认
- 上层架子最左边：标签不清晰；试剂名称未经 OCR 标签或人工确认
- 上层架子右数第二个：标签被遮挡；试剂名称未经 OCR 标签或人工确认
- 上层架子中间偏右：试剂名称未经 OCR 标签或人工确认；标签被遮挡；试剂名称未经 OCR 标签或人工确认
- 上层架子右数第一个：标签被遮挡；试剂名称未经 OCR 标签或人工确认


## 容器内化学相 / 过程状态

> 这些类别描述容器内物质状态，不是试剂名称，也不能直接等同于溢漏。

- **Homo**｜置信度 0.93｜来源帧：epa_chemicals_above_utensils.jpg
- **Hetero**｜置信度 0.80｜来源帧：epa_chemicals_above_utensils.jpg
- **Empty**｜置信度 0.55｜来源帧：epa_chemicals_above_utensils.jpg
- **Residue**｜置信度 0.45｜来源帧：epa_chemicals_above_utensils.jpg

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **场景感知 Agent**（17459 ms）：5 次 VLM 获取结构化事实，规则候选 5 个，工具调用 0 次
  - 障碍物专项预检查：独立必执行第二遍
  - PPE 头部裁剪复核不可用：no_people
  - 结构化预检查补漏：flammable
  - 补漏后 confidence 重试失败，保留 uncertain：real VLM E2E max 4 model calls reached (guard)
- **风险分析 Agent**（2 ms）：保留规则状态与等级 5 个
  - 演示：未调用真实模型，按规则默认等级。
- **证据复核 Agent**（1 ms）：确认 0 个，不确定 5 个，驳回误报 0 个，无意见分歧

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
  "dispatch": {
    "schema": "dispatcher-llm-r884-v1",
    "enabled": true,
    "policy": "auto",
    "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
    "max_attempts": 2,
    "configured_model": "glm-4v-flash",
    "model_used": "glm-4v-flash",
    "calls": 4,
    "attempts_total": 4,
    "fallback_used": false,
    "fallback_calls": 0,
    "failed_calls": 0,
    "fallback": null,
    "ok": true,
    "total_latency_s": 27.9133,
    "candidate_order": [
      "settings_llm"
    ],
    "excluded": [],
    "model_options": [
      {
        "name": "settings_llm",
        "kind": "api",
        "model": "glm-4v-flash",
        "capabilities": [
          "vision"
        ],
        "cost_tier": "paid_api",
        "health": "ok",
        "key_env": "SAFETY_LLM_API_KEY",
        "key_configured": true,
        "note": "llm settings 当前模型"
      }
    ],
    "candidate_sources": [
      {
        "backend": "settings_llm",
        "kind": "api",
        "model": "glm-4v-flash",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "source": "llm_settings",
        "source_label": "settings 当前模型（.env / 模型设置）"
      }
    ],
    "usage": {
      "prompt_tokens": 9908,
      "completion_tokens": 1405,
      "total_tokens": 11313,
      "calls_with_usage": 4,
      "calls": 4
    },
    "usage_log": [
      {
        "ts": "2026-12-22T08:00:45+08:00",
        "task": "lab_inventory",
        "model": "glm-4v-flash",
        "prompt_tokens": 2202,
        "completion_tokens": 551,
        "total_tokens": 2753
      },
      {
        "ts": "2026-12-22T08:00:56+08:00",
        "task": "perception_combined",
        "model": "glm-4v-flash",
        "prompt_tokens": 4716,
        "completion_tokens": 696,
        "total_tokens": 5412
      },
      {
        "ts": "2026-12-22T08:00:59+08:00",
        "task": "perception_obstruction",
        "model": "glm-4v-flash",
        "prompt_tokens": 1216,
        "completion_tokens": 84,
        "total_tokens": 1300
      },
      {
        "ts": "2026-12-22T08:01:02+08:00",
        "task": "perception_combined_followup",
        "model": "glm-4v-flash",
        "prompt_tokens": 1774,
        "completion_tokens": 74,
        "total_tokens": 1848
      }
    ],
    "routing_log": [
      {
        "schema": "model-dispatcher-r880-v1",
        "ts": "2026-12-22T08:00:45+08:00",
        "task": "lab_inventory",
        "policy": "auto",
        "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
        "model_policy": "auto",
        "candidates": [
          "settings_llm"
        ],
        "excluded": [],
        "attempt_budget": 1,
        "attempts": [
          {
            "backend": "settings_llm",
            "kind": "api",
            "model": "glm-4v-flash",
            "ok": true,
            "latency_s": 10.9007,
            "error_kind": null,
            "error_kind_zh": "",
            "error": null,
            "usage": {
              "prompt_tokens": 2202,
              "completion_tokens": 551,
              "total_tokens": 2753
            }
          }
        ],
        "tried": [
          "settings_llm"
        ],
        "error_kinds": [
          "ok"
        ],
        "chosen": "settings_llm",
        "reason": "首个候选即成功",
        "fallback_used": false,
        "fallback": null,
        "total_latency_s": 10.9012,
        "text_chars": 1840,
        "usage": {
          "prompt_tokens": 2202,
          "completion_tokens": 551,
          "total_tokens": 2753
        },
        "ok": true
      },
      {
        "schema": "model-dispatcher-r880-v1",
        "ts": "2026-12-22T08:00:56+08:00",
        "task": "perception_combined",
        "policy": "auto",
        "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
        "model_policy": "auto",
        "candidates": [
          "settings_llm"
        ],
        "excluded": [],
        "attempt_budget": 1,
        "attempts": [
          {
            "backend": "settings_llm",
            "kind": "api",
            "model": "glm-4v-flash",
            "ok": true,
            "latency_s": 11.3755,
            "error_kind": null,
            "error_kind_zh": "",
            "error": null,
            "usage": {
              "prompt_tokens": 4716,
              "completion_tokens": 696,
              "total_tokens": 5412
            }
          }
        ],
        "tried": [
          "settings_llm"
        ],
        "error_kinds": [
          "ok"
        ],
        "chosen": "settings_llm",
        "reason": "首个候选即成功",
        "fallback_used": false,
        "fallback": null,
        "total_latency_s": 11.3756,
        "text_chars": 2798,
        "usage": {
          "prompt_tokens": 4716,
          "completion_tokens": 696,
          "total_tokens": 5412
        },
        "ok": true
      },
      {
        "schema": "model-dispatcher-r880-v1",
        "ts": "2026-12-22T08:00:59+08:00",
        "task": "perception_obstruction",
        "policy": "auto",
        "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
        "model_policy": "auto",
        "candidates": [
          "settings_llm"
        ],
        "excluded": [],
        "attempt_budget": 1,
        "attempts": [
          {
            "backend": "settings_llm",
            "kind": "api",
            "model": "glm-4v-flash",
            "ok": true,
            "latency_s": 2.871,
            "error_kind": null,
            "error_kind_zh": "",
            "error": null,
            "usage": {
              "prompt_tokens": 1216,
              "completion_tokens": 84,
              "total_tokens": 1300
            }
          }
        ],
        "tried": [
          "settings_llm"
        ],
        "error_kinds": [
          "ok"
        ],
        "chosen": "settings_llm",
        "reason": "首个候选即成功",
        "fallback_used": false,
        "fallback": null,
        "total_latency_s": 2.8711,
        "text_chars": 251,
        "usage": {
          "prompt_tokens": 1216,
          "completion_tokens": 84,
          "total_tokens": 1300
        },
        "ok": true
      },
      {
        "schema": "model-dispatcher-r880-v1",
        "ts": "2026-12-22T08:01:02+08:00",
        "task": "perception_combined_followup",
        "policy": "auto",
        "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
        "model_policy": "auto",
        "candidates": [
          "settings_llm"
        ],
        "excluded": [],
        "attempt_budget": 1,
        "attempts": [
          {
            "backend": "settings_llm",
            "kind": "api",
            "model": "glm-4v-flash",
            "ok": true,
            "latency_s": 2.765,
            "error_kind": null,
            "error_kind_zh": "",
            "error": null,
            "usage": {
              "prompt_tokens": 1774,
              "completion_tokens": 74,
              "total_tokens": 1848
            }
          }
        ],
        "tried": [
          "settings_llm"
        ],
        "error_kinds": [
          "ok"
        ],
        "chosen": "settings_llm",
        "reason": "首个候选即成功",
        "fallback_used": false,
        "fallback": null,
        "total_latency_s": 2.7654,
        "text_chars": 284,
        "usage": {
          "prompt_tokens": 1774,
          "completion_tokens": 74,
          "total_tokens": 1848
        },
        "ok": true
      }
    ],
    "notes": {
      "schema": "dispatcher-llm-r884-v1",
      "policy": "auto",
      "policy_hint": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
      "settings_candidate": {
        "included": true,
        "backend": "settings_llm",
        "model": "glm-4v-flash",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "protocol": "openai",
        "kind": "api",
        "key_env": "SAFETY_LLM_API_KEY",
        "key_configured": true
      },
      "profiles": {
        "enabled": true,
        "task": "risk",
        "source": "model_profiles_r888.profiles_for('risk')",
        "built": [],
        "skipped": [
          {
            "id": "default",
            "source": "llm_profile",
            "reason": "未配置 API Key（远程档案需填 Key；本机端点除外）"
          }
        ],
        "error": null
      },
      "registry": {
        "built": [],
        "skipped": [
          {
            "id": "deepseek_vlm",
            "reason": "未配置环境变量 COMMANDCODE_API_KEY（无 key 先跳过）"
          },
          {
            "id": "coco_yolo_ens",
            "reason": "本地权重只出框，不是对话后端（走 bbox_fusion）"
          },
          {
            "id": "yolo_world",
            "reason": "enabled=false（已停用）"
          },
          {
            "id": "grounding_dino",
            "reason": "本地权重只出框，不是对话后端（走 bbox_fusion）"
          },
          {
            "id": "owlv2",
            "reason": "本地权重只出框，不是对话后端（走 bbox_fusion）"
          },
          {
            "id": "ctg2_yolo11s",
            "reason": "enabled=false（已停用）"
          }
        ],
        "error": null
      },
      "deduped": [],
      "candidate_sources": [
        {
          "backend": "settings_llm",
          "kind": "api",
          "model": "glm-4v-flash",
          "base_url": "https://open.bigmodel.cn/api/paas/v4",
          "source": "llm_settings",
          "source_label": "settings 当前模型（.env / 模型设置）"
        }
      ],
      "candidate_order": [
        "settings_llm"
      ],
      "candidate_count": 1
    }
  },
  "analysis_mode": "multi_agent",
  "lab_item_recognition": true,
  "chemical_phase_recognition": true,
  "deterministic_risk_rules": true,
  "risk_facts": [
    {
      "frame": "epa_chemicals_above_utensils.jpg",
      "facts": {
        "items": [
          {
            "name": "洁净工作台",
            "category": "heat_source",
            "confidence": 0.351,
            "location": "画面(50%,51%)",
            "evidence": "YOLO 检测到 clean_bench",
            "source": "structured_fact",
            "label_text": "",
            "inventory_id": "",
            "uncertainty": "",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              2.7,
              28.7,
              766.8,
              1016.6
            ],
            "bbox_norm_xyxy": [
              0.003515625,
              0.02802734375,
              0.9984375,
              0.9927734375
            ],
            "instance_id": "inst_d4a9f5fdec245ab3",
            "id": "inst_d4a9f5fdec245ab3",
            "class_id": "",
            "kind": "heat_source",
            "bbox": [],
            "observation": "YOLO 检测到 clean_bench",
            "inference": "",
            "active": false,
            "hazard_class": "",
            "identity_source": "",
            "material": "",
            "validation_error": "missing_confidence"
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "上层架子中间偏右",
            "evidence": "白色瓶子上有清晰的标签；白色瓶子上有绿色盖子",
            "source": "vlm_unconfirmed",
            "label_text": "SULFURIC ACID；未确认",
            "inventory_id": "",
            "uncertainty": "试剂名称未经 OCR 标签或人工确认；标签被遮挡；试剂名称未经 OCR 标签或人工确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              300.0,
              50.0,
              400.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.390625,
              0.048828125,
              0.5208333333333334,
              0.146484375
            ],
            "instance_id": "inst_306bd47be1a91165",
            "id": "inst_306bd47be1a91165",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              300.0,
              50.0,
              400.0,
              150.0
            ],
            "observation": "白色瓶子上有清晰的标签；白色瓶子上有绿色盖子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "上层架子最左边",
            "evidence": "棕色瓶子上有红色盖子",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签不清晰；试剂名称未经 OCR 标签或人工确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              50.0,
              50.0,
              150.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.06510416666666667,
              0.048828125,
              0.1953125,
              0.146484375
            ],
            "instance_id": "inst_1aabacbaa714f855",
            "id": "inst_1aabacbaa714f855",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              50.0,
              50.0,
              150.0,
              150.0
            ],
            "observation": "棕色瓶子上有红色盖子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "上层架子左数第二个",
            "evidence": "黑色瓶子上有黄色盖子",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签被遮挡；试剂名称未经 OCR 标签或人工确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              150.0,
              50.0,
              250.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.1953125,
              0.048828125,
              0.3255208333333333,
              0.146484375
            ],
            "instance_id": "inst_05c2f903a47b70b9",
            "id": "inst_05c2f903a47b70b9",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              150.0,
              50.0,
              250.0,
              150.0
            ],
            "observation": "黑色瓶子上有黄色盖子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "上层架子右数第一个",
            "evidence": "白色瓶子上有蓝色盖子",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签被遮挡；试剂名称未经 OCR 标签或人工确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              450.0,
              50.0,
              550.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.5859375,
              0.048828125,
              0.7161458333333334,
              0.146484375
            ],
            "instance_id": "inst_8e138ea81954c9b6",
            "id": "inst_8e138ea81954c9b6",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              450.0,
              50.0,
              550.0,
              150.0
            ],
            "observation": "白色瓶子上有蓝色盖子",
            "inference": ""
          },
          {
            "name": "未确认试剂",
            "category": "试剂",
            "confidence": 0.99,
            "location": "上层架子右数第二个",
            "evidence": "白色瓶子上有黑色盖子",
            "source": "vlm_unconfirmed",
            "label_text": "未确认",
            "inventory_id": "",
            "uncertainty": "标签被遮挡；试剂名称未经 OCR 标签或人工确认",
            "source_images": [],
            "frames_seen": 1,
            "bbox_xyxy": [
              550.0,
              50.0,
              650.0,
              150.0
            ],
            "bbox_norm_xyxy": [
              0.7161458333333334,
              0.048828125,
              0.8463541666666666,
              0.146484375
            ],
            "instance_id": "inst_2b55a6cac63fef9a",
            "id": "inst_2b55a6cac63fef9a",
            "class_id": "",
            "kind": "试剂",
            "bbox": [
              550.0,
              50.0,
              650.0,
              150.0
            ],
            "observation": "白色瓶子上有黑色盖子",
            "inference": ""
          },
          {
            "id": "item_001",
            "kind": "cleaning用品",
            "category": "清洁用品",
            "confidence": 0.8,
            "location": "柜台下方",
            "evidence": "清洁用品堆放在柜台下方",
            "source": "structured_fact",
            "class_id": "",
            "name": "",
            "bbox": [],
            "observation": "清洁用品堆放在柜台下方",
            "inference": ""
          }
        ],
        "relations": [],
        "spills": [],
        "obstructions": [
          {
            "id": "dish_rack",
            "kind": "篮子",
            "location": "水槽前",
            "confidence": 1.0,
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
            "item_id": "inst_306bd47be1a91165",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "present",
            "label_check_complete": true,
            "label_region_visible": true,
            "ghs_visible": false,
            "label_text": "SULFURIC ACID",
            "open": false,
            "sealed": true,
            "placement": "shelf",
            "confidence": 0.99
          },
          {
            "item_id": "inst_1aabacbaa714f855",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": true,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "shelf",
            "confidence": 0.99
          },
          {
            "item_id": "inst_05c2f903a47b70b9",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": true,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "shelf",
            "confidence": 0.99
          },
          {
            "item_id": "inst_8e138ea81954c9b6",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": true,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "shelf",
            "confidence": 0.99
          },
          {
            "item_id": "inst_2b55a6cac63fef9a",
            "check_type": "label",
            "source": "label_precheck",
            "label_status": "unknown",
            "label_check_complete": true,
            "label_region_visible": false,
            "ghs_visible": false,
            "label_text": "",
            "open": false,
            "sealed": true,
            "placement": "shelf",
            "confidence": 0.99
          }
        ],
        "zones": {},
        "scene_zone": "实验室",
        "scene_description": "一个化学实验室的场景，柜子上摆放着各种试剂瓶和清洁用品。",
        "reagent_rechecked": false,
        "source_image": "epa_chemicals_above_utensils.jpg"
      }
    }
  ],
  "rule_findings": [
    {
      "frame": "epa_chemicals_above_utensils.jpg",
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
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "上层架子右数第一个"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": true,
                "label_region_visible": false,
                "label_text": "未确认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "上层架子右数第一个",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "epa_chemicals_above_utensils.jpg",
          "bbox_xyxy": [
            450.0,
            50.0,
            550.0,
            150.0
          ],
          "instance_id": "inst_8e138ea81954c9b6",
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
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "上层架子右数第一个",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "上层架子右数第一个"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": true,
                    "label_region_visible": false,
                    "label_text": "未确认",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "epa_chemicals_above_utensils.jpg",
              "fastpath": "",
              "label_check_complete": null,
              "human_review_reason": "",
              "human_review_prompt": "",
              "evidence_caveat": "",
              "needs_human_review": true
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
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "上层架子右数第二个"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": true,
                "label_region_visible": false,
                "label_text": "未确认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "上层架子右数第二个",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "epa_chemicals_above_utensils.jpg",
          "bbox_xyxy": [
            550.0,
            50.0,
            650.0,
            150.0
          ],
          "instance_id": "inst_2b55a6cac63fef9a",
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
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "上层架子右数第二个",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "上层架子右数第二个"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": true,
                    "label_region_visible": false,
                    "label_text": "未确认",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "epa_chemicals_above_utensils.jpg",
              "fastpath": "",
              "label_check_complete": null,
              "human_review_reason": "",
              "human_review_prompt": "",
              "evidence_caveat": "",
              "needs_human_review": true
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
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "上层架子左数第二个"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": true,
                "label_region_visible": false,
                "label_text": "未确认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "上层架子左数第二个",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "epa_chemicals_above_utensils.jpg",
          "bbox_xyxy": [
            150.0,
            50.0,
            250.0,
            150.0
          ],
          "instance_id": "inst_05c2f903a47b70b9",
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
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "上层架子左数第二个",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "上层架子左数第二个"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": true,
                    "label_region_visible": false,
                    "label_text": "未确认",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "epa_chemicals_above_utensils.jpg",
              "fastpath": "",
              "label_check_complete": null,
              "human_review_reason": "",
              "human_review_prompt": "",
              "evidence_caveat": "",
              "needs_human_review": true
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
          "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
          "evidence_chain": [
            {
              "fact": "容器",
              "source": "vlm_unconfirmed",
              "value": {
                "name": "未确认试剂",
                "location": "上层架子最左边"
              }
            },
            {
              "fact": "逐容器标签预检查",
              "source": "label_precheck",
              "value": {
                "label_status": "unknown",
                "label_check_complete": true,
                "label_region_visible": false,
                "label_text": "未确认",
                "ghs_visible": false,
                "ocr_complete": null,
                "confidence": 0.99
              }
            }
          ],
          "location": "上层架子最左边",
          "uncertainty": "缺少标签正面或完整检查事实",
          "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
          "rule_ids": [
            "RR-REAGENT-LABEL-001"
          ],
          "needs_human_review": true,
          "source_image": "epa_chemicals_above_utensils.jpg",
          "bbox_xyxy": [
            50.0,
            50.0,
            150.0,
            150.0
          ],
          "instance_id": "inst_1aabacbaa714f855",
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
              "evidence": "标签状态未知，且没有可见 GHS/可读标签证据",
              "location": "上层架子最左边",
              "uncertainty": "缺少标签正面或完整检查事实",
              "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
              "evidence_chain": [
                {
                  "fact": "容器",
                  "source": "vlm_unconfirmed",
                  "value": {
                    "name": "未确认试剂",
                    "location": "上层架子最左边"
                  }
                },
                {
                  "fact": "逐容器标签预检查",
                  "source": "label_precheck",
                  "value": {
                    "label_status": "unknown",
                    "label_check_complete": true,
                    "label_region_visible": false,
                    "label_text": "未确认",
                    "ghs_visible": false,
                    "ocr_complete": null,
                    "confidence": 0.99
                  }
                }
              ],
              "source_image": "epa_chemicals_above_utensils.jpg",
              "fastpath": "",
              "label_check_complete": null,
              "human_review_reason": "",
              "human_review_prompt": "",
              "evidence_caveat": "",
              "needs_human_review": true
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
                "id": "dish_rack",
                "kind": "篮子",
                "location": "水槽前",
                "confidence": 1.0,
                "obstructs": true,
                "in_walkway": true,
                "blocks_path": true,
                "blocks_exit": false,
                "source": "obstruction_precheck"
              }
            }
          ],
          "location": "水槽前",
          "uncertainty": "缺少独立对象事实",
          "recommendation": "移走障碍物，恢复通道和出口畅通。",
          "rule_ids": [
            "RR-SPILL-OBSTRUCTION-001"
          ],
          "needs_human_review": true,
          "source_image": "epa_chemicals_above_utensils.jpg",
          "bbox_xyxy": [],
          "instance_id": "dish_rack",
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
              "location": "水槽前",
              "uncertainty": "缺少独立对象事实",
              "recommendation": "移走障碍物，恢复通道和出口畅通。",
              "evidence_chain": [
                {
                  "fact": "现场观测",
                  "source": "obstruction_precheck",
                  "value": {
                    "id": "dish_rack",
                    "kind": "篮子",
                    "location": "水槽前",
                    "confidence": 1.0,
                    "obstructs": true,
                    "in_walkway": true,
                    "blocks_path": true,
                    "blocks_exit": false,
                    "source": "obstruction_precheck"
                  }
                }
              ],
              "source_image": "epa_chemicals_above_utensils.jpg",
              "fastpath": "",
              "label_check_complete": null,
              "human_review_reason": "",
              "human_review_prompt": "",
              "evidence_caveat": "",
              "needs_human_review": true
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
