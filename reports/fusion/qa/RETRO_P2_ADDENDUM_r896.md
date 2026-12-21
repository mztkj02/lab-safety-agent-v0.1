## 15 v2.0 增补：P2 清零与残余修复（01:37–04:00）

> **读者先看本节。** 第 1–14 章、附录 A 与附录 B.1–B.5 是 2026-12-22 00:40 的 v1.2 基线稿；其中“P2 334 只少量顺带修”“2 xfailed”“3736 passed”“P1 残余”等说的是**当时**。用户 01:37 要求“先把这些还没修的都修完……我要一个能用的不是能运行的 bug”后，从 01:37 到 04:00 做完了这一轮。**当前状态以本节为准；前文与本节冲突时，以本节为准。** 准确率/独立测试集结论没有变：仍是研究原型，四条硬线没有独立达标，约 62%、NO-GO。

### 15.1 当前终态（04:00）

| 项 | 终态 |
|---|---|
| 分支 / 代码提交 | `1221night`；代码 HEAD **`8101ee2`**（`r896 P2 cleanup: 334/334 dispositioned + residual P1/E2E; full pytest 4273 passed`）；未 push。此前 `2edce92`（P1 清零）、`fc97d37`（v1.2 复盘稿）。 |
| 代码改动量 | `8101ee2`：**154 个文件，+19,457 / −2,121 行**（代码/测试/配置/UI/报告辅助，主要是逐条 P2 修复、红→绿测试和最后接线）。 |
| 全量回归 | **`4273 passed, 2 skipped, 6 warnings in 165.12s`，exit 0，0 xfailed**（`full_pytest_final_r896.txt`；命令 `.venv\Scripts\python.exe -m pytest tests -q --tb=short`）。 |
| 证据链审计 | `EVIDENCE_AUDIT_r921`：12 文件 **133 passed in 15.31s，0 xfailed**（`pytest_evidence_after_p2_final12.txt`，在最终 server 改动后复跑）。 |
| P2 原 334 条 | **fixed 305 / already_fixed 21 / wontfix 8 / handoff 0 / missing 0**。逐条终账见 `P2_CLOSURE_LEDGER_r896.md/.json`。 |
| 之前 P0/P1 | P0 5/5、P1 91/91 原始 ID（87 独立）、UX P1 6/6 的前轮结论不变；另补了 PF-03、CT-01、FB-09、PIPE-01、MR-01、EA 等残余（有边界，见 §15.4）。 |
| 准确率 / 验收 | **没有新增独立测试集。** 无独立金标、无端到端真实 VLM/RTSP 验收；约 62%、NO-GO 的口径不变。测试转绿不等于验收。 |

### 15.2 P2 334 条：全部有处置，0 条开放 handoff

- 01:38 生成 `P2_TRIAGE_r896.md/.json`，按唯一 owner 分派 334 条；各 owner 写 `p2_status_audit-*.json`、`P2_FIX_audit-*_r896.md`、`p2_tests_audit-*.txt`，每条有 `fixed | already_fixed | wontfix | handoff` + 理由/测试。
- **最终对账**：原 334 个 ID 统一去掉 `R896-` 前缀后归并（例：`R896-S3-03`=`S3-03`、`RULES-09`=`R896-RULES-09`），状态优先级 fixed > already_fixed > wontfix > handoff；**fixed 305（新增 300 + 最后 5 条 handoff 全部接完）、already_fixed 21、wontfix 8、handoff 0、missing 0**。见 `P2_CLOSURE_LEDGER_r896.md/.json`。
- 最后 5 条 handoff 的收口：
  - **PREFS-04 告警升级/值班确认**：新增 `src/alert_escalation_runtime.py`（RLock + 原子 `escalation.json`）；`/api/analyze` 触发告警后 ingest+tick；`GET /api/alerts/escalation`、`POST /api/alerts/escalation/<id>/ack|resolve`；事件复核页有值班确认/处置 UI 与 15s 轮询。边界：无独立 daemon 定时器，tick 靠 analyze 完成、`/api/alerts*` 读取与页面轮询。
  - **PREFS-10 incident/风险台账**：`src/analysis_observers_r896.py`；`create_app` 建 `IncidentService`/`RiskLedger`，新报告 import 后 `observe_after_analyze`（observer 异常不影响 analyze）；`GET /api/incidents`、`GET /api/risk-ledger` 与事件页展示。ledger `container_id` 为 report 作用域 `report_id:instance_id`。
  - **PT-04 模板接入分析**：pipeline 真消费用户模板（校验/注入拒绝/≤20k/记录 id version sha256）；`/api/analyze` 可选 `template_id`→`PIPELINE_POOL.analyze(...)`，异常→400，不暴露路径；`pipeline_wired=true`；UI 模板选择器只列 risk 模板，默认“策略默认”不传。报告 `config.prompt_template` 留痕（不存全文）。边界：模板正文直接用作 perception/baseline prompt，必须符合 findings JSON 契约；内置“风险盲评”模板口径不同，UI 已提示。
  - **PF-06 orchestrator 档案消费**：feedback 侧 `orchestrator_profile_candidates` / `build_orchestrator_llm_call`；`/api/feedback-tuning/draft` 用它按 `profile_id` 选档案，未配置/无 key 安全 400；UI 可选用途为 orchestrator 的档案，文案改为“生成反馈 prompt 草案、opt-in、applied=False、需人工确认”。不联网的 fake 测试覆盖。
  - **POLICY-03 risk policy 接线（限定范围）**：`evaluate_risk` 默认加载并校验 `configs/risk_policy_r746.json`，**41 个参数中 8 个已真影响默认规则**（flammable 4、spill 2、container 2），其余 33 个明确仍 shadow-only；`default_pipeline_wiring()` 只读契约 + 测试锁 wired 8/shadow 33，fully_wired False。不是“41 个全生效”。
