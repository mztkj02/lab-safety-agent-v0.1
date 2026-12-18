# 真实视觉 Canary 报告（低量合成样例）

- 生成时间：2026-12-19T02:29:25+08:00
- 分支 / HEAD：`1218noon` / `0a92a32`
- 结论：**PASS** — Gate A 全过：真实视觉调用、非 simulated、结构化 facts/报告可解析、风险输出存在。链路 canary 通过；识别观察见 §4（仅 2 张合成样例，不是准确率或完整 §6 验收）。
- 范围：用本机既有已配置视觉端点（open.bigmodel.cn / glm-4v-flash / base64）对 data/synth 合成样例执行 1 次直连视觉+JSON 探针 + 1~2 张 SafetyAnalysisPipeline.analyze；只验证真实链路与结构化产出，不是准确率评测。

> 本报告只验证「真实视觉调用 + 结构化产出」的接入链路：样本是 `data/synth` 的文生图合成图，不是实拍，也不是准确率评测；不得把本结果写成真实识别准确率。本次只跑 1 张正例 + 1 张正常对照的缩减 canary，不等于 onboarding §6 的完整 5+2 验收。

## 1. 结论摘要

| 项目 | 结果 |
| --- | --- |
| 直连视觉+JSON 探针 | `ok`（gateway_reachable=True，parse_ok=True） |
| Pipeline Gate A（mode=api / 非 simulated / model_calls≥1 / analysis_errors 空 / facts+报告 JSON 可解析 / 风险输出存在 + 两项附加） | **PASS**（2/2 张） |
| 识别观察（informational，非准确率） | expected_match（1 正例命中 confirmed + 正常对照无 confirmed/warning；仅 2 张，非完整 Gate B） |
| HTTP 调用量（探针 + Pipeline） | 尝试 7 / 成功 7 / 逻辑请求 7 / 重试 0 |
| tokens（响应 usage 汇总） | prompt 20398 / completion 1874 / total 22272（usage 缺失 0 次响应） |
| 失败原因 | 无（无预检阻塞、无 HTTP 失败、无 analysis_errors） |

## 2. 脱敏配置（不含 Key）

| 项 | 值 |
| --- | --- |
| base_url | `https://open.bigmodel.cn/api/paas/v4`（host=`open.bigmodel.cn`） |
| model | `glm-4v-flash` |
| image_format | `base64` |
| has_api_key / key_source / override_env | True / `env` / False |
| temperature（生效） | 0.0 |
| timeout（生效） | 90 s |
| SAFETY_LLM_RATE_LIMIT_RETRIES（本次进程内） | 1（仅用于低量有界等待；未改 .env/configs） |
| max_tokens / reasoning_effort | None / None |
| 行为开关（SAFETY_RECHECK / SAFETY_FOCUSED_DS_REVIEW / SAFETY_PPE_ZOOM / RISK_FORECAST_ENABLED） | SAFETY_RECHECK=False / SAFETY_FOCUSED_DS_REVIEW=False / SAFETY_PPE_ZOOM=False / RISK_FORECAST_ENABLED=False |
| Kimi Code / Moonshot | 未调用；KIMI_CODE_API_KEY 只读存在性=False；非智谱端点已阻止 |
| 策略 | `configs/strategy_current.json` version=`v0.9-rules-fast` sha256=`f48d52be76c54a1e…` |
| Key 安全 | Key 未打印、未写入；仅用于错误脱敏与泄漏守卫；secret_guard={"key_printed": false, "key_written": false, "checked_before_write": true, "rule": "写文件前检查序列化后的 JSON/MD 不含真实 Key 值；work_dir 内文本文件做精确值脱敏", "work_dir_scrub": {"files_scanned": 6, "files_redacted": [], "occurrences_replaced": 0}} |

## 3. 直连视觉+JSON 探针

- 端点：`OpenAICompatibleVisionLLM.analyze_images`，task=`canary_probe`，同一合成图 `data/synth/synth_flammable_near_heat_02.jpg`
- 状态：`ok`；gateway_reachable=True；parse_ok=True；耗时 2427 ms
- HTTP：尝试 1 / 成功 1 / 失败 0 / 逻辑请求 1 / 重试 0；tokens：prompt 1610 / completion 75 / total 1685（usage_missing=0）
- 解析出的 JSON 键：`has_fire_or_heating, is_lab, people_count, scene, visible_items`
- 视觉描述（脱敏截断）：一个有燃烧蜡烛和实验用品的桌面
- 输出预览（脱敏截断）：`{"scene": "一个有燃烧蜡烛和实验用品的桌面", "is_lab": true, "people_count": 0, "has_fire_or_heating": true, "visible_items": ["蜡烛", "玻璃瓶", "量筒", "纸巾卷"]}`

