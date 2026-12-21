# PROFILES WIRING r893 — 收尾验证报告

- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`（不 commit；未改真实 `configs/` 与真实花费台账）
- 收尾执行：`profiles-wiring-r893c`（lead 交接：r893 代码/测试已在两次崩溃前基本写完，只缺验证+报告）
- 验证时间：2026-12-21 20:47–20:54（Asia/Shanghai）
- 结论：**三条功能均已接通可用；回归 287 passed / 2 skipped（另有 145 条相关引擎测试全过）；真浏览器 22/22 检查通过。**

## 0. 三条状态总览

| # | 功能 | 状态 | 一句话证据 |
|---|---|---|---|
| a | 调度候选接入 `profiles_for('risk')`（去重 / `SAFETY_MODEL_DISPATCH=0` 回退 / 无 profiles 不变） | ✅ 可用 | 探针：候选 `settings_llm → llm_profile(risk-vl-a)`，重复与无 Key 档案被跳过；`=0` 时 `DispatcherLLM`→`OpenAICompatibleVisionLLM`；无有效档案时候选仅 `settings_llm` |
| b | benchmark 按 profile：下拉选项走 `/api/benchmark/datasets` 的 `model_options`；`plan/run` 带 `profile_id` 按档案模型并校验 task（bbox56→recognition，risk71→risk） | ✅ 可用 | 错配 400（含中文原因），mock 也拦截；非 mock 用本机假端点实测请求带档案 `base_url/model/key`；真浏览器选档案→mock 跑通→结果标 `profile_id/profile_name/task` |
| c | 在线 analyze usage→cost（拿 usage、`est_cost_usd`、记台账） | ✅ 已做 | 探针：1M prompt + 0.5M completion → `est_cost_usd=0.600`，`ledger_written=true`，台账 2 行，`/api/cost/summary` all.calls=2；无 usage 时 `est_cost_usd=null`（不编 0） |

> 说明：`GET /api/benchmark/models` **不存在（404）**——评测模型选项来自 `GET /api/benchmark/datasets` 的 `model_options`（`bbox56` / `risk71` 两个数组）。如果外部调用方记的是 `/api/benchmark/models`，请改用 datasets 端点。

---

## 1. 回归测试（第 1 项）

命令（项目 `.venv`，Windows `cmd /c` 以拿到真实退出码）：

```
.venv\Scripts\python.exe -m pytest -q ^
  tests/test_profiles_wiring_r893.py tests/test_ui_wave2_r892.py tests/test_wiring_mainpath_r884.py ^
  tests/test_model_profiles_r888.py tests/test_dispatcher_r880.py tests/test_server_api.py ^
  tests/test_gui_controls_r855.py tests/test_gui_refresh_r838.py tests/test_anthropic_support_r873.py ^
  tests/test_prompt_presets_r868.py tests/test_cleanroom_r864.py tests/test_ui_click_fixes_r866.py
