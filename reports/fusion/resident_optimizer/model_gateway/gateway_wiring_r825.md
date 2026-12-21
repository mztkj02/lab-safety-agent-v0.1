# r825 · 模型能力网关 / 本地模型发现接进 server + GUI

- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 完成时间：2026-12-21 03:31（Asia/Shanghai）
- 范围：`app/server.py`、`ui/index.html`、新增 `tests/test_gateway_wiring_r825.py`、本报告与同目录证据文件
- **未改动**：`src/model_gateway.py`（保持 35 tests 原样）、`src/bbox_fusion.py`、`configs/fusion_sources.json`、`configs/model_registry.json`
- 未 commit（按任务要求）。

## 0. 结论

用户目标⑤「模型/来源健康与配置、自动调用用户 API / 本地模型要能在 GUI 看到」已接通：

1. 新增只读端点 **`GET /api/gateway_status`**（`?refresh=1` 强制刷新），一次返回注册表条目健康、本机端点发现、四组路由预览（bbox/risk × auto/local_only）、融合来源摘要与统计/告警/缓存信息。
2. 「AI 透明总览」和「模型设置」各新增 **「模型网关 / 本地模型发现」** 入口，卡片落在既有 `modelRef` 弹窗最上方（未新增侧栏 tab）；健康徽标、本地发现、路由候选顺序、刷新按钮均可用。
3. 真实 Edge 1440×1000 / 390×844 走查通过：无横向溢出、无控制台错误；本机真实状态为 **6/6 条健康 ok、发现 4 个 Ollama 模型（含 qwen2.5vl:3b）、融合已启用 5/7 路**。
4. 新增 9 个测试；指定测试集合 **162 passed, 2 skipped**（2 个 skip 是既有 `test_server_api.py` 的 Windows 文件符号链接无权限用例，与本次无关）。

## 1. 后端：`GET /api/gateway_status`

实现位置：`app/server.py`（模块级 `_gateway_env_for_entries` / `_scrub_gateway_secrets` / `_gateway_health_view`，`create_app` 内 `_gateway_health_bundle` / `_gateway_discovery_bundle` / `_gateway_status_payload` / `api_gateway_status`）。只读、`Cache-Control: no-store`，POST 返回 405。

### 1.1 响应结构（字段均为白名单，不回传注册表原始字段）

```jsonc
{
  "ok": true,
  "status": "ok | degraded | error",
  "generated_at": "2026-12-21T03:25:15+08:00",
  "registry": { "path": "configs/model_registry.json", "present": true, "error": null,
                "updated_at": "...", "count": 6 },
  "entries": [{
    "id": "deepseek_vlm", "display_name": "...", "kind": "api",
    "capabilities": ["vision", "risk", "bbox"], "enabled": true,
    "family": "deepseek", "cost_tier": "paid_api", "user_added": false,
    "weight_for_fusion": 1.0, "fusion_source": true,
    "health": {
      "status": "ok | needs_key | unreachable | missing_weights | timeout | error",
      "latency_ms": 238.77, "at": "…", "detail": "HTTP 200，115 个模型",
      "http_status": 200, "key_env": "COMMANDCODE_API_KEY", "key_configured": true,
      "endpoint_models": ["…最多 20 个…"], "missing_count": 1, "error_kind": "timeout|error"
    }
  }],
  "discovered_local": [{
    "id": "ollama_qwen2_5vl_3b", "name": "qwen2.5vl:3b", "model": "qwen2.5vl:3b",
    "display_name": "qwen2.5vl:3b @ ollama:11434", "provider": "ollama", "port": 11434,
    "kind": "local_endpoint", "capabilities": ["vision", "risk"], "vision": true,
    "baseURL": "http://127.0.0.1:11434/v1", "source": "discovered"
  }],
  "discovery": { "status": "ok|timeout|error", "error": null,
                 "probes": [{"provider": "ollama", "port": 11434}, "…lm_studio/vllm/llama_cpp…"],
                 "at": "…", "latency_ms": 21.3, "cache_hit": false },
  "route_preview": {
    "tasks": ["bbox", "risk"], "policies": ["auto", "local_only"],
    "auto": { "bbox": ROUTE, "risk": ROUTE },
    "local_only": { "bbox": ROUTE, "risk": ROUTE },
    "terminal_notes": { "rules": "…", "human_review": "…", "local_bbox_fusion": "…" },
    "notes": ["…"]
  },
  "fusion": { "config_source": "configs/fusion_sources.json | static-fallback",
              "config_error": null, "counts": {…}, "method": "wbf",
              "enabled_sources": [{ "name", "label", "weight", "source_type", "kind", "status" }],
              "sources": [{ "name", "label", "weight", "enabled", "source_type", "status" }],
              "enabled_weight_sum": 2.9 },
  "summary": { "total": 6, "enabled": 4, "ok": 6, "needs_key": 0, "unreachable": 0,
               "missing_weights": 0, "timeout": 0, "error": 0,
               "discovered_local": 4, "fusion_enabled": 5, "fusion_total": 7 },
  "warnings": [], "cache": { "ttl_s": 45.0, "hit": false, "health_hit": false,
                             "discovery_hit": false, "forced": false,
                             "health_checked_at": "…", "discovery_checked_at": "…" },
  "notes": ["…"]
}
```