- 另外顺带接上的 P2 后续：**SO-03** 由既有 `review.secondary` shadow 接线 + 3 条 e2e 锁定；**PREFS-14** dispatcher 消费 `preferences.model_policy`；**LLM-07** 上游 usage；**PIPE-08/PREFS-08/R883-P3-11/12** 等已在前段收口；**W3-BR-12** 服务端/UI 同口径；**CT01-FLAKE-01** 同微秒输出目录碰撞。**LLM-10** 安全回归：非法 dispatch policy（如 `local-only/local_olny`）不再回退成无 policy 守卫的直连；补 12 条安全测试。
- 8 条 `wontfix` 是经复核的**既定设计/非缺陷**，有既有契约测试锁定，不改（否则会改坏已冻结评分口径或旧配置语义）：
  - `BF-01`（WBF n_boxes 含同源多个框是 r813 冻结口径）、`TR-03`（全局 min_confidence 是 tracker 前硬下限）、`R896-MD-08`（Dispatcher.max_attempts 是候选预算，单候选 fail-fast 有意）、`R896-POLICY-05`（param_sources 记初始来源，覆盖状态用 user_modified 等，按 schema）、`W3-EV-23`（6 个非 Qwen adapter 明示 enabled=false / inference not implemented，不是假装可用）、`W3-LAB-16`（`{}`/`normal`→全部视觉风险是 legacy 兼容）、`W3-LAB-17`（tracking 事件→视觉风险是明示映射）、`W3-MISC-13`（evidence_geometry 只作离线 dry-run 测量；上线要另接 pipeline，不是内部缺函数）。

### 15.3 残余 P1 / E2E / 证据链（本轮补上）