```

结果：**287 passed, 2 skipped in 40.22s，EXIT=0**（日志 `reports/fusion/qa/profiles_wiring_r893_pytest.txt`）。
2 条 skip 均为 `tests/test_server_api.py:251` 的既有权限跳过（创建符号链接/目录联接 `[WinError 1314]`，当前账户无此权限），与 r893 无关；stderr 里 ffmpeg 的 `moov atom not found` 来自既有视频用例的坏样本日志，不影响退出码与结果。

定向复核（`-k "r893 or profiles or dispatch_by_default or candidate_backends or get_llm"`）：**13 passed, 31 deselected**，
含 r893 全部 10 条 + `test_build_candidate_backends_settings_first_and_registry_enabled`、
`test_build_candidate_backends_without_key_is_empty_and_marked`、
`test_get_llm_uses_dispatcher_by_default_and_env_switch`。

补充相关引擎回归（cost + 两个 benchmark 引擎）：`tests/test_prefs_cost_r885.py tests/test_model_benchmark_r878.py tests/test_risk_benchmark_r887.py` → **145 passed in 5.79s，EXIT=0**（`profiles_wiring_r893_pytest_extra.txt`）。

r893 的 10 条测试（`tests/test_profiles_wiring_r893.py`，20:41 版）：

1. `test_benchmark_model_options_name_task_usable_and_reasons`
2. `test_benchmark_plan_and_mock_run_profile_task_validation`
3. `test_benchmark_nonmock_profile_uses_profile_endpoint_model_key`（本机 127.0.0.1 假 OpenAI 端点，不联网）
4. `test_online_analyze_usage_recorded_to_cost_ledger`
5. `test_online_analyze_without_usage_reports_null_not_zero`
6. `test_norm_usage_handles_openai_anthropic_and_empty`
7. `test_dispatcher_llm_collects_usage_single_and_multi_image`
8. `test_build_candidate_backends_profiles_order_dedupe_and_notes`
9. `test_make_benchmark_llm_call_uses_profile`
10. `test_ui_wires_benchmark_model_dropdown_and_profile_id`

---

## 2. 功能 a：`build_candidate_backends()` 接入 profiles（✅）

代码：`src/dispatcher_llm_r884.py` — `build_candidate_backends()`（L166 起），
候选顺序 **settings 当前模型 → `model_profiles_r888.profiles_for("risk")`（enabled + 勾 risk + 有 Key/本机端点，按保存顺序）→ registry enabled**，
去重键 `(base_url, model)`（保留最靠前者）；`notes["candidate_sources"]` 逐条写来源 `llm_settings / llm_profile+profile_id / registry`；Key 不进 notes。
`dispatcher_enabled()`（L121）读 `SAFETY_MODEL_DISPATCH`（默认开）；`src/llm.py` `get_llm()`（L1036）在 `=0` 时走旧 `build_vision_llm()`。

独立探针（`profiles_wiring_r893_probe.json`，`reports/fusion/qa/`；脚本在 `D:\XHHinfo\tmp\r893_probe.py`，临时工程 + 临时 profiles）：

| 场景 | 结果 |
|---|---|
| 无有效 risk 档案（仅自动生成的 default，无 Key） | `candidate_order=["settings_llm"]`、sources `["llm_settings"]`、`profiles.built=[]` → 与 r884 旧行为一致 |
| 加 5 个档案：A(risk,有Key)/B(与A同 base_url+model)/C(与 settings 同 base_url+model)/D(risk,无Key)/E(只 recognition) | `profiles_for("risk")` 视图 5 个；候选 `["settings_llm", "profile_<A>"]`，模型 `["settings-model","risk-vl-a"]`；sources=`llm_settings` + `llm_profile(A)` |
| 去重/跳过 | B：`与前面的候选重复（保留 profile_<A>）`；C：`与前面的候选重复（保留 settings_llm）`；default、D：`未配置 API Key`；E（只 recognition）根本不进 risk 候选，也不在 any source；`notes["deduped"]` 有 B、C 两条 |
| Key 泄露 | notes JSON 中 5 个 `sk-*-SECRET` 均不出现（`secret_leaked=false`） |
| `SAFETY_MODEL_DISPATCH=0` | 默认 `get_llm()` → `DispatcherLLM`；置 0 → `OpenAICompatibleVisionLLM`（`a_dispatch_switch`；对应测试 PASSED） |

边界：`profiles_for("risk")` 的视图会包含无 Key 的 enabled 档案（如 default），真正进候选前会被 `require_key=True` 与 Key 检查过滤，并在 `notes["profiles"]["skipped"]` 里写明原因；不会用无 Key 档案发请求。

---

## 3. 功能 b：benchmark 按 profile + 用途校验（✅）

端点（`app/server.py`）：

- `GET /api/benchmark/datasets`（L5030）：`payload["model_options"] = _r893_bench_model_options()`（L5041）。每个数据集（`bbox56` / `risk71`）一个数组，首项是 `value=""` 的「当前生效模型」，其后是所有 enabled 档案；选项字段：`value/profile_id/name/model/source/provider/tasks/task_label/usable/task_match/selectable/hint/disabled_reason`。
- `GET /api/benchmark/plan`（L5051）：带 `profile_id` 时用 `_r893_bench_profile_view()`（L4635）校验，错配 400；返回 `model/profile_id/profile_name/task/source`。
- `POST /api/benchmark/run`（L5085）：`profile_id` 存在则**先校验**（mock 也不跳过：L5112 注释），再 `make_benchmark_llm_call(..., profile_id=…)` 真实调用；job 带 `profile_id/profile_name/task`，`result` 带 `dataset_id/profile_id/profile_name/source/task`。
- `GET /api/benchmark/jobs/<job_id>`（L5255）取 job/result。
- **`GET /api/benchmark/models` → 404**（探针 `has_models_endpoint=404`）；模型选项只在 datasets 的 `model_options` 里。

用途映射：`_r893_bench_task()`（L4631）：`bbox56 → recognition`，`risk71 → risk`。

独立探针（`profiles_wiring_r893_probe.json` / `_probe_b.json`，TestClient + 临时工程）：

| 检查 | 结果 |
|---|---|
| datasets `model_options.bbox56` | 7 项：当前生效模型(可选/可用) + default(不可用:无Key) + A/B/C(不可选:未勾识别) + D(不可选:无Key) + E(可选/可用) |
| datasets `model_options.risk71` | 7 项：当前生效模型 + default(无Key) + A/B/C(可选/可用) + D(无Key) + E(不可选:未勾风险) |
| `POST run` risk71 + 仅识别档案 E | **400**：`模型档案「只识别」未勾选「风险分析」用途，不能用于 risk71 评测…`（mock=true 也拦截） |
| `POST run` bbox56 + 仅风险档案 A | **400**：`模型档案「风险档案A」未勾选「识别（bbox）」用途，不能用于 bbox56 评测…` |
| `GET plan` bbox56 + A | **400** 同上；`GET plan` risk71 + A → 200，`model=risk-vl-a, task=risk, profile_id=A` |
| `POST run` bbox56 + E（mock, n=2） | 202 → job done：`task=recognition`、`profile_id/profile_name=识别档案`、`source=mock`、`result.dataset_id=bbox56`、`result.task=recognition`、`mock_selfcheck=true` |
| `POST run` risk71 + A（mock, n=2） | 202 → job done：`task=risk`、`profile_id/profile_name=风险档案`、`result.task=risk`、`result.dataset_id=risk71` |
| 非 mock 真调用（pytest #3，本机假 OpenAI 端点） | 请求 `POST /v1/chat/completions`，`Authorization: Bearer <档案 Key>`，`body.model=fake-vl-r893`；返回 `model=fake-vl-r893, source=profile:<id>, task=recognition, mock_selfcheck=false`；未回落 settings 的 api.openai.com；token 记入台账且 `cost_recorded=true` |
| mock 不记账 | 真浏览器 `/api/cost/summary`：`all.calls=0`（mock 评测不写 cost 台账） |

注意：**mock 模式下 job/result 的 `model` 是 `mock-selfcheck`、`source=mock`**（不假装用了档案模型），但 `profile_id/profile_name/task` 与用途校验真实生效；真调用（非 mock）才会用档案的 `base_url/model/key`，已由本机假端点 pytest 覆盖。

---

## 4. 功能 c：在线 usage → cost（✅ 已做）

链路（`src/dispatcher_llm_r884.py` + `app/server.py`）：

1. `DispatcherLLM`：`usage_log`（L467）逐次记录 `{ts, task, model, prompt_tokens, completion_tokens, total_tokens}`；`routing_summary()`（L504 起）把 `usage` 汇总（含 `calls_with_usage`）与 `usage_log` 放进 `report.config.dispatch`；`_norm_usage()`（L374）统一 OpenAI `prompt/completion_tokens` 与 Anthropic `input/output_tokens`，无有效数字/全 0 → `{}`；`_capture_client_usage()`（L396）用于多图直连客户端抓 usage（L658 处挂接）；单图/多图路径都被 `test_dispatcher_llm_collects_usage_single_and_multi_image` 覆盖。
2. `app/server.py` `/api/analyze` 在 mainpath/wiring 之后调用 `_r893_attach_online_cost(payload)`（L3768-3769，函数在 L4553）：读 `payload["config"]["dispatch"]["usage_log"]`，每条 `tracker.record(usage, model)` 写入 r885 台账（`reports/cost_ledger_r885.jsonl`，一次 analyze = 一次 execution），并回写响应：
   - `payload["usage"] = {prompt_tokens, completion_tokens, total_tokens, calls, calls_with_usage, calls_without_usage}`
   - `payload["est_cost_usd"] = <float | null>`
   - `payload["cost"] = {recorded, ledger_written, execution_id, records[], calls_with_usage, calls_without_usage, cost_complete, unknown_price_calls, note, currency:"USD", cost_label:"est."}`
3. `ui/index.html` L4525：analyze 完成后 `loadCostSummary()` 刷新 `#costPill`（「本次 est.」）。