`ROUTE = { task, policy, primary, candidates[{rank,id,display_name,kind,health_status,tested,weight_for_fusion,reason}], fallback_chain[], excluded[{id,health_status,reasons[]}], local_fusion_sources[{id,display_name,kind,weight_for_fusion,health_status}] }`。

### 1.2 行为要点

- **健康检查只用 `model_gateway.check_health`**：`api` 有 key 时只 `GET {baseURL}/models`，无 key → `needs_key` 且不发请求；`local_endpoint` 只 `GET /models`；`local_weights` 只检查权重路径存在性。**不调用聊天/推理，不消耗额度**。
- **超时**：单条健康检查 `1.5s`（`app.config["GATEWAY_HEALTH_TIMEOUT"]`，落在要求的 1–2s）；本机发现单端口 `1.0s`（`GATEWAY_DISCOVERY_TIMEOUT`）。多条健康检查用 `ThreadPoolExecutor`（最多 8 并发）并行，避免多个 API 模型串行超时把页面拖住。
- **缓存**：默认 `45s`（30–60s 之间，`app.config["GATEWAY_STATUS_CACHE_TTL"]`，测试可调小/调 0）。health 与 discovery 分别按单调时钟缓存；缓存键还包含注册表 `mtime_ns + size`，注册表变更自动失效。`?refresh=1`（或 `true/yes/on`）强制重探。第二次请求实测约 **3ms**（首次约 1–3.5s，取决于 API/端口探测）。
- **失败/超时降级**：单条 `check_health` 抛 `TimeoutError` → `health.status="timeout"`、`error_kind="timeout"`；其它异常 → `"error"`，detail 只给异常类型，不回显异常文本；`check_health` 返回 `unreachable` 且 detail 含 `TimeoutError` 也归一为 `timeout`。`timeout/error` 条目在路由预览里按 `unreachable` 处理（不进候选），顶层 `status="degraded"` 并写 `warnings`。注册表损坏 → HTTP 200、`status="error"`、`registry.error`，`discovered_local` / `fusion` 仍返回；注册表缺失 → `degraded` + 空 entries。整个快照生成若意外抛错，还有 `_gateway_error_payload` 兜底结构（`ok=false`），端点不会 500。
- **绝不返回 key**：不返回原始 `apiKeyEnv` / `baseURL` / `weights_paths` / `last_health`；`health` 只含 `key_env`（变量名）与 `key_configured`（布尔）。此外对**整个响应**做一次防御性清洗：把环境里取到的 key 值（长度≥3）在所有字符串中替换为 `***`（测试用 fake check_health 故意在 detail 塞入 key 验证）。本机绝对路径也不回传（`missing_paths` 只给数量 `missing_count`；发现结果的 `baseURL` 仅保留 `http://127.0.0.1:` / `http://localhost:`）。
- **Windows User env 兜底**：`_gateway_env_for_entries` 从进程环境开始，对注册表 `apiKeyEnv` 引用但进程里缺失的变量，按需读 `HKCU\Environment`（`winreg.EnumValue`，支持 `REG_EXPAND_SZ` 的 `os.path.expandvars`）。进程环境优先；仅在 Windows 生效。本机实测：进程环境里没有 `COMMANDCODE_API_KEY`，兜底读用户环境后 `deepseek_vlm` 健康 `ok`（说明 key 在用户环境变量里），响应体无 key。
- **route_preview**：用新健康结果（`timeout/error` 已归一）作为 `last_health` 传给 `model_gateway.route(task, policy=policy, registry=...)`，不重新探测、不调用模型。当前真实注册表：`auto·bbox` = DeepSeek VLM → COCO YOLO 集成 → GDINO tiny → OWLv2 → rules → human_review；`auto·risk` = DeepSeek VLM → local_bbox_fusion → rules → human_review；`local_only·bbox` = COCO → GDINO → OWLv2 → rules → human_review；`local_only·risk` 无直接候选 → local_bbox_fusion → rules → human_review。
- **fusion**：直接复用 `_fusion_sources_payload()`（即 `/api/fusion_sources` 的只读逻辑），输出 `enabled_sources`（含权重）、全量 `sources`、`enabled_weight_sum`、`counts`、`config_source` 等；配置缺失/损坏时沿用静态兜底。