## 4. Pipeline 真实 `analyze`（`SafetyAnalysisPipeline(project_root, configs/strategy_current.json)`，未 force_mock）

| 样例（合成） | 合成标注 | mode | LLM 类/mode | model_calls | HTTP 尝试/成功 | 耗时 wall/duration (ms) | tokens total | analysis_errors | findings | facts | 风险输出 | Gate A |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `synth_flammable_near_heat_02` | `flammable_near_heat` | `api` | `OpenAICompatibleVisionLLM` / `api` | 3 | 3/3 | 33439/33432 | 11643 | 0 | 5 | 可解析 | 存在 | **PASS** |
| `synth_confuse_04` | `normal` | `api` | `OpenAICompatibleVisionLLM` / `api` | 3 | 3/3 | 14630/14627 | 8944 | 0 | 1 | 可解析 | 存在 | **PASS** |

Gate A 逐项（core = 脚本任务要求 + facts/报告 JSON 可解析；附加两项来自 onboarding §6.4）：

| 样例 | mode_api | llm_not_simulated | model_calls≥1 | analysis_errors空 | facts可解析 | 报告JSON可解析 | 风险输出存在 | config.model一致 | findings合法 | 无simulated | core_all | all |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `synth_flammable_near_heat_02` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| `synth_confuse_04` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |

### 4.1 `synth_flammable_near_heat_02`

- 合成标注：`flammable_near_heat`；画面依据（manifest）：酒精灯点燃，旁边敞口的乙醇瓶与纸巾距离仅数厘米
- 输入：`data/synth/synth_flammable_near_heat_02.jpg`（sha256=`bffc2e99c391ee30…`）；运行状态：`ok`；异常：无
- 报告：`reports/fusion/real_vision_canary_work/synth_flammable_near_heat_02_report.json`（exists=True，150370 bytes）；MD exists=True；report_json_error=None
- `mode`=api，`llm.is_simulated`=false 校验=True，`model_calls`=3，`analysis_errors`=[]，`duration_ms`=33432，`wall_ms`=33439
- 调用/重试：HTTP 尝试 3 / 成功 3 / 失败 0，逻辑请求 3，重试 0，按 task={"lab_inventory": 1, "perception_combined": 1, "perception_obstruction": 1}
- tokens：prompt 10261 / completion 1382 / total 11643（usage_rows=3，usage_missing=0）
- facts：frames=1，nonempty=True，summary=[{"frame": "synth_flammable_near_heat_02.jpg", "keys": ["chemical_equalities", "inventory", "items", "obstructions", "ppe_checks", "reagent_checks", "reagent_rechecked", "relations", "scene_description", "scene_zone", "source_image", "spills", "zones"], "field_count": 13, "nonempty": true, "json_roundtrip_ok": true}]
- 风险输出：findings=5，rule_findings=5，risk_output_present=True
  - findings：
    - `flammable_near_heat` / status=`confirmed` / severity=`high` / confidence=0.99 / location=左下角；evidence：工作中的点燃的蜡烛与已确认易燃/可燃物透明塑料瓶相距 直接接触/紧贴（像素级紧邻，框间隙约 8%），同台面且无有效防火隔挡；rule_ids=['RR-FLAMMABLE-HEAT-001']
    - `reagent_management` / status=`uncertain` / severity=`uncertain` / confidence=0.49 / location=左下角；evidence：标签状态未知，且没有可见 GHS/可读标签证据；rule_ids=['RR-REAGENT-LABEL-001']
    - `spill_or_obstruction` / status=`rejected` / severity=`uncertain` / confidence=0.0 / location=center of the image；evidence：该物品明确不构成通道阻塞；rule_ids=['RR-SPILL-OBSTRUCTION-001']
    - `spill_or_obstruction` / status=`rejected` / severity=`uncertain` / confidence=0.0 / location=left side of the image；evidence：该物品明确不构成通道阻塞；rule_ids=['RR-SPILL-OBSTRUCTION-001']
    - `spill_or_obstruction` / status=`rejected` / severity=`uncertain` / confidence=0.0 / location=right side of the image；evidence：该物品明确不构成通道阻塞；rule_ids=['RR-SPILL-OBSTRUCTION-001']
- 识别观察（informational）：{"kind": "positive", "expected_risk_type": "flammable_near_heat", "matching_count": 1, "matching_statuses": ["confirmed"], "expected_confirmed": true, "result": "pass"}
- traces：3 条，其中 error 非空 0 条；无

### 4.2 `synth_confuse_04`