独立探针（`profiles_wiring_r893_probe.json` 的 `c_*`）：

- 带 usage 的假报告（2 次调用：600k+300k、400k+200k；模型 `deepseek/deepseek-v4.1-flash`）：`/api/analyze` → 200，`est_cost_usd=0.6`，`usage={prompt:1000000, completion:500000, total:1500000, calls:2, calls_with_usage:2, calls_without_usage:0}`，`cost.recorded=true, ledger_written=true, cost_complete=true, unknown_price_calls=0`，`execution_id=exec-20261221-205122-8a635e`；台账 2 行；`/api/cost/summary` → `all.calls=2, all.est_cost_usd=0.6`。
- 无 usage（`usage_log=[]`，calls=1）：`est_cost_usd=null`、`usage=null`、`cost.recorded=false`、`calls_without_usage=1`，note 写明「est_cost_usd=null 不是 0」，台账不写。
- 非 mock benchmark 也会按引擎 token 估算 `tracker.record(...)` 并 `cost_recorded=true`（pytest #3 覆盖）；mock 不写。

口径/限制（如实）：

- `est_cost_usd` 是 **est.（按 `configs/model_prices_r885.json` 估算）**，不是 provider 账单；未知单价只记 token，该记录 `est_cost_usd=null`、`cost_complete=false`、`unknown_price_calls>0`。
- 只汇总真正回传 usage 的调用；模型未回传 usage → 该调用不进 `usage_log`，`calls_without_usage>0`，不编数。
- `SAFETY_MODEL_DISPATCH=0` 的旧直连路径、mock 分析不经过 dispatcher usage → 响应 `est_cost_usd=null`（未记台账），属设计预期，不在 r893 范围内补。