## 2. 前端：「模型网关 / 本地模型发现」卡片

改动都在 `ui/index.html`（未新增侧栏 tab，`role="tab"` 仍为 9 个；既有 `aiOverviewModelRef` / `settingsOpenModelRef` / `aiGuideModelRef` 的 handler 原样保留）。

### 2.1 入口

- **AI 透明 · 能力与边界** 弹窗底栏新增 `aiOverviewGateway`「模型网关 / 本地发现」→ 关闭总览并打开 `modelRef`，等网关数据就绪后滚到 `#gatewaySection`。
- **模型设置** 面板的 AI 状态卡下方新增 `settingsOpenGateway`「模型网关 / 本地模型发现」→ 同样打开并定位到 `#gatewaySection`。
- 原「识别准确率 / 融合来源」入口不变，打开后卡片在弹窗最上方；弹窗标题更新为「模型网关 · 准确率与融合来源」（避免标题只提准确率而看不到网关）。

### 2.2 卡片内容

- 标题「模型网关 / 本地模型发现」+ 徽标「只读 · 健康探测仅 GET /models」+ `gatewayRefresh`「刷新探测」按钮（`data-gateway-refresh`，事件委托；刷新期间禁用并显示「探测中…」）。
- 边界说明：只 GET /models / 权重存在性；不调用聊天/推理、不烧 API 额度；key 只从环境变量读且页面不回显；健康 ≠ 已实际调用/验收。
- 统计行：注册表条数（启用数）/ ok / needs_key / unreachable / missing_weights / timeout / error / 本地发现数 / 融合已启用路数；注册表路径、更新时间、快照时间、是否命中缓存与 TTL。
- **注册表条目网格**：每张卡 `display_name` + 健康徽标（`ok` / `needs_key` / `unreachable` / `missing_weights` / `timeout` / `error` + 中文释义）+ 启用状态 + 用户自加/融合源徽标；meta 行给 id、kind、能力、融合权重；detail 行给 detail、HTTP 状态、耗时、key 所在环境变量名（或未配置）、缺失权重数、错误类型。
- **本地发现**：展示 `discovered_local` 的模型（provider:port、能力、视觉候选/文本模型徽标），并写明「仅发现，未注册进路由；需要时用 add_user_model 写入注册表」。无发现时提示启动 Ollama / LM Studio / vLLM / llama.cpp 后刷新。
- **路由预览**：4 张卡 `auto·bbox`、`auto·risk`、`local_only·bbox`、`local_only·risk`，链式展示 `fallback_chain`（候选按顺序、终端节点 rules/human_review/local_bbox_fusion 用不同色），标出主候选、直接候选数、可展开的「已排除 N 个（原因）」。
- **多路融合摘要**：已启用来源的 label+权重 pill、权重合计、配置来源。
- 失败/降级：`data.status === 'error'` 显示红条 `role="alert"`；`warnings` 显示「降级提示」；刷新失败保留上次结果并提示；离线演示模式显示 `离线演示模式无法读取 /api/gateway_status…`，不伪造数据。
- 加载时序：打开弹窗时网关与准确率/融合**并行**请求；准确率/融合先渲染，网关数据到达后增量补上（保持 scrollTop 不跳）；从网关入口进入时等网关就绪再定位。`modelRefRefresh` 与 `gatewayRefresh` 用 `?refresh=1`；保存模型设置后也会非强制刷新一次网关。
- 手机 390：`.gw-grid{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}`、路由网格 `minmax(250px,1fr)`，所有卡片/链路 `min-width:0` + `overflow-wrap:anywhere` + `flex-wrap:wrap`；390 实测 `documentElement.scrollWidth=390`、`#modelRefBody.scrollWidth=356=clientWidth`，无横向溢出。

## 3. 测试

新增 `tests/test_gateway_wiring_r825.py`（9 个）：

