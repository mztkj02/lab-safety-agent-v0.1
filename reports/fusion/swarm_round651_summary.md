# 2026-12-19 凌晨 Swarm 收口与下一步（HEAD 提交前快照）

## 本轮新增可验收产物

| 任务 | 产物 | 结果/边界 |
|---|---|---|
| task-25 角色注册表 | `src/model_roles.py`、`tests/test_model_roles.py`、`reports/fusion/model_roles_registry.md` | **295 tests passed**；roles 默认 off、orchestrator 非模型角色；同provider/族/凭证=非独立；预算/token/超时/熔断计数；尚未接 pipeline。 |
| task-26 第二意见引擎 | `src/second_opinion_review.py`、`tests/test_second_opinion_review.py`、`reports/fusion/second_opinion_review.md` | **17 tests passed**；shadow-only/默认off；只允许 downgrade/reject/uncertain 或 facts-only 回调重入；任何升级 blocked；同源 confirm 被拦；timeout/budget fallback 不改状态；未接 pipeline/未真实 A/B。 |
| task-27 触发率影子 | `scripts/second_opinion_trigger_shadow.py`、`reports/fusion/second_opinion_trigger_shadow.json/.md` | 189 dev 报告：437 findings（confirmed 92 / uncertain 118 / rejected 218 / warning 9）。A=仅 uncertain 触发 118 条（62.4/100样本）；B=uncertain 或 confirmed+high+conf<.85 触发 126 条（66.7/100样本），189份 cap2 调用共 103；C 冲突/边界口径 336 条（177.8/100样本）。**只是调用量影子，不是收益/准确率**。 |
| task-28 真实视觉 Canary | `scripts/real_vision_canary.py`、`reports/fusion/real_vision_canary.json/.md`、`real_vision_canary_work/` | 既有 glm-4v-flash/base64 真实端点：**Gate A 2/2 PASS**，HTTP 7/7、0失败、22272 tokens、50.7s、analysis_errors=[]；正例 flammable confirmed(.99)，正常对照仅1条rejected；仅2张合成图缩减canary，不是完整5+2 Gate B/准确率；未调Kimi/Moonshot。 |
| task-29 storage pilot | `scripts/storage_precheck_pilot.py`、`reports/fusion/storage_pilot_report.md`、`reports/fusion/storage_pilot/` | **3 张真实 EHS 试剂柜照片**（不在189/blind_v1）经 glm-4v-flash 产生 **3 条有效 storage-sidecar-v1 observations**，字段完整率 24/24；**shadow candidates=0**（mixed/acc/ bagged 均 false）；3/3 通过 `load_sidecar` 与 shadow 重算；首轮 3 次因 max_tokens 2048 超 GLM 上限被拒，修正后新 run 成功。仍 candidate/shadow-only、manifest 未签名、非 provenance_verified、非 release；189 仍 observations=0；shelf HOLD。 |
| task-31 GPT 素材 | `reports/defense/evolution_gpt/inputs/{sanitized_chat_log.md,evolution_timeline.md,outline_for_gpt.md,sources.json}` | 脱敏聊天记录/进化时间线/给GPT提纲/来源索引；GPT 当前供应商不可用（未充值），最终 PDF/PPT 等 GPT 恢复，未用别模型冒充。 |
| task-32 替代架构 | `reports/fusion/architecture_radical_options.md` | 8 个候选：A1 假设驱动验证 HDV（枢纽）、A2 主动取证 crop+OCR、A3 开放词表检测+关系推理、A4 双模型分歧当不确定性、A5 选择性升级级联、A6 事件级视频、A7 风险账本、A8 人机分诊。**关键发现：blind_v1 当年11个TP里9个来自 focused 直出 confirmed；13/16 confirmed finding是FOCUSED-DS-*（Lead 重新数 JSON 核实）。** 50eb060 后 focused 只 uncertain，按现行代码重放旧盲测 TP 很可能从 11→2（构造推断，未重跑、禁止重跑）；active crop_region 在 blind_v1/normal30 avg_tool_calls=0 是死代码。建议先做 HDV 离线回放+focused facts-only 回灌+主动取证，而非复活直出 confirmed。 |
| task-33 提示词重构 | `reports/fusion/prompt_redesign_proposal.md` | P1 感知 facts 优先+逐类三态检查（候选对象/checked_not_found/unable_to_check）、对象可见依据、location 九宫格+bbox、置信度锚点；P4 focused 只做不确定对象 facts-only 永远不升级；P2 两阶段 hypothesis→可见证据+正常替代解释→分类；P3 四问自检/拒答；附严格 schema/反例/解析兜底/A-B 计划，不碰 blind_v1。 |
| task-34 真实失败数据计划 | `reports/fusion/failure_data_plan.md` | 8FN 根因：VLM 感知遗漏 4/8（50%）→prompt容器/火焰清单+材质回退；规则身份门误杀 2/8（25%，blind_002/013）→容器证据 gate/有条件放宽；错类+GT冲突各1。建议 blind_v2 扩到 n≥80（reagent/flammable各~20+难负例15%）、双标仲裁冻结一次、per-class recall≥0.70停止条件最多3轮；临时标签非金标。 |
| 人工复核（用户进行中） | `reports/real_ehs_blind_v2_adjudication/human_review_hard25.csv`、`no_label_human_review.csv`、`human_reply_log.md`、`build_v2_人工复核包_20261219.zip` | 用户第1~5批微信判决已回填：硬分歧 24/25（0027待判），top10 10/10；部分条目 risk_type/证据取所选票并注明，0019/0041=partial user override，0097/0117=no override；授权pending、未冻结、非金标。 |

## 全量回归

- **1356 passed / 2 skipped / 2 xfailed / 3 warnings**（31.5s；含 test_model_roles 295、test_second_opinion_review 17）。
- 默认路径/配置未改变；新增模块全部默认 off/未接主流程；blind_v1 未重跑/未调参；blind_v2 未冻结。

## 决策提醒（必须向用户如实说明）

1. **合规↔召回交换**：50eb060 把 focused 改 uncertain 是对的安全修复；但旧 blind_v1 的 11 TP 中约 9 个来自 focused 直出，当前 HEAD 重放同一批真实图极可能只剩规则 2 TP、弃权约 73.7%（推断，不可拿 blind_v1 重跑验证）。所以当前代码不能继承旧 42.11% 的“召回成绩”；也不能退回旁路。下一步优先 `focused facts-only → 规则重入`（A1/HDV），先在 dev/合成 shadow 验证。
2. **主动取证是死代码**：blind_v1/normal30 avg_tool_calls=0，crop 从未被 VLM 主动触发；应改成“不确定项驱动 crop/OCR 定点重问”，硬预算。
3. **存储 pilot 只到 candidate**：3 条真实 obs 均未命中混放，所以 shelf 仍 HOLD，189 additive 仍 `no_real_storage_sidecar`；不能宣称 storage 替换成功。
4. **Canary PASS 仅链路**：2 张合成、glm 可用，不是准确率/完整验收。GPT 版 PDF/PPT 等 OpenAI 余额恢复后再做。

## 下一批可接活

1. HDV 离线回放（用既有 dev/合成报告，不调 API）与 focused facts-only 桥接器单测。
2. crop/OCR 主动取证原型（不确定项驱动、预算封顶）+ dev shadow。
3. 第二意见真实 A/B（仅 dev，先选 uncertain 子集；需批准 API 预算）。
4. 按提示词提案做 A/B1/B2（合成全集+dev19/dev30；不碰 blind_v1）。
5. 人工继续标 0027、12条P2；完成后生成一致性/冻结草案（授权未到不冻结）。