---

## 5. 真浏览器验证（第 3 项，✅）

方式：Edge headless + CDP（`Edg/159.0.4402.55`），脚本 `reports/fusion/qa/profiles_wiring_r893_verify.mjs`；
隔离副本 `D:\XHHinfo\tmp\r893_browser\root`（`.env` 无 Key → mock），服务 `127.0.0.1:8160`，跑完已停止（端口已关）。
真仓库真实 `configs/`、真实花费台账未被触碰；profile 只写进隔离副本。

结果（`PROFILES_WIRING_r893_browser.json`，`ran_at=2026-12-21T12:50:54.031Z`）：
**22/22 checks passed，pageErrors=0，consoleErrors=0**；截图 7 张在 `reports/fusion/qa/profiles_wiring_r893_shots/`：
`1440_bench_initial_no_key.png`、`1440_bbox_model_dropdown.png`、`1440_bbox_rec_profile_selected.png`、
`1440_risk71_dropdown.png`、`1440_benchmark_mock_bbox_rec_profile.png`、
`1440_benchmark_mock_risk_both_profile.png`、`390_benchmark_model_dropdown.png`。

浏览器实际验证到的点：

- 评测区存在「用哪个模型评测（当前模型 / 模型档案）」下拉（`#benchModel`）与 hint；无 Key 时「当前生效模型」仍可选但标「仅 mock 自检」，真实评测需确认框/Key。
- 下拉选项来自 `/api/benchmark/datasets` 的 `model_options`：含当前模型 + 已启用档案；用途不匹配 / 无 Key 的档案置灰并写明原因；`bbox56` 可选「仅识别」档案、`risk71` 可选/自动选中双用途档案；接口与 DOM 均不回显 Key。
- 切换基准会重新拉 `/api/benchmark/plan` 并带上所选 `profile_id`；`run` 的 POST body 带 `profile_id` + `dataset` + `mock`。
- mock 跑 `bbox56`（仅识别档案）与 `risk71`（双用途档案）均成功：job/result 带 `profile_id/profile_name/task`，结果区显示档案 badge、「mock 自检」与用途；mock 后 cost 台账仍为 0。
- 390 宽手机视口评测页无横向溢出。