| # | 用例 | 覆盖 |
| --- | --- | --- |
| 1 | `test_gateway_status_contract_health_route_discovery_and_fusion` | 临时注册表 + mock `check_health`/`discover_local_endpoints`；条目字段/健康归一/状态统计/发现（含非本机 baseURL 清空）/四组路由候选顺序与 fallback/融合摘要/缓存信息；key 出现在 detail 也会被打码；原始字段不回传；过期 `last_health` 不覆盖新结果；POST 405 |
| 2 | `test_gateway_status_cache_force_refresh_and_registry_change` | 重复请求不重复探测（health/discovery 计数不变）、`?refresh=1` 强刷、TTL 过期重探、注册表 mtime/size 变化使 health 失效而 discovery 独立缓存 |
| 3 | `test_gateway_status_uses_real_check_health_and_only_gets_models` | 起本地 HTTP server 走**真实** `check_health`：仅 1 次 `GET /v1/models`（带 Bearer，无 POST/chat/completions）；ok/needs_key/missing_weights 状态；timeout=1.5；无 key/绝对路径泄漏 |
| 4 | `test_gateway_status_health_timeout_and_exception_degrade_without_500` | `TimeoutError`→timeout、`RuntimeError`→error（异常文本不回显）、`unreachable+TimeoutError`→timeout、discovery 超时；顶层 degraded/warnings；坏条目被路由排除；耗时 < 5s |
| 5 | `test_gateway_status_missing_or_corrupt_registry_degrades_gracefully` | 注册表缺失→degraded、损坏→status=error（HTTP 200，仍返回发现/融合/空路由）、顶层 list 形状容忍 |
| 6 | `test_gateway_status_windows_user_env_fallback_and_process_env_precedence` | 仅 Windows：fake `winreg` 模拟 HKCU\Environment；进程环境缺失时兜底取到用户 key；进程环境优先；响应不泄 key（含刷新） |
| 7 | `test_gateway_status_accepts_real_repo_registry_entries` | 把仓库真实 `configs/model_registry.json` 复制到临时项目，断言 6 条 id/display_name/kind/capabilities/enabled/updated_at 全部映射正确 |
| 8 | `test_gui_has_gateway_card_entries_refresh_and_mobile_safe_styles` | GUI 静态接线：两入口、`gatewaySection`、`/api/gateway_status`、刷新、四组路由、徽标文案、边界文案、既有 handler 回归、`role=tab` 仍 9、网关 CSS auto-fit/可断行 |
| 9 | `test_gui_model_ref_does_not_break_offline_guard` | 离线占位仍渲染网关区块；既有刷新 handler 在；`loadGatewayStatus(true)` 接线在 |

执行（指定集合；`tests/test_gui*.py` 展开为 test_gui.py、test_gui_a11y.py、test_gui_ai_transparency_r810.py、test_gui_high_risk_ppe_r773.py、test_gui_model_accuracy_r816.py）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs `
  tests/test_gui.py tests/test_gui_a11y.py tests/test_gui_ai_transparency_r810.py `
  tests/test_gui_high_risk_ppe_r773.py tests/test_gui_model_accuracy_r816.py `
  tests/test_server_api.py tests/test_selfevo_api_r791.py `
  tests/test_gui_ai_transparency_r810.py tests/test_gui_model_accuracy_r816.py `
  tests/test_model_gateway_r816.py tests/test_bbox_fusion_r816.py `
  tests/test_gateway_wiring_r825.py
# -> 162 passed, 2 skipped in 18.38s
```

- 2 个 skip：`tests/test_server_api.py:251`（Windows 无 `SeCreateSymbolicLinkPrivilege`，WinError 1314；既有用例）。
- `tests/test_model_gateway_r816.py` **35 passed**（`src/model_gateway.py` 未改动）。
- 新文件单独跑：`9 passed in 1.07s`。
- 完整日志：`gateway_wiring_r825_pytest.txt`（同目录）。

## 4. 真实 Edge 1440 / 390 走查（可选证据）

- 脚本：`gateway_ui_probe_r825.mjs`（Edge headless CDP，启动真实 `python src/main.py serve --port 8791`）。
- 浏览器：`Edg/159.0.4402.55`；结果：`gateway_wiring_r825_ui_probe.json`（`ok: true`，`console: []`）。
- 流程：打开 `/` → 点首屏「AI 透明：能力与边界」→ 点 `aiOverviewGateway` → 等网关加载 → 截图；点「刷新探测」校验 `cache.forced=true`；关弹窗 → 切「模型设置」→ 点 `settingsOpenGateway` 校验可打开并定位；再以 390×844 重复。

| 检查 | 结果 |
| --- | --- |
| 1440×1000 无横向溢出（doc/弹窗/body/后代） | ✅ `docScrollWidth=1440`，body `985=985`，dlg 宽 1000，overflow=[] |
| 390×844 无横向溢出 | ✅ `docScrollWidth=390`，body `356=356`，gateway 33..357；overflow=[]、innerOverflow=[] |
| 390×844 路由区无横向溢出 | ✅ |
| 入口：AI 总览 → 网关、设置 → 网关（桌面+手机） | ✅ 都打开 `modelRef` 并定位 `#gatewaySection` |
| 「刷新探测」强制刷新 | ✅ `state.gatewayStatus.cache.forced === true` |
| 6 条注册表条目 + 徽标 | ✅ 6 个 `[data-entry]`，徽标 `ok × 6` |
| 本地发现 | ✅ 4 个 Ollama 模型：`qwen2.5vl:3b`、`qwen2.5-coder:7b`、`qwen3:8b`、`qwen3:4b` |
| 路由预览 4 张卡 + 链 | ✅ `auto/bbox`、`auto/risk`、`local_only/bbox`、`local_only/risk`；`local_only` 链中无 DeepSeek/API |
| 控制台错误 | ✅ 无 |

