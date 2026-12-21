# 安全分析报告：epa_chemicals_above_utensils

- 输入：`D:\XHHinfo\projects\lab-safety-agent-v0.1\data\benchmark56\images\epa_chemicals_above_utensils.jpg`
- 场景：chemistry_lab
- 系统形态：基础识别系统（单模型直出，无 Agent / 无工具 / 无规则）
- 运行模式：真实模型 API
- 策略版本：v0.9-rules-fast
- 处理帧数：1
- 生成时间：2026-12-22 07:22:42
- 处理耗时：2721 ms
- 模型调用：1 次｜工具调用：0 次

## 结论概览

- 风险条目：1（其中高风险 1）
- 状态分布：confirmed 1
- 等级分布：high 1
- 需人工优先复核：0 条
- Agent 意见分歧：0 处

## 风险明细

### 1. food_or_drink
- 等级：high
- 状态：confirmed
- 置信度：0.50
- 位置 / 来源帧：水槽附近 / unknown
- 时间维度：单帧图像输入
- 证据：在实验室内有食物或饮料存在（如洗碗机中的杯子）。
- 建议：应将所有食物和饮料物品移出实验室，以防止交叉污染和误用化学品。
- 不确定性：无
- 判定依据：规则 无；案例 无
- 规则 ID：无

## 试剂柜混存提醒（登记表级，与本次画面无关）

1. **乙醇 + 丙酮**（中风险，同柜（试剂柜A-1））：同类易燃液体积存量过大时，火灾荷载与挥发浓度叠加
   - 机理：总量累积
   - 处置：同柜易燃液体总量建议 ≤ 5 L，并保证通风与防静电
   - 说明：同柜混存（试剂柜A-1），风险高于分柜存放

> 该检查基于人工登记的试剂属性与通用相容性表，属于**规则提示**，不能替代 SDS 与现场风险评估；登记表未覆盖的试剂不会出现在这里。

## Agent 执行过程
- **基础识别系统（单模型直出）**（2698 ms）：单次调用直接输出风险 1 个（无规则、无复核、无工具）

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
    "calls": 1,
    "attempts_total": 1,
    "fallback_used": false,
    "fallback_calls": 0,
    "failed_calls": 0,
    "fallback": null,
    "ok": true,
    "total_latency_s": 2.6987,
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
      "prompt_tokens": 1175,
      "completion_tokens": 131,
      "total_tokens": 1306,
      "calls_with_usage": 1,
      "calls": 1
    },
    "usage_log": [
      {
        "ts": "2026-12-22T07:22:42+08:00",
        "task": "baseline",
        "model": "glm-4v-flash",
        "prompt_tokens": 1175,
        "completion_tokens": 131,
        "total_tokens": 1306
      }
    ],
    "routing_log": [
      {
        "schema": "model-dispatcher-r880-v1",
        "ts": "2026-12-22T07:22:42+08:00",
        "task": "baseline",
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
            "latency_s": 2.6986,
            "error_kind": null,
            "error_kind_zh": "",
            "error": null,
            "usage": {
              "prompt_tokens": 1175,
              "completion_tokens": 131,
              "total_tokens": 1306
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
        "total_latency_s": 2.6987,
        "text_chars": 319,
        "usage": {
          "prompt_tokens": 1175,
          "completion_tokens": 131,
          "total_tokens": 1306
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
  "analysis_mode": "baseline",
  "lab_item_recognition": false,
  "chemical_phase_recognition": false,
  "deterministic_risk_rules": true,
  "risk_facts": [],
  "rule_findings": []
}
```

## 免责声明

本结果用于教学与辅助分析，必须人工复核；“未识别到风险”不等于“场景安全”。模拟(mock)模式的输出不构成任何真实识别结论。