- 合成标注：`normal`；画面依据（manifest）：【易混淆】地面干燥，只是窗光形成的长条反光与阴影，容易被误判为液体洒漏
- 输入：`data/synth/synth_confuse_04.jpg`（sha256=`a59f5e423a083854…`）；运行状态：`ok`；异常：无
- 报告：`reports/fusion/real_vision_canary_work/synth_confuse_04_report.json`（exists=True，29678 bytes）；MD exists=True；report_json_error=None
- `mode`=api，`llm.is_simulated`=false 校验=True，`model_calls`=3，`analysis_errors`=[]，`duration_ms`=14627，`wall_ms`=14630
- 调用/重试：HTTP 尝试 3 / 成功 3 / 失败 0，逻辑请求 3，重试 0，按 task={"lab_inventory": 1, "perception_combined": 1, "perception_obstruction": 1}
- tokens：prompt 8527 / completion 417 / total 8944（usage_rows=3，usage_missing=0）
- facts：frames=1，nonempty=True，summary=[{"frame": "synth_confuse_04.jpg", "keys": ["chemical_equalities", "inventory", "items", "obstructions", "ppe_checks", "reagent_checks", "reagent_rechecked", "relations", "scene_description", "scene_zone", "source_image", "spills", "zones"], "field_count": 13, "nonempty": true, "json_roundtrip_ok": true}]
- 风险输出：findings=1，rule_findings=1，risk_output_present=True
  - findings：
    - `spill_or_obstruction` / status=`rejected` / severity=`uncertain` / confidence=0.0 / location=center of the image；evidence：观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选；rule_ids=['RR-SPILL-OBSTRUCTION-001']
- 识别观察（informational）：{"kind": "normal_control", "expected": "不得出现 confirmed 或 warning 的任何风险 finding", "violations": [], "result": "pass"}
- traces：3 条，其中 error 非空 0 条；无

## 5. 调用量与 token 汇总

| 阶段 | HTTP 尝试 | HTTP 成功 | HTTP 失败 | 逻辑请求 | 重试 | prompt tokens | completion tokens | total tokens | usage 缺失 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| probe | 1 | 1 | 0 | 1 | 0 | 1610 | 75 | 1685 | 0 |
| pipeline | 6 | 6 | 0 | 6 | 0 | 18788 | 1799 | 20587 | 0 |
| 合计 | 7 | 7 | 0 | 7 | 0 | 20398 | 1874 | 22272 | 0 |

- `report.model_calls` 汇总：6；探针逻辑请求：1；注意 `report.model_calls` 只统计成功的 HTTP 调用，HTTP 成功但 JSON 解析失败时仍可能计入调用但会进 analysis_errors。

## 6. 失败原因与脱敏错误摘要

- 无：预检无阻塞，直连探针 `ok`，Pipeline 每张 Gate A 全过，`analysis_errors` 为空，HTTP 无失败尝试。

## 7. 边界与未覆盖项

- 仅验证接入链路（真实视觉请求 + 结构化 JSON + 报告落盘），不是准确率评测；样本全部为 data/synth 文生图合成图，不是实拍，不得写成真实场景准确率。
- 本次只跑了 2 张合成样例（1 张正例 + 1 张正常对照的缩减 canary），不是 onboarding §6 的完整 5 正例 + 2 正常对照（7 次）Gate B；不能声称完整 canary 识别验收通过。
- 仅验证本机既有配置的智谱端点（host=open.bigmodel.cn，model=glm-4v-flash，image_format=base64）；未验证其它平台/模型/图片格式。
- Kimi Code / Moonshot 等非智谱端点默认不调用（KIMI_CODE_API_KEY 仅只读检查为 present=False）；未尝试、未验证 Kimi Code 温度/UA 合规路径。
- 未跑 blind_v1；未修改 src/tests/configs；未提交 git；只写 scripts/real_vision_canary.py、reports/fusion/real_vision_canary.json|.md 与 real_vision_canary_work/。
- packaging_damage / container_bulging 不在默认事实入口，未纳入 canary；7 类覆盖未验证。
- model_calls 取自报告（仅统计成功的 HTTP 调用）；tokens 取自响应 usage（缺失时如实标记 usage_missing，不估算）；未计量费用与缓存/折扣。
- 为低量有界等待，脚本仅在当前进程内把 SAFETY_LLM_RATE_LIMIT_RETRIES 设为 1（控制 429/5xx 重试次数），未改 .env/configs；其余识别开关保持默认关闭。
- 探针对同一个合成图额外发 1 次真实视觉请求，用于区分网关不可用与 Pipeline 链路问题；探针 usage 计入 totals.probe，不计入 report.model_calls。