真实状态（走查当时）：`注册表 6 条（启用 4） · ok 6 · needs_key 0 · unreachable 0 · missing_weights 0 · 本地发现 4 个 · 融合已启用 5/7 路`。

截图（同目录）：

- 桌面 1440：`r825_gateway_desktop_1440.png`、`r825_gateway_desktop_1440_routes.png`、`r825_gateway_desktop_1440_from_settings.png`
- 手机 390：`r825_gateway_mobile_390.png`、`r825_gateway_mobile_390_routes.png`、`r825_gateway_mobile_390_from_settings.png`

![desktop gateway](r825_gateway_desktop_1440.png)
![mobile gateway](r825_gateway_mobile_390.png)
![mobile routes](r825_gateway_mobile_390_routes.png)

## 5. 边界与备注

- 网关只读：不提供在线编辑注册表/权重，不自动把 `discovered_local` 写入注册表或路由；本地发现只是「看到了什么」的展示，接入仍需 `add_user_model`。
- 健康检查仅表示「当前能否连上 / key 是否被接受 / 权重是否存在」，不是推理质量或验收；`route_preview` 是候选顺序预览，不代表已实际调用。未实测/探索性口径沿用既有页面与 `/api/model_accuracy` 的免责声明。
- 缓存是**进程内**的（每个 `create_app` 一个 `gateway_cache`）；Flask 多进程部署时各进程各自缓存。`app.config` 可调 `GATEWAY_STATUS_CACHE_TTL` / `GATEWAY_HEALTH_TIMEOUT` / `GATEWAY_DISCOVERY_TIMEOUT`（测试即通过它调小 TTL）。
- 本地发现沿用 `discover_local_endpoints`（按 Ollama→LM Studio→vLLM→llama.cpp 顺序串行、单端口 1s 超时），最坏情况下多端口都超时会拉长首次快照；正常本机端口未开是即时连接拒绝。
- 环境变量名（如 `COMMANDCODE_API_KEY`）会展示在健康详情里（用于提示缺什么 key），key 值从不展示；若希望连变量名也不出现，可在 `_gateway_health_view` 去掉 `key_env`。
- 真正「自动调用用户 API / 本地模型」的运行时仍由 `model_gateway.route` + 既有分析链路决定；本次只把健康/发现/路由预览/配置可见性接进 server+GUI，没有改变分析请求路径。
- 「模型设置」里保存的 provider/模型仍按既有逻辑进入 fusion 的「我的模型」（本机走查时 7 路中已有 1 路 `glm-4v-flash`），它不属于 `configs/model_registry.json` 的 `entries`，网关卡片不单独探测其健康；这不影响 `/api/fusion_sources` 的既有展示，也不代表它已实测。

## 6. 证据文件

| 文件 | 说明 |
| --- | --- |
| `gateway_wiring_r825_pytest.txt` | 指定集合 pytest 输出（162 passed, 2 skipped，含 skip 原因） |
| `gateway_wiring_r825_ui_probe.json` | Edge 走查结果（checks、视口指标、控制台、截图清单） |
| `gateway_ui_probe_r825.mjs` | 走查脚本（可复跑） |
| `r825_gateway_*.png` | 1440 / 390 截图 6 张 |
| `gateway_wiring_r825_server.log` / `.err.log` | 走查时 Flask 启动/请求日志（无 key） |