**验证脚本本身修了 2 处（仅 QA 脚本，非产品代码）**，均记录在此：

1. 原脚本 L286 的正则写成 `\\/api\\/...`，Node 解析即 `SyntaxError: Invalid regular expression flags`，脚本根本跑不起来 → 改为 `\/` 转义；`node --check` 通过。
2. `dropdown_label_and_hint_visible` 原先断言 hint 含加载前静态占位文案「下拉来自 /api/benchmark/datasets 的 model_options」；加载后 hint 被 `renderBenchModelHint()` 换成「已选 / 模型 / 用途 / 来源 / 是否可用 + 评测按所选档案的 base_url / model / key 真跑…」动态文案。首跑 21/22 仅此项失败 → 断言改为校验动态文案（`已选`、`base_url / model / key`、`用途校验`），重跑 22/22。这是检查过期，不是 UI 缺陷。
3. 跑之前发现隔离副本 `app/server.py`、`ui/index.html` 比真仓库旧约 1 分钟（20:41 vs 20:42 的 lead 补丁，含「当前模型无 Key 仍可选 / 档案选项 label / renderBenchModelHint / syncBenchStart 可用性」），已把真仓库最新 `app/server.py`、`ui/index.html`、`src/dispatcher_llm_r884.py` 同步进隔离副本后重跑；没有改真仓库这三份文件。

---

## 6. 文件与 SHA-256（r893 收尾时点）

| 文件 | 字节 | SHA-256 | 说明 |
|---|---:|---|---|
| `src/dispatcher_llm_r884.py` | 38726 | `308978772ba80fc284107bf80d2a379fab7fcb84aff8e415b346d6067fb1e0a5` | r893：profiles 候选 + usage 汇总（**本代理未改**） |
| `app/server.py` | 325542 | `1ef6281966eca737d3dd238c9e759f77d061d43bb77c8986ca32fa0e2dc5c8df` | r893：usage→cost、benchmark profile 校验/选项（**本代理未改**） |
| `ui/index.html` | 400312 | `67b1d5d27f3e6a63b8db3f829c3599b0af0da1e0d8dc06f73b1e690a3c485ed2` | 1 处 `r893` + bench profile 接线（**本代理未改**） |
| `tests/test_profiles_wiring_r893.py` | 30953 | `f9a0bc77bbca9d732cf544676bb2e46175ec8d637cd708c0d311bb84fd19e959` | 10 条 r893 测试（**本代理未改**） |
| `reports/fusion/qa/profiles_wiring_r893_verify.mjs` | 23271 | `c450de6e93556c4c5dab585ef1e0e0652b1b3bf192134949f07ed92ded8a790b` | **本代理修 2 处 QA 脚本问题后** |
| `reports/fusion/qa/PROFILES_WIRING_r893_browser.json` | 15798 | `c28b33aacc80b5e459946c61b375c82ec08cdfec623136a9df728c6e637086c5` | 22/22 浏览器结果（本次重跑） |
| `reports/fusion/qa/profiles_wiring_r893_verify.log` | 104 | `4a0fbc01017117afa4afafbfd2667417eccadee454d899687960e3ab4911fc61` | `CHECKS 22/22 passed, pageErrors=0 consoleErrors=0` |
| `reports/fusion/qa/profiles_wiring_r893_pytest.txt` | 632 | `3979f675a84893fcc64203c232ad4490a65fb370d8039162d8f526f987cbbae2` | 287 passed, 2 skipped |
| `reports/fusion/qa/profiles_wiring_r893_pytest_extra.txt` | 264 | `3bdd22999c8a74a7b212bbca8c264bece6b519ae20ae358984a8519ce07c141c` | 145 passed（cost + benchmark 引擎） |
| `reports/fusion/qa/profiles_wiring_r893_probe.json` | 10604 | `5db718b7c8ab270b544a1763c9cd984875d8bad801ea894518a1445e4dc80bf7` | 独立探针 a/b/c 输出（新增） |
| `reports/fusion/qa/profiles_wiring_r893_probe_b.json` | 4528 | `cef43c04a63601d341d905ecf57dd4e2b8b3d19478eae84b2a1ebb374d6d702f` | profile mock 跑 job/result 输出（新增） |
| 本报告 `PROFILES_WIRING_r893.md` | — | 写后见文件 | 新增 |