## 8. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe -X utf8 scripts\real_vision_canary.py --dry-run   # 只读预检，不发请求
.venv\Scripts\python.exe -X utf8 scripts\real_vision_canary.py            # 真实运行（2 张合成样例）
```

- 汇总 JSON：`reports/fusion/real_vision_canary.json`
- 汇总 MD：`reports/fusion/real_vision_canary.md`
- Pipeline 原始输出目录：`reports/fusion/real_vision_canary_work`（含各样例 `_report.json` / `_report.md` 与 `tool_calls.jsonl`）

---
*生成器：`scripts/real_vision_canary.py`（schema `real-vision-canary-v1`）。Key 未打印/未写入；本报告由脚本根据真实运行结果生成，不硬编码成功。*

## 9. 收尾复核（人工补充，2026-12-19）

- 实跑命令：`.venv\Scripts\python.exe -X utf8 scripts\real_vision_canary.py --max-images 2 --verbose`（默认 2 张 `data/synth` 合成样例：`synth_flammable_near_heat_02` 正例 + `synth_confuse_04` 正常对照）。进程退出码 **0**，端到端耗时 **50.7 s**（探针 2.4 s + Pipeline 33.4 s + 14.6 s）。
- 复核结果：汇总 JSON 与 MD 一致——`verdict.overall=PASS`、`flow_canary_verdict=PASS`、Gate A **2/2 PASS**；直连探针 `ok`（HTTP 1/1、`parse_ok=true`、2427 ms、1685 tokens）；Pipeline HTTP **6/6**（单张各 3 次：`lab_inventory` / `perception_combined` / `perception_obstruction` 各 1）、`report.model_calls=6`（3+3）、`analysis_errors=[]`、`failures=[]`、traces 错误 0；合计 HTTP **7/7**、重试 **0**、失败 **0**、tokens **22272**（prompt 20398 / completion 1874，usage 缺失 0）。未出现非 2xx、429、401 或超时（原始报告中的数字 429 仅为浮点坐标/bounding box 数值，非 HTTP 状态码）。
- 识别观察（informational，不是准确率，也不是完整 Gate B）：正例 `synth_flammable_near_heat_02` 命中 `flammable_near_heat` 且 `status=confirmed`（confidence 0.99，另 2 条 `uncertain/rejected`）；正常对照 `synth_confuse_04` 仅 1 条 `rejected`（反光/阴影未误报为洒漏），无 `confirmed/warning`；两张合计记为 `expected_match`。完整 §6 的 5 正例 + 2 正常对照 Gate B **未运行**，不得据此声称识别验收通过。
- 脱敏复核：独立加载本机 Key 后扫描全部 9 个产出文件（2 个汇总文件 + 7 个工作目录文件），真实 Key 精确命中 **0**；`sk-` 前缀串、Bearer 令牌、认证头赋值、`<24+hex>.<secret>` 形态与 `api_key=` 带值写法等常见凭据形态命中 **0**。汇总 JSON/MD 不含 Key；`config_redacted` 仅含 `base_url`/model/格式/`has_api_key=True`/`key_source=env` 等布尔与标签。`run_stdout.log`/`run_exit.txt` 原为 PowerShell `Tee-Object` 输出的 UTF-16，已转 UTF-8 便于审阅（仅日志格式整理，不改变内容结论）。
- 运行时最小修正（1 行）：`_resolve_synthetic_images` 原先对 `synth_*.jpg` 这类 bare 文件名只查项目根目录、不查 `data/synth/`，导致默认参数和示例命令在 dry-run 即报「合成样例不存在」；补充带后缀时尝试 `SYNTH_DIR / raw` 后，`--dry-run` 在默认 2 样本下 `preflight_ok=True` 并返回 0。其余预检/调用/写盘/脱敏逻辑未改；未改 `src`/`tests`/`configs`/`.env`，未跑 blind_v1，未提交 git（HEAD 仍 `0a92a32`）。
- 下一步（建议，需 lead 决定/另行批准）：
  1. 若需要完整 **Gate B / onboarding §6 验收**：另行批准 5 正例 + 2 正常对照（7 张 Pipeline 调用 + 探针）的一轮，并重新记录完整报告；本次 2 张缩减 canary 不可替代。
  2. 若只需接入链路健康检查：本次已足以说明当前配置（`open.bigmodel.cn` / `glm-4v-flash` / `base64`）下真实视觉调用、结构化 facts 与报告落盘可用；后续可按需定期低量重跑 `--dry-run` 或同命令 2 张。
  3. 完整验收时建议重点关注正常/易混淆对照是否出现 `confirmed/warning` 误报，以及正例除 `flammable_near_heat` 外的 `uncertain` 条目处理；不要将本次 `expected_match` 写成准确率指标。
  4. 脚本当前未纳入版本库（未跟踪）；是否提交或纳入例行检查由 lead 决定。