- **证据链 EA 全收口**：r921 起点仍是 5 个 strict xfail（EA-05/06/08×2/09；EA-07/10 早前已修）；本轮修 all to pass，并清历史 r870 的 2 个 xfail。**133 passed, 0 xfailed**。EA-05 加 `evidence_review_anchors` 双链锚；EA-06 验证 audit hash chain 再信 rollback 豁免；EA-08 run ledger 绑定 alert 行 canonical digest + 存在性（篡改/删除都检出）；EA-09 rollback 同时回卷 alerts.jsonl 与 AlertDebouncer state。server `/api/alerts` 也改为调 `verify_alert_bindings`：篡改/缺失行强制 `verified=false/not_trusted/invalid/confirmed=false`，正常 contract 不变。边界：锚与 events 同库，不是外部 witness；legacy review 无锚。
- **PF-03 密钥静态加密**：新增 `src/secret_store_r896.py`，Windows DPAPI（CurrentUser，`dpapi:v1:` token）+ keyring/env 引用 fallback；`model_profiles.json` 与旧 `llm_config.json` 的 API key 首读自动迁移为密文，`.bak` 清空 key；损坏/跨用户密文视为空 key，不崩不误用；server `/api/settings` 改为**写盘前**加密，消除上轮“先明文落盘再加密”的极小崩溃窗口。边界：DPAPI 同机同用户；跨 Windows 用户不可解；Git 历史/旧备份仍可能含旧 key；非 Windows 无 keyring 拒写。
- **CT-01 成本门**：`CostTracker.reserve_call/settle_reservation/release` 原子预留上界；未知价且无 `max_cost_usd` → 首请求前拒绝；server 的 `/api/analyze` 三个主 LLM 方法与 `/api/benchmark/run` wrapper 接 reserve→call→settle，异常/无 usage 必 release，`Dispatcher` 最坏上界先占。**残余边界**：video/stream 不走这个成本门；未知价上界仍是调用方承诺的最坏单次值。
- **MR-01 模型角色独立性**：`perception.primary` 是主感知角色，不是 shadow reviewer；没有任何实际 primary 接线时，不允许给 `review.secondary` 声称独立（`_primary_source_wired=False`，`independence` 还需非空 reasons）。primary enabled 仍 loud 拒绝。默认 off、开启只写 shadow、异常 fail-open 不改 finding；新增 7 条测试。
- **PIPE-01 camera_id 主链验收**：新增 3 条 Flask `create_app + test_client` multipart 集成：同 camera_id 两帧不同 PNG→第2帧 streak2、alert_triggered、/api/alerts 1 条；无 camera_id 仍 upload:<report_id> 独立 scope；不同 camera 不串。**未做真实摄像头/真实 VLM 的 E2E**，视频端仍不消费 camera_id。
- **FB-09 真 Flask 往返**：新增 2 条 `tests/test_p1_fb09_e2e_r896.py`：真实 Flask test_client 全链 + 一条 `make_server(127.0.0.1:0)` + urllib 真 HTTP；opt-in→review-queue→change-type→feedback→preview→draft，fake provider，draft applied=False/pending，草稿前后除临时报告外配置字节不变。**残余**：仍是 fake provider，无真模型网络调用。
- **UI1-02（尚未做）**：原审计是 `retention_days` 自动清理旧数据；本轮没有新增自动清理/定时删除 API，保留“如实说明 + 可复制手动清理命令”边界。本轮另实现的是 UI2-09 的“清除已保存 API Key”按钮/接口，不是 UI1-02，不能混称。
- **UI4-18（尚未做）**：后端 outcome 修正后，历史旧报告/PDF 没回填。
- **真实 E2E（尚未做）**：真 RTSP/HLS 摄像头、真实 VLM 全流程、真浏览器点击、独立测试集/独立金标、证据链外部 witness——均未验。`EA-05` 锚只是同库 anchor，不是第三方时间戳。
- 新接线的更多回归证据：`P2_SERVER_FINAL_INTEGRATIONS_r896.md`（PT-04/PF-06/PF-03/clear-key）、`SERVER_FINAL2_r896.md`（告警验证/CT-01/retention 边界）、`EVIDENCE_AUDIT_r921.md`、`FIX_PF03_FINAL_r896.md`、`FIX_CT01_FINAL_r896.md`、`FIX_FB09_E2E_r896.md`、`FIX_PIPE01_VERIFY_r896.md`、`FIX_MR01_r896.md`。

### 15.4 最终验证与仍不能说的话

- 最终命令：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **4273 passed, 2 skipped, 6 warnings in 165.12s**（`reports/fusion/qa/full_pytest_final_r896.txt`）。这是从 v1.2 的 3736 passed 起的**同一 `tests/` 全量**；此前 4202、4255 是中间快照，不算终态。
- 证据链 12 文件另跑 → **133 passed in 15.31s，0 xfailed**（`reports/fusion/qa/pytest_evidence_after_p2_final12.txt`）。该目录的 2 个历史 xfailed 与 5 个 strict xfail 均已不再存在。
- 代码：**`8101ee2`，154 files, +19457/−2121**；未 push。文档 v2.0 更新另在 docs commit（不复用自己的 hash）；基线 docs commit 为 `fc97d37`。未重启活服务、未删数据。
- **仍然不能说**：不能说“四条硬线都达标/通过验收/没有 bug”；不能说“真实 RTSP、真实模型、真浏览器端到端已验证”；不能说“独立测试集准确率”；不能说“所有 P2 都改成 fixed”——准确说是 **334 条全部有处置：305 修、21 前轮已修、8 经核为设计/非缺陷，0 open handoff**。不能说“UI1-02/UI4-18 已完成”；它们仍是上面的未做边界。
- **下一步**：独立金标 + 真 RTSP/真 VLM 的端到端验收、UI1-02 retention 与 UI4-18 旧报告回填、真机 UI 走查。这些没有在本轮伪装成已完成。