本代理实际改动的产品代码：**无**。改动仅限 `reports/fusion/qa/` 下 QA 脚本/产物/本报告（及 `D:\XHHinfo\tmp\` 的临时探针与隔离副本，不进仓库）。
未 commit（按要求）。

---

## 7. 未做项 / 残余风险（如实）

1. **未做真实付费调用**：浏览器全为 mock（无 Key），`/api/analyze` 用假报告池，benchmark 真调用用本机 127.0.0.1 假 OpenAI 端点。因此「真实 provider 返回 usage → 台账」端到端只靠代码路径 + 假端点/假报告覆盖，未验证某家线上模型真实计费数字；`est_cost_usd` 本来就是估算，不是账单。
2. **`GET /api/benchmark/models` 未实现（404）**：选项在 `/api/benchmark/datasets` 的 `model_options`；若产品文档/其他调用方按 `/api/benchmark/models` 找，应改文档或另加别名端点（未加，保持现状）。
3. **旧直连 / mock 没有 usage→cost**：`SAFETY_MODEL_DISPATCH=0` 时不经过 dispatcher，`est_cost_usd` 为 null（不记假账）；这是设计取舍，不是漏接。
4. **未知单价模型**：只记 token，`est_cost_usd` 可能为 null / `cost_complete=false`。
5. 浏览器只在隔离副本上验证（mock），没有对真实仓库运行中的服务做真 Key 评测；未测真实 Edge 非 headless。
6. 未做 git commit / 未动真实 `configs/llm_profiles.json`、真实 `reports/cost_ledger_r885.jsonl`。
7. 回归中的 2 条 skip 为既有环境跳过，本次未追查其具体原因（不影响 r893；若非期望，另行处理）。

## 8. 复现命令

```powershell
# 回归
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest -q tests/test_profiles_wiring_r893.py tests/test_ui_wave2_r892.py tests/test_wiring_mainpath_r884.py tests/test_model_profiles_r888.py tests/test_dispatcher_r880.py tests/test_server_api.py tests/test_gui_controls_r855.py tests/test_gui_refresh_r838.py tests/test_anthropic_support_r873.py tests/test_prompt_presets_r868.py tests/test_cleanroom_r864.py tests/test_ui_click_fixes_r866.py

# 浏览器（需先在隔离副本起服务 8160；见脚本头注释）
$node = "C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"
& $node reports\fusion\qa\profiles_wiring_r893_verify.mjs

# 独立探针（脚本在 tmp，不属于仓库产物）
.\.venv\Scripts\python.exe -X utf8 D:\XHHinfo\tmp\r893_probe.py
.\.venv\Scripts\python.exe -X utf8 D:\XHHinfo\tmp\r893_probe_b.py
```
