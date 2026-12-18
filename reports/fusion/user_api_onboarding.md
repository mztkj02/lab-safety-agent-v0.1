# 用户自带 API 接入与项目理解指南

- 适用分支：`1218noon`，核查基线 HEAD `b3c9c2c`（2026-12-18）。
- 目的：让新用户把自己的 OpenAI 兼容视觉模型接进来，并能判断“到底接上了没有、模型有没有在本项目里被正确使用”。
- 方法：只读核查 [ui/index.html](../../ui/index.html)、[app/server.py](../../app/server.py)、[src/llm.py](../../src/llm.py)、[src/agents.py](../../src/agents.py)、[src/risk_rules.py](../../src/risk_rules.py)、[src/pipeline.py](../../src/pipeline.py)、[src/runtime.py](../../src/runtime.py)、[configs/strategy_current.json](../../configs/strategy_current.json)、[tests/test_gui.py](../../tests/test_gui.py)，并运行相关单测。**本轮没有改代码，没有调用真实模型 API，没有跑 canary 或 blind_v1。** 本机当前 `.env` 的生效配置只读检查为：`has_api_key=True`、`base_url=https://open.bigmodel.cn/api/paas/v4`、`model=glm-4v-flash`、`image_format=base64`、`key_source=env`、`mode=api`（Key 值未打印）。
- **动态基线说明**：本报告所有代码行号与行为均按核查时工作区（`b3c9c2c`）的快照；编写期间 lead 正在并行落地 `settings_override_fix`（新增 `override_env` 显式开关、Kimi Code preset、生效提示等，涉及 `src/llm.py`/`app/server.py`/`ui/index.html`/`tests/test_gui.py`），因此合并后 §1.1/§1.2/§7 中“env 恒优先”“无 Kimi/Moonshot 预设”等描述需以 `reports/fusion/settings_override_fix.md` 与最新代码为准；§2–§6 的项目理解、规则阈值、角色现状与 canary 方案不受该改动影响（`override_env` 只是配置来源开关，不改变模型协议、角色分配或规则）。

## 0. 结论速览（给 lead）

1. **当前只支持一个模型、一种协议**：用户在 GUI「模型设置」或 `.env`/环境变量里填 `base_url`、`model`、`API Key`、`image_format`；客户端向 `{base_url}/chat/completions` 发 `Authorization: Bearer` 请求，图片放在 `messages[].content[].image_url.url`。没有 per-role 模型，没有 provider 专用适配，没有 Responses API / Anthropic Messages / Azure `api-key` 头。
2. **`image_format` 只有 `data_uri` 与 `base64` 两种**。`data_uri` 是 OpenAI 标准 `data:<mime>;base64,...`；`base64` 是把裸 base64 串直接放进 `image_url.url`（非标准，仓库内只对智谱 `glm-4v-flash` 有实测依据）。`.env.example` 注释里写的 `url` 当前代码**不支持**。
3. **Key 不回显，但不是加密保存**：`GET /api/settings`、保存/测试接口和 `/api/status` 只返回 `has_api_key`、`api_key: "********"` 或 `key_source`；配置以明文落在 `configs/llm_config.json`（已 gitignore，代码尝试 `chmod 600`）或 `.env`（已 gitignore）。**环境变量/`.env` 优先于 GUI 保存的配置**。
4. **“测试连接”只测文本，不测看图**：`POST /api/settings/test` 直接向 `/chat/completions` 发 `"Reply OK"`，`max_tokens=1`、`temperature=0`、15s 超时，只要求返回里有 `choices`；不发送图片、不检查 `image_format`、不解析 JSON、不校验内容非空、不保存配置。**通过测试 ≠ 视觉可用；失败也不一定等于 Key 错**（推理模型/Kimi Code 可能因 `temperature`/`max_tokens` 规则失败）。
5. **`status` 的 `mode=api` 只代表“有 Key”**：`describe_backend()` 仅看 `api_key` 是否非空。请求阶段的失败会进入报告的 `analysis_errors`，不会自动变成 mock；只有缺 Key/构造失败时 `get_llm()` 才回退 `MockLLM`。不能凭 `mode=api` 声明真实识别成功。
6. **当前默认架构不是三 Agent 各调一次模型**：默认策略 `v0.9-rules-fast` 下 `perception.use_llm=true`、`combined_precheck=true`；**只有结构化感知调模型**（且可因专项补漏多次调用同一模型）。`analysis.use_llm=false`，风险定级由确定性 `risk_rules.evaluate_risk(facts)` 产生；`review.use_llm=false`，证据复核走确定性阈值回退；仲裁/调度是确定性规则，**没有 orchestrator 模型**。
7. **Kimi Code 与 Moonshot 开放平台是两套独立产品**：Key、Base URL、计费都不通用。Kimi Code：`https://api.kimi.com/coding/v1`（国内）/`https://api.kimi.ai/coding/v1`（海外），会员订阅；Moonshot：`https://api.moonshot.cn/v1`（国内）/`https://api.moonshot.ai/v1`（海外），按量付费。仓库 2026-12-18 的直连验证显示 Kimi Code `kimi-for-coding` 可看图且 `temperature` 必须为 `0.6`；但这是**直连脚本**的验证，不是本项目 GUI/流水线端到端验证。本项目默认 `temperature=0`、测试连接硬编码 `temperature=0`，且客户端硬编码了 `User-Agent: python-requests/2.34.2`，而 Kimi Code 官方文档明确提醒不要篡改客户端标识。**新用户首推 Moonshot 开放平台或仓库已验证的智谱；Kimi Code 只作为“已有订阅、愿意接受当前适配缺口”的实验路径。**
8. **5 张 canary 不能替代评测**：建议 5 张正例（五类核心风险各 1 张）+ 2 张正常对照，全部来自仓库 `data/synth` 的**文生图合成样本**；只验“真实调用发生、JSON 可解析、明显样例命中、正常对照不误报”，不能写进真实识别准确率，更不能把 mock 结果当真实识别。

---

## 1. 当前已支持的导入方式

### 1.1 配置字段与真实行为

GUI 面板位于 [ui/index.html:800-827](../../ui/index.html#L800-L827)，读写逻辑在 [ui/index.html:1232-1281](../../ui/index.html#L1232-L1281)。

| 字段 | GUI / 文件位置 | 实际行为 | 限制与坑 |
| --- | --- | --- | --- |
| `provider` | GUI「服务商预设」`setProvider`，值 `openai` / `zhipu` / `custom`；存 `configs/llm_config.json` | 只是标签/预设。切到 `openai` 或 `zhipu` 时自动填 `base_url`/`model`/`image_format`；`custom` 保留输入框。请求逻辑完全不使用 `provider`（[src/llm.py:35-96](../../src/llm.py#L35-L96) 仅存取，不分支）。 | 没有 `moonshot`/`kimi`/`openrouter` 预设；没有 `.env` 的 `SAFETY_LLM_PROVIDER`。不要以为选了某个预设就切了协议。 |
| `base_url` | GUI「接口地址（base_url）」；env `SAFETY_LLM_BASE_URL` | 必须自带协议与主机，例如 `https://api.example.com/v1`。客户端自动拼 `/chat/completions`（[src/llm.py:522](../../src/llm.py#L522)）。 | **只填到 `/v1` 这一级**，不要把完整 `/chat/completions` 填进来（会变成 `.../chat/completions/chat/completions`）。保存/测试时服务端拒绝非 http(s) URL；默认拒绝 `localhost`、`127.0.0.1`、`::1`、`.local` 和字面私网 IP（设 `SAFETY_ALLOW_PRIVATE_LLM=1` 才放行，见 [app/server.py:63-78](../../app/server.py#L63-L78)）。 |
| `model` | GUI「模型名称」；env `SAFETY_LLM_MODEL` | 原样作为请求体的 `"model"` 发送；非空且 ≤200 字符。 | 必须是该平台控制台/`GET /models` 返回的**精确模型 ID**；不同产品（Kimi Code vs Moonshot）模型 ID 不通用。默认值是 `gpt-4o-mini`（[src/llm.py:35-40](../../src/llm.py#L35-L40)），不是智谱。 |
| `api_key` | GUI「API Key」密码框；env `SAFETY_LLM_API_KEY` | 作为 `Authorization: Bearer <key>` 发送；≤4096 字符。输入空串或 `"********"` 表示保留已有 Key；**改 `base_url` 时必须重新输入 Key**（保存和测试接口都这样校验，[app/server.py:256-302](../../app/server.py#L256-L302)）。 | 环境变量里的 Key 永远优先，GUI 改不掉；改了 `.env` 需重启进程才生效。Key 在磁盘上是明文。 |
| `image_format` | GUI「图片传参格式」；env `SAFETY_LLM_IMAGE_FORMAT` | 仅 `data_uri`：`url=data:image/jpeg;base64,...`；或 `base64`：`url=<裸 base64>`。MIME 由文件扩展名猜（[src/llm.py:593-604](../../src/llm.py#L593-L604)）。 | `.env.example` 的 `url` 选项是过期注释；`validate_llm_settings` 会直接报「图片格式必须为 data_uri 或 base64」。`base64` 写法不符合 OpenAI 规范，仅在智谱等少数接口上有验证；通用平台先试 `data_uri`。 |

补充的环境变量（GUI 没有输入框，只能写 `.env`/环境变量；见 [src/llm.py:467-511](../../src/llm.py#L467-L511)）：

- `SAFETY_LLM_TIMEOUT`：单次请求超时秒数；分析默认 `120`，测试连接固定 `15`。
- `SAFETY_LLM_TEMPERATURE`：默认 `0`；Kimi Code 需 `0.6`（见 §2），而“测试连接”接口不看这个变量、仍硬编码 0。
- `SAFETY_LLM_MAX_TOKENS`：不设则请求不带 `max_tokens`；思考模型建议设够（如 2048），推理 token 也计入 completion。
- `SAFETY_LLM_REASONING_EFFORT`：不设则请求不带；按模型能力设置，不可对只支持思考模式的 `k3.1-pro` 盲目写 `none`。
- `SAFETY_LLM_RATE_LIMIT_RETRIES`：429 额外重试次数，默认 6。默认总尝试上限为 `max(max_retries+1, 2)+6 = 9` 次；`408/409/425/429/500/502/503/504` 退避重试，`401/403` 立即失败。
- `SAFETY_LLM_DIRECT_HOSTS`：显式直连域名（内网网关被系统代理转发时会 403「当前网络环境不支持」，例如 `agi.tongji.edu.cn`；见 [src/llm.py:131-176](../../src/llm.py#L131-L176)）。
- `SAFETY_ALLOW_PRIVATE_LLM=1`：允许在 GUI 保存/测试本机或私网 URL（如 Ollama）。

### 1.2 优先级、保存位置与缓存

- 生效顺序（高到低）：**已存在的进程环境变量 > 项目根目录 `.env`（import 时载入）> `configs/llm_config.json` > 代码默认值**（[src/llm.py:67-83, 178-220](../../src/llm.py#L67-L83)）。`load_env_file()` 不会覆盖已有环境变量；`load_llm_settings()` 再用 `os.getenv` 覆盖。`provider` 只从配置文件读。
- GUI「保存设置」：`POST /api/settings` 校验后写 `configs/llm_config.json`（先写 `.tmp` 再替换；尝试 `chmod 0o600`）。返回脱敏后的当前生效设置。`GET /api/settings` 不返回明文 Key。
- **缓存坑（实测代码路径）**：Web 端的 `PipelinePool` 缓存键是 `(project_root, strategy_path, strategy_digest, force_mock/ablation 等构造参数)`，**不含 LLM 配置**（[src/runtime.py:121-147](../../src/runtime.py#L121-L147)）；池的 `idle_ttl` 默认 300 秒，`server.py` 创建池时未覆盖该值（[app/server.py:142-148](../../app/server.py#L142-L148)、[src/runtime.py:80-90](../../src/runtime.py#L80-L90)）。因此：如果此前已经用旧配置分析过，保存新配置后“下一次分析”可能仍复用持有旧 `self.llm` 的 pipeline。**换 provider/Key/模型后最稳妥是重启 `serve` 进程**（CLI 每次都是新进程，无此问题）。UI 的“下次分析使用新配置”只在新建 pipeline 时成立。
- `.env` 只在模块 import 时读取一次；修改后同样要**重启服务/重新运行命令**。环境变量与 `.env` 同时存在多个来源时，先清掉冲突的 `SAFETY_LLM_*`，否则 GUI 里填了也不会生效。

### 1.3 Key 脱敏到底做了什么

- `public_llm_settings()` 返回：`provider/base_url/model/image_format/has_api_key`，以及 `api_key: "********"`（有 Key 时）或 `""`，`key_source: "env"`（存在 `SAFETY_LLM_API_KEY` 时）或 `"config"`（[src/llm.py:86-96](../../src/llm.py#L86-L96)）。
- `GET /api/settings`、`POST /api/settings` 的响应均走该函数；`GET /api/status` 的 `backend` 只有 `has_api_key/base_url/model/image_format/mode`，不含 Key（[app/server.py:236-254, 281](../../app/server.py#L236-L254)）。
- 测试接口：`HTTPError` 只回通用「连接失败（HTTP …），请检查地址、模型和 Key」；其它异常把异常文本里的 Key 替换成 `********`（[app/server.py:312-318](../../app/server.py#L312-L318)）。
- 落盘仍是明文：`configs/llm_config.json` 和 `.env` 均被 `.gitignore` 排除，但都在本机明文。不要把它当加密保险库，也不要把这台机器的文件打包发群。
- 已跑回归（`.venv\Scripts\python.exe -m pytest tests/test_gui.py tests/test_env_config.py tests/test_llm_retry.py -q`）：**28 passed**。其中 [tests/test_gui.py:91-110](../../tests/test_gui.py#L91-L110) 验证保存后 `GET /api/settings` 不回显明文、返回 `********`、空串/掩码不覆盖已存 Key；[tests/test_gui.py:135-162](../../tests/test_gui.py#L135-L162) 验证测试连接用表单提供的设置、15s 超时、响应不含 Key；[tests/test_gui.py:164-169](../../tests/test_gui.py#L164-L169) 验证空 Key 的明确报错。这些测试都 monkeypatch 了 `urllib.request.urlopen`，**不代表真实网络/视觉成功**。

### 1.4 “测试连接”与 `/api/status` 的能力边界

`POST /api/settings/test`（[app/server.py:283-319](../../app/server.py#L283-L319)）：

- 用**表单里的设置**测试，不读取/不保存 `configs/llm_config.json`；Key 留空时用当前生效 Key，但改 `base_url` 时留空会直接 400「更换接口地址时必须重新输入 API Key」；不填 Key 且当前无 Key → 400。
- 请求体固定为：`{"model": <model>, "messages":[{"role":"user","content":"Reply OK"}], "max_tokens":1, "temperature":0}`；`urllib.request.urlopen(req, timeout=15)`；只判断 JSON 中有非空 `choices`。
- **不发送图片**；不验证 `image_format` 的两种写法；不验证模型是否支持视觉输入；不验证 `response_format={"type":"json_object"}`；不验证输出是否 JSON/完整/非空；不支持流式；无重试。
- 因此可能出现三种误判：
  1. **假阳性**：模型不支持图片、或 `base64` 写法被拒、或思考模型把 `max_tokens=1` 全用在 reasoning 上、`content` 为空但 `choices` 存在——测试仍可能显示“连接成功”。
  2. **假阴性**：Kimi Code 要求 `temperature=0.6`（仓库直连验证），测试硬编码 0 会 400；只支持思考的模型在小 `max_tokens` 下也可能异常。此时不是 Key 错，而是测试探针与真实调用参数不一致。
  3. **Key 来源错位**：环境变量里已有 Key 时，表单输入新 Key 测试通过，但真实分析仍用环境变量里的旧 Key（GUI 横幅会提示 env 优先，但很容易被忽略）。
- `/api/status` 的 `mode` 只由 `has_key` 决定（[src/llm.py:619-629](../../src/llm.py#L619-L629)）：有 Key 即 `api`。真实可用性必须用 `scripts/probe_llm.py`（真实发一张图）和 canary 验证。
- 请求失败不会静默变 mock：`PerceptionAgent._run_combined` 捕获异常后写 `error`（[src/agents.py:1083-1104](../../src/agents.py#L1083-L1104)），pipeline 汇总进 `analysis_errors`（[src/pipeline.py:210-213](../../src/pipeline.py#L210-L213)）。报告仍可能是 `mode=api`，但 `analysis_errors` 非空。**有报错的 api 报告不能算成功识别。**
- 只有 `get_llm(force_mock=False)` 构造失败（典型是缺 Key）时才回退 `MockLLM`（[src/llm.py:632-638](../../src/llm.py#L632-L638)）；`--mock` 或表单 `mock=true` 强制模拟（[src/main.py:398](../../src/main.py#L398)、[app/server.py:337](../../app/server.py#L337)）。

### 1.5 本轮查到的文档/实现不一致（不要照旧文档承诺）

| 旧说明 | 代码事实 | 对新用户的影响 |
| --- | --- | --- |
| `.env.example` 第 21 行把 `url` 列为 `SAFETY_LLM_IMAGE_FORMAT` 选项 | `validate_llm_settings` 只接受 `data_uri`/`base64`（[src/llm.py:54-55](../../src/llm.py#L54-L55)） | 填 `url` 会 400；本地文件也不支持公网 URL 模式 |
| `.env.example` 第 5 行“只要第 1 行填了 Key 就切到真实识别”，第 13 行“默认值即智谱” | 代码默认值其实是 OpenAI `gpt-4o-mini` / `data_uri`（[src/llm.py:35-40](../../src/llm.py#L35-L40)）；只有 `.env.example` 模板里预填了智谱 | 只填 Key 不填 `BASE_URL/MODEL/IMAGE_FORMAT` 会拿智谱 Key 去请求 OpenAI 默认端点，得到 401/404/连接错误 |
| `docs/模型接入说明.md:144` 称单图 1~2 次调用 | 当前 `combined_precheck=true` 的默认路径会有首轮结构化调用 + 实验室场景障碍物专项，以及条件触发的易燃/PPE 头部/置信度/补漏调用（[src/agents.py:949-1131](../../src/agents.py#L949-L1131)） | 预算/限流按旧数字估会不够；以报告 `model_calls` 为准，并留 429 余量 |
| README 把 `provider` 当平台选择 | `provider` 不参与请求，只影响 GUI 预设自动填值 | 没有真正的多平台适配；换平台必须自己核对 `base_url/model/image_format` |

---

## 2. Kimi Code 与 Moonshot（Kimi 开放平台）的区别

### 2.1 核心区别（2026-12-18 核对官方文档）

| 维度 | Kimi Code | Moonshot / Kimi 开放平台 |
| --- | --- | --- |
| 产品定位 | 面向编程订阅用户的 Kimi 会员权益（终端/IDE Agent 场景） | 面向产品集成、按量付费的开放 API |
| 计费 | 会员订阅（有频控/额度） | 按量付费/充值 |
| Key 来源 | Kimi Code 控制台（最多 5 个，仅创建时显示） | 开放平台控制台（`platform.kimi.com`）；与 Kimi Code Key **不通用** |
| 国内 OpenAI 兼容 Base URL | `https://api.kimi.com/coding/v1` | `https://api.moonshot.cn/v1` |
| 海外 OpenAI 兼容 Base URL | `https://api.kimi.ai/coding/v1` | `https://api.moonshot.ai/v1` |
| 完整请求地址 | `.../v1/chat/completions`（本项目自动补 `/chat/completions`） | 同左 |
| 关键模型 ID | `k3.1-pro`、`k3.1-pro-highspeed`、`kimi-for-coding`、`kimi-for-coding-highspeed`、`k3`、`k3-256k` | 以账号 `GET /v1/models` 实际返回为准；多模态示例 `kimi-k2.5`，旧款有 `moonshot-v1-*-vision-preview` |
| 支援思考 | `k3.1-pro` 官方文档写明仅支持思考模式，关思考会被拒绝；`k3`/`k3-256k` 官方公告 2026-12-18 20:00（UTC+8）起从 Kimi Code Plan 下线 | 按所购模型与参数为准；官方有单独“思考模型/推理强度”文档 |
| 本项目里的实测状态 | **仅仓库直连脚本验证过**：`kimi-for-coding` 看过图、temperature 0.6；GUI/流水线未端到端验证 | **本轮未实测**；只按官方文档与模型卡给 base_url 示例 |

官方依据：[Kimi Code 概览](https://www.kimi.com/code/docs/)、[Kimi API 常见问题与故障排查](https://www.kimi.com/help/kimi-api/api-troubleshooting)、[Kimi 开放平台模型列表](https://platform.kimi.com/docs/models)。仓库内的直接证据见 [reports/fusion/KIMI_CODE_ROUTING.md](KIMI_CODE_ROUTING.md)：2026-12-18 用 `KIMI_CODE_API_KEY` 对 `GET https://api.kimi.com/coding/v1/models` 返回 200；可用 ID 为 `kimi-for-coding`、`kimi-for-coding-highspeed`、`k3`、`k3-256k`、`k3.1-pro`、`k3.1-pro-highspeed`；直连 `POST .../coding/v1/chat/completions`（`kimi-for-coding`）可用；视觉输入曾在 `blind_v2` 第三方仲裁中完成 105/105（见 [reports/real_ehs_blind_v2_adjudication/kimi_third_pass_summary.md](../real_ehs_blind_v2_adjudication/kimi_third_pass_summary.md)）；`temperature` 必须为 `0.6`，否则 HTTP 400；`reasoning_effort: none` 对 `kimi-for-coding` 有效。

### 2.2 本项目接入 Kimi Code 的具体风险（不是填个 base_url 就完事）

1. **`temperature` 冲突**：仓库直连验证要求 `0.6`，而本项目 `OpenAICompatibleVisionLLM._post()` 默认 `0`（[src/llm.py:489-500](../../src/llm.py#L489-L500)）。要试 Kimi Code，必须在 `.env` 设 `SAFETY_LLM_TEMPERATURE=0.6`；但 `/api/settings/test` 仍硬编码 0，**GUI“测试连接”可能报 400，而 `scripts/probe_llm.py` 可能能通**。不要因为测试连接报 400 就认为 Key 错。
2. **Test 接口 `max_tokens=1` 与思考模型**：即使 temperature 通过，`k3.1-pro` 这类仅思考模型可能把 1 token 全花在 reasoning 上；测试只看 `choices` 是否存在，不能证明正文可用。
3. **`reasoning_effort`**：仓库脚本对 `kimi-for-coding` 用 `reasoning_effort: none` 验证过低推理；但官方文档写明 `k3.1-pro` 仅支持思考模式、关思考会被拒绝。选 `k3.1-pro` 时不要沿用 `SAFETY_LLM_REASONING_EFFORT=none`；要留足 `SAFETY_LLM_MAX_TOKENS`（建议从 2048 起）和超时。
4. **User-Agent 合规**：`_post()` 硬编码 `User-Agent: python-requests/2.34.2`（[src/llm.py:527](../../src/llm.py#L527)）；Kimi Code 官方文档在“配置到第三方工具”处提醒“保持工具的真实身份标识，篡改客户端标识（User-Agent）可能被视为违规，导致会员权益暂停”。本项目是否被允许作为第三方工具接入 Kimi Code、该 UA 是否需先改，属于**上线前需确认的合规项**；本轮未验证，也不建议把 Kimi Code 作为首推方案。
5. **同族不独立**：即使同时配置了 Kimi Code 与 Moonshot，它们同属 Kimi 模型家族；按 [orchestration_model_design.md](orchestration_model_design.md) 的审计口径，同族/同 provider 不能算独立复核证据。不要用“主模型 Kimi Code + 复核 Moonshot”宣称独立双模型。

### 2.3 可用 Base URL 示例（按“证据强度”分级）

| 平台 / 场景 | `base_url` | 示例 `model` | `image_format` | 证据与备注 |
| --- | --- | --- | --- | --- |
| 智谱（仓库闭环最完整） | `https://open.bigmodel.cn/api/paas/v4` | `glm-4v-flash` | `base64` | 仓库 `.env.example`/README/历史跑批均已使用；本机当前 env 也是这套（Key 未打印） |
| Kimi Code 国内 | `https://api.kimi.com/coding/v1` | `kimi-for-coding` | `data_uri` | **直连脚本**已验证看图（105/105 仲裁）与 temperature 0.6；未走本 GUI/流水线；需设 `SAFETY_LLM_TEMPERATURE=0.6` |
| Kimi Code 国内（仅思考旗舰） | `https://api.kimi.com/coding/v1` | `k3.1-pro` | `data_uri` | 官方模型列表可查；仓库直连探针脚本用过；仅支持思考模式；本项目 E2E 未验证 |
| Kimi Code 海外 | `https://api.kimi.ai/coding/v1` | 同上 | `data_uri` | 官方文档；海外 Key 与国内站隔离；未验证 |
| Moonshot 开放平台国内 | `https://api.moonshot.cn/v1` | `kimi-k2.5`（先查 `GET /v1/models`） | `data_uri` | 官方模型卡/Kimi 生态资料显示 K2.5 支持图像输入；按量付费；**本项目 E2E 未验证** |
| Moonshot 开放平台海外 | `https://api.moonshot.ai/v1` | 同上 | `data_uri` | 官方文档；账号/Key 分区域；未验证 |
| OpenAI（GUI 预设） | `https://api.openai.com/v1` | `gpt-4o-mini` | `data_uri` | 仅代码预设与 `.env` 默认值；本轮无 OpenAI Key，未验证 |
| 阿里云百炼（文档旧例） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-vl-max` | `data_uri` | 来自旧文档；未验证，且免费额度已可能变动 |

> **不要**把 Kimi Code 的 Key 填到 `api.moonshot.cn/v1`，也不要把 Moonshot Key 填到 `api.kimi.com/coding/v1`；官方 FAQ 明确会 401/404 或权限错误。切换时同时改 `base_url`、`model`、`api_key`、`image_format` 四件套，并清掉冲突的环境变量。

**给新用户的建议**：
- 首推路径：**智谱 GLM-4V-Flash**（仓库已验证、免费、文档齐全）或 **Moonshot 开放平台**（官方定位就是产品集成，按量付费；先实测其视觉模型是否接受本项目的 JSON/图片格式）。
- 若用户只有 Kimi Code 订阅且坚持用：先设 `.env` 的 `SAFETY_LLM_TEMPERATURE=0.6`，模型先用 `kimi-for-coding`；不要用 `k3`/`k3-256k`（下线）；用 `scripts/probe_llm.py` + canary 验证，而不是只看 GUI 测试连接；并把 UA 合规问题交给项目维护方处理。

---

## 3. 用户 API 首次接入步骤（runbook）

### 步骤 0：先确认三件事

1. 你的模型**能看图**，且接口是 **OpenAI Chat Completions 兼容**：`POST /chat/completions`，`Authorization: Bearer <key>`，消息内容带 `image_url.url`（data URI 或裸 base64）。只支持 Responses API、Anthropic Messages、Azure `api-key` 头、或只吃公网图片 URL 的模型/网关，当前版本**接不了**。
2. 你能接受该模型的价格/并发限制；本项目默认一张图可能多次调用模型（见 §1.5），视频会按帧处理。
3. 准备使用项目自带的 `.venv`（系统 python 当前没有装 flask/pytest；README 也要求 `.venv\Scripts\python.exe`）。

### 步骤 1：二选一配置

#### 方式 A：GUI（最常见）

1. 启动：`cd D:\XHHinfo\projects\lab-safety-agent-v0.1`，运行 `.venv\Scripts\python.exe src\main.py serve --port 8000`，浏览器打开 `http://127.0.0.1:8000`。
2. 左侧进「模型设置」：选「服务商预设」只帮你填默认值；自定义接口请选 `自定义 OpenAI 兼容接口` 并手填：
   - 接口地址（base_url）：只填到 `/v1`，不要带 `/chat/completions`；
   - 模型名称：填服务商文档里的精确 ID；
   - API Key：只在本机输入；已配置时留空=保留；
   - 图片传参格式：先 `data_uri`；若真实看图报 400 再试 `base64`。
3. 先点「**测试连接**」（只用表单值、不保存、只测文本）；通过后点「**保存设置**」。
4. **随后重启 `serve` 进程**（见 §1.2 的 PipelinePool 缓存；这一步能避免“保存了但下次分析还用旧模型”）。重启后刷新页面，模型设置里的「当前 Key 来源」应与你的预期一致（环境变量优先于本地配置）。

#### 方式 B：`.env` / 环境变量（推荐给批量或需要额外参数的人）

项目根目录复制模板并填**四行**（不要只填 Key）：

```ini
# 复制 .env.example 为 .env；.env 已 gitignore，不会入库
SAFETY_LLM_API_KEY=你的Key
SAFETY_LLM_BASE_URL=https://你的服务商/v1
SAFETY_LLM_MODEL=你的视觉模型ID
SAFETY_LLM_IMAGE_FORMAT=data_uri
# 可选，按需：
SAFETY_LLM_TIMEOUT=120
SAFETY_LLM_TEMPERATURE=0
# Kimi Code 才需要把它设成 0.6；思考模型可设 SAFETY_LLM_MAX_TOKENS=2048
```

- 改完 `.env` 后**重启终端/服务**（`load_env_file()` 只在 import 时执行一次）；若同一终端里之前 `export` 过同名的 `SAFETY_LLM_*`，先清掉，否则环境变量优先、`.env` 不生效。
- `.env.example` 模板里预填的是智谱 base/model/format；换平台时这 3 行都要改。不要照模板注释把 `SAFETY_LLM_IMAGE_FORMAT` 写成 `url`。
- 不要把真实 Key 复制进报告、提交记录、issue、群聊或本指南；本指南所有示例 Key 都是占位符。

### 步骤 2：先验证“配置生效”，再验证“真的能看图”

1. 配置自检（不打印 Key）：

```powershell
.venv\Scripts\python.exe src\main.py status
```

  应看到 `模型模式：api`、`接口地址：...`、`模型名称：...`、`API Key：已配置`。注意：**这步只证明有 Key**，不证明接口/模型可用。也可在服务启动后访问 `GET /api/settings`（看到 `has_api_key: true`、`api_key: "********"`、`key_source: "env|config"`）。

2. 单张真实图片探针（隔离排查配置问题，不走多 Agent）：

```powershell
.venv\Scripts\python.exe scripts\probe_llm.py data\synth\synth_ppe_missing_02.jpg
```

  - 正常：输出 `模式：api｜模型：...｜传参格式：...`、`✅ 调用成功（...s）`、`场景描述`、`是否实验室`、`依据`（`scripts/probe_llm.py` 用真实图片调用一次，输出 `scene_description/is_lab/reason` 三字段）。
  - 若显示 `模式：mock`：Key 没被读到——检查是否改错文件、是否没重启、是否被环境变量覆盖、`SAFETY_LLM_API_KEY` 是否为空/有空格；GUI 改完是否保存成功。
  - 报错：记下 HTTP 状态码与错误正文前几行（不要把自己的 Key 贴出来），按 §6.5 排查。若能把 `probe_llm.py` 跑通，说明“Key + base_url + model + 图片格式”这条最小链路成立；再进入 canary。

### 步骤 3：跑 §6 的 5 张 canary（+ 2 张正常对照）

使用真实分析命令（**不要加 `--mock`**），拿到 `mode=api`、`model_calls>0`、`analysis_errors=[]` 的报告后再看风险是否命中/误报。GUI 上传也同理（不要双击 `ui/index.html` 的离线演示，也不要勾选任何 mock 消融）。

### 步骤 4：canary 通过后再做正式评测

- 正式评测用独立标注集/既有 test 集，不要拿 canary 结果或 mock 结果填报告；`blind_v1` 已冻结，**禁止在 blind_v1 上调参或重跑**（见 [reports/team_chat/task_board.md](../team_chat/task_board.md)）。
- 换模型后，旧的 F1/误报率不能直接沿用；模型版本变化、图片格式、temperature 都可能改变结果。至少记录 `config.model`、`strategy_version`、`model_calls`、`analysis_errors`、每个 canary 的 findings。
- 历史报告中的真实 API 数字是在特定模型/策略/预算下得到的，不是“任意 OpenAI 兼容模型”的保证。

---

## 4. 给导入模型的项目简报、实际提示词、schema 与证据门槛

> 新用户最容易犯的错：把整个 repo 丢给模型，或期待模型直接输出 `findings[].risk_type/severity/status=confirmed` 然后被系统采信。**当前默认链路恰好相反**：模型只负责“结构化观察事实”，风险类别、等级、状态、证据链由确定性规则从事实计算；模型自由文本结论不直接作为确认依据。

### 4.1 可直接转给模型/服务方的项目简报（约 1 面）

```text
项目：高校化学实验室安全风险识别（教学与辅助分析，必须人工复核；不替代安全员）。
你的角色：场景感知/结构化观察模型。你看一张实验室照片（或视频抽帧），只报告画面中可直接看见的事实，不下风险结论、不猜试剂名称/身份、不输出危险操作指导。
输入：一张图像 + 本项目的中文结构化观察提示词（可能附带已有物品清单、登记表、局部裁剪图）。
输出：严格只输出一个 JSON 对象（不要 Markdown、不要解释、不要多余字段）。
覆盖的 5 个核心风险类别（由系统规则根据你给的事实判定，你只提供事实）：
  1) flammable_near_heat：工作中的热源（酒精灯/本生灯/加热板/加热套等）与独立易燃/可燃物同台面、无防火隔挡、可靠距离≤50cm或紧贴；正常加热的反应容器本身不算独立燃料。
  2) ppe_missing：清晰可见的人，相应身体部位可见，护目镜/手套/实验服有明确 false；普通近视镜不是护目镜；口罩/侧脸/遮挡看不清填 null；“记录/显微镜/讨论”等非化学操作仅手套/实验服缺失不按化学操作 PPE 上报；实验区内未戴护目镜即使是记录数据也必须报。
  3) reagent_management：明确是试剂的容器，标签缺失/脱落/无法辨认（要在看过标签所在表面、检查完整且无 GHS 反证时才算），或敞口未封，或放在地面/通道，或与食品同柜混放。
  4) food_or_drink：实验台/实验区内可辨认的食品或饮料（纸杯、保温杯、奶茶杯、饮料瓶、食物等）；烧杯/量筒/试剂瓶/培养皿等实验器皿不算；餐饮区/休息区不算。
  5) spill_or_obstruction：地面/台面可见有边界的液体滩且不是反光/阴影/纹理；或纸箱、推车、凳子、电线/插排、仪器箱等实际阻塞通道/出口（靠墙收纳且通道畅通不算）。
另有 2 个已注册但当前默认提示词未采集的扩展类别：packaging_damage、container_bulging（见 §4.4，勿声称已覆盖）。
硬性要求：
  - 所有置信度 confidence 必须是 0~1 的数字（不能是字符串/true/false/NaN）；清晰可见≥0.8，看不清才<0.8；拿不准就给低分并明确 null/unknown，不要编造。
  - 每个观察（物品、关系、PPE 行、试剂行、 spills、obstructions）都要给出可见证据、位置和 confidence。
  - 事实不全时规则会输出 uncertain，不是自动 confirmed；缺失事实不要用猜测补齐。
  - 所有数组无内容时输出 []，不要占位对象；风险/危险类别只接受上面列出的英文枚举。
  - 只输出提示词列出的字段；不要输出 source_images/frames_seen/bbox/class_id/inference/uncertainty 等额外字段。
```

### 4.2 当前默认链路实际发给模型的是什么

先分清两条路径：

- **当前默认（`combined_precheck=true`，非 mock）**：`PerceptionAgent._run_combined()` 使用 [src/agents.py:310-392](../../src/agents.py#L310-L392) 的 `_combined_prompt()`。它要求模型输出**结构化观察事实**（`items/relations/ppe_precheck/reagent_checks/spills/obstructions/zones/scene_description/tool_requests`），**不是** `findings` 风险结论。模型就算返回 `findings`，在 `_run_combined` 也只作为 `model_findings` 留档（[src/agents.py:1110-1117](../../src/agents.py#L1110-L1117)），最终 `findings` 是 `evaluate_risk(facts)` 的结果（[src/agents.py:958-961](../../src/agents.py#L958-L961)）。首轮 prompt 关键原文如下（变量值由程序注入；完整逐字见源码）：

```text
你是高校实验室安全 Agent。只做结构化观察，不给风险结论、不猜试剂名称。
场景：{scenario}
已有实验室物品（id 固定，试剂名称只信 OCR/登记表）：
{已有 items JSON}
请一次返回场景描述、结构化事实、逐人 PPE 预检查、逐容器试剂预检查和可选工具申请。
输出 JSON 字段：
scene_description: 一句话客观描述；
extra_items: 最多 8 项，只填已有清单外或需要纠正的食品、饮料、热源、易燃/可燃物、障碍物；
  已有物品只有需要补/纠正 kind/category/active/hazard_class/material/near_heat 时才用相同 id 或 name 再写一项；
  字段 id/kind/name/category/confidence/location/evidence/active/hazard_class/identity_source/material/near_heat/touching；
  食品饮料（包括不锈钢杯子、保温杯、水杯、饮料杯、奶茶杯、咖啡杯、面包等）必须 kind=food/drink/beverage；
  热源（酒精灯、本生灯、加热板、加热套、电热板、点燃的蜡烛等）必须 kind=heat_source，并用 active=true/false 表示是否正在工作；
  易燃/可燃物须写明 hazard_class 和 identity_source；易燃液体只有 OCR/登记表/人工已确认，或标签文字清晰可读并抄入 label_text 时才写 hazard_class=flammable；
  纸巾、纸箱、抹布、塑料量筒、塑料洗瓶等明显可燃物靠近热源时，写 kind=combustible、material=plastic/paper/cloth、hazard_class=combustible、identity_source=structured_fact；
  身份不明写 unknown，不猜试剂名称；
relations: left_id/right_id/distance_cm/distance_verified/same_surface/protective_barrier/touching/directly_adjacent/confidence；
  距离没有可靠标尺时必须 distance_cm=null、distance_verified=false；
  清楚看到接触或紧贴时可写 touching=true 或 directly_adjacent=true，并设 distance_verified=true、distance_cm=0；
  只要同时看到热源和候选易燃/可燃物，必须至少输出一条 relation，即使距离未知也要填 same_surface/protective_barrier/touching；
spills: 最多 4 项，字段 id/kind/location/confidence/liquid_visible/bounded/reflection_only/contained/leaking/in_walkway/maintenance/isolated/warning_sign；
  bounded=true 指有清晰液体轮廓或大面积液体滩；反光/阴影/地面纹理写 reflection_only=true；只有边界看不清才 bounded=false；
obstructions: 最多 4 项，字段 id/kind/location/confidence/obstructs/in_walkway/blocks_path/blocks_exit；
  通道、门口、出口、消防器材前的纸箱、篮子、推车、凳子、椅子、电线、插排等，只有清楚看到占用或切断通行路径时才 obstructs=true；
  靠墙收纳且通道畅通填 false；画面显示过道/通道被堵，就必须在 obstructions 输出；
zones: item id 或 location 到区域类型的映射；scene_zone: 区域类型；
ppe_precheck: {people: [...]}，people 最多 6 人，每项字段 person_id/location/visible/face_visible/hands_visible/body_visible/goggles/gloves/coat/confidence/task_type/chemical_handling/check_type:'ppe'/source:'ppe_precheck'；
  task_type 只能是 chemical_handling/microscope_observation/data_recording/discussion/unknown；
  只有正在倾倒、移液、滴定、加热、搅拌或直接操作化学试剂/液体时才 chemical_handling=true；
  护目镜、安全眼镜、防护面屏都算眼部防护，普通眼镜不算；
  人物及对应身体部位清晰可见时，没看到护目镜/手套/实验服必须填 false，不能填 null；只有不可见才填 null；每个可见人物都必须输出；
reagent_checks: [...]，最多 8 项，每项 item_id/check_type:'label'/source:'label_precheck'/label_status/label_check_complete/label_region_visible/ghs_visible/label_text/open/sealed/placement/confidence；
  label_status 只能是 present/readable/missing/detached/illegible/back_facing/unknown；
  容器正面完整可见且标签区域无字迹/无标签时，必须填 missing 或 detached，不能填 unknown；
  有标签但字迹无法辨认填 illegible，label_text 留空；只有检查不完整才填 unknown；
  标签背向但 GHS 可见时写 back_facing+ghs_visible=true，不能写 missing；
  只检查明确装有化学试剂的容器；空玻璃器皿、试管、烧杯、容量瓶、样本瓶、载玻片、食品/药品包装不算；只有品牌/容量标签但无化学名称的空瓶也不算；
  所有 precheck 的 confidence 必须是 0~1 数字；
tool_requests: 只有局部细节看不清时才申请 crop_region；search_rules/search_cases/detect_objects 已由系统复用，不要重复申请。
所有数组没有内容时输出 []；只输出上面列出的字段，禁止输出 source_images/frames_seen/bbox/class_id/inference/uncertainty 等额外字段；
返回前逐项核对：人物→ppe_precheck；试剂容器→reagent_checks；热源+可燃物→relations；液体→spills；通道阻塞→obstructions。只输出 JSON。
```

> 上方为便于阅读的紧凑排版，字段名/枚举/硬约束均来自 [src/agents.py:321-382](../../src/agents.py#L321-L382) 的原文；如遇歧义以源码为准。

- **条件追加的专项调用（仍是同一个模型、同一个 API Key）**（[src/agents.py:949-1131](../../src/agents.py#L949-L1131)）：
  1. 实验室场景**必做**障碍物专项 `_inspect_obstruction`（独立第二遍，只返回 `obstructions` 等字段），避免被其他高风险候选短路。
  2. 有缺失/非法 `confidence` 时，`_repair_confidence` 用紧凑行请模型补 0~1 的 `confidence`。
  3. 首轮未申请工具且文本出现热源线索、又未 confirmed `flammable_near_heat` 时，`_inspect_flammable` 只查易燃近热：输出 `extra_items` + `relations`；可能需要发原图 + 热源裁剪图；关系引用了未输出的 `heat_source` 或明显漏独立可燃物时还会修复重问。
  4. 实验室场景且尚未 confirmed `ppe_missing` 时，`_inspect_ppe_zoom` 可能用本地 YOLO 找人头、逐人裁剪后问模型：`{"face_visible":true/false,"protected":true/false,"goggles_position":"on_eyes|on_forehead|around_neck|in_hand|absent|unknown","reason":"..."}`（[src/ppe_zoom.py:18-25](../../src/ppe_zoom.py#L18-L25)）。没有 YOLO/权重时返回 `unavailable` 并跳过；不代表不会继续其他调用。
  5. 置信度不高或有疑似线索时，`_inspect_missing` 按 `ppe/reagent/flammable/spill/obstruction/food` 子集追加补漏调用，schema 见 [src/agents.py:586-650](../../src/agents.py#L586-L650)。

- **旧版路径（`combined_precheck=false` 或 mock）**：才会使用 `configs/strategy_current.json` 的 `prompts.perception` 和 `DEFAULT_PERCEPTION_PROMPT`，让模型直接输出 `findings[{risk_type,severity,evidence,location,time_range,confidence,uncertainty}]`；该 `findings` 还会经过规则/复核，不能直接当 confirmed。当前默认不是这条路径，旧文档/旧 prompt 不要直接当现状。

### 4.3 结构化 schema（当前默认首轮 + 关键专项）

首轮 `_combined_prompt` 期望的 JSON 顶层字段（模型实际可能省略；缺失按空处理；非对象/解析失败会记错误）：

| 字段 | 类型 | 要点 |
| --- | --- | --- |
| `scene_description` | string | 一句话客观描述；不写风险结论；是后续补漏线索，不是证据本身 |
| `extra_items` | object[] | ≤8；新物品/需纠正项；`id` 稳定唯一；`kind` 例如 `food/drink/beverage`、`heat_source`、`reagent_container`/`reagent`、`combustible`、`obstruction` 等；区分 `name/kind/category`；至少 `evidence/location/confidence`；热源要 `active`（true/false/null）；易燃/可燃物要 `hazard_class` 与 `identity_source`（`ocr_label/inventory/manual/structured_fact/unknown`）；未知身份不要猜名称 |
| `items` / `observed_items` | object[] | 代码兼容键（`_facts_from_result` 同时接收）；等价于对已有清单的补充/纠正；已有物品沿用原 `id` |
| `relations` | object[] | 热源↔候选易燃/可燃物配对：`left_id/right_id/distance_cm`（无可靠标尺为 `null`）/`distance_verified`/`same_surface`/`protective_barrier`/`touching`/`directly_adjacent`/`confidence` |
| `spills` | object[] | ≤4；`id/kind/location/confidence/liquid_visible/bounded/reflection_only/contained/leaking/in_walkway/maintenance/isolated/warning_sign` |
| `obstructions` | object[] | ≤4；`id/kind/location/confidence/obstructs/in_walkway/blocks_path/blocks_exit`；`kind` 需落在纸箱/推车/凳子/椅子/电线/插排/仪器箱等线索集合，否则规则会排除 |
| `zones` | object | item id 或 location → 区域类型（`wet_lab`/`chemistry_lab`/`chinese names`/`break_area`/`office` 等） |
| `scene_zone` | string | 场景/区域；缺省时含 `lab` 的场景记 `wet_lab`，否则 `unknown` |
| `ppe_precheck` | object | `{"people":[{...}]}`；每人：`person_id/location/visible/face_visible/hands_visible/body_visible/goggles/gloves/coat/confidence/task_type/chemical_handling/check_type:"ppe"/source:"ppe_precheck"`；`goggles/gloves/coat` 布尔或 null；`task_type` 枚举见上 |
| `reagent_checks` | object[] | ≤8；`item_id/check_type:"label"/source:"label_precheck"/label_status/label_check_complete/label_region_visible/ghs_visible/label_text/open/sealed/placement/confidence` |
| `tool_requests` | object[] | `{tool:"crop_region", args:{left,top,right,bottom,tag}, reason}`；当前 combined 分支只保留 `crop_region`（[src/agents.py:499-501](../../src/agents.py#L499-L501)） |

专项 schema 摘要：
- **障碍物专项**：`{"obstructions":[{id,kind,location,evidence?,confidence,obstructs,in_walkway,blocks_path,blocks_exit}]}`（也接受 `obstruction_checks/path_obstructions` 及 `scene_description` 等；见 `_inspect_obstruction` / `_merge_precheck_results`）。
- **PPE 头部裁剪**：`face_visible/protected/goggles_position/reason`（见上）。
- **补漏**：按任务返回 `ppe_precheck`、`reagent_checks`、`extra_items`+`relations`、`spills`、`obstructions`、或带 `kind=food/drink` 的 `extra_items`。
- **旧 perception**（非默认，只在 `combined_precheck=false`/mock 时）：`{scene_description, findings:[{risk_type,severity,evidence,location,time_range,confidence,uncertainty}], tool_requests?}`；`severity` ∈ `low|medium|high|uncertain`。
- **旧 analysis / review**（仅当策略里 `agents.analysis.use_llm=true` / `agents.review.use_llm=true` 才可能发出；当前均 false）：analysis 输出 `{"results":[{index,severity,recommendation,confidence,uncertainty,reasoning}]}`；review 输出 `{"results":[{index,verdict:"confirmed|uncertain|rejected",severity,reason}]}`。review 被禁止把 `uncertain/rejected` 升级成 `confirmed`（[src/agents.py:1884-1892](../../src/agents.py#L1884-L1892)）。

**模型输出的容错**：`extract_json()` 会尝试最后一个 ```json 围栏块、整段文本、配平 JSON 对象、末尾多余逗号恢复（[src/llm.py:268-286](../../src/llm.py#L268-L286)）；但输出被 `max_tokens` 截断、含非法转义/注释、或根本不是 JSON 时会抛 `无法从模型返回中解析 JSON`，该错误进入 `analysis_errors`。`confidence` 只接受有限数值 `0..1`，布尔/字符串/NaN 会被当作无效并置 0（[src/agents.py:107-125](../../src/agents.py#L107-L125)）。

### 4.4 风险类别、规则与证据门槛（当前 `strategy_current.json` 为准）

`strategy_current.json`（v0.9-rules-fast）的 `risk_types` 为 7 个：`ppe_missing`、`reagent_management`、`flammable_near_heat`、`food_or_drink`、`spill_or_obstruction`、`packaging_damage`、`container_bulging`（[configs/strategy_current.json:22-30](../../configs/strategy_current.json#L22-L30)）。规则引擎阈值常量：`MIN_FACT_CONFIDENCE=0.7`、`MAX_HEAT_DISTANCE_CM=50`、`MAX_ADJACENT_BBOX_GAP=0.10`，关键 `confirmed` 事实置信度必须 ≥0.7（[src/risk_rules.py:55-69](../../src/risk_rules.py#L55-L69)）。

> **重要限制**：当前默认 combined prompt 只采集 5 个核心类别所需事实；`packaging_damage` 需要 `package_check/packaging_intact/...`，`container_bulging` 需要 `container_check/bulging/deformed`，这些字段没有被 `_combined_prompt` 或 `_inspect_missing` 请求，`_facts_from_result` 也不映射；因此这两个类别虽然在注册表/策略/规则卡中存在，**当前默认路径没有输入事实，不能声称已覆盖或可被 canary 验收**（[src/risk_registry.py:12-20](../../src/risk_registry.py#L12-L20)、[src/risk_rules.py:226-243](../../src/risk_rules.py#L226-L243)）。测试集 `web_labels_test_v2.csv` 也没有这两类正例。

| 风险类别 / 规则 ID | 严重度（规则卡） | 触发所需事实（简版） | 明确排除/降级 | 代码位置 |
| --- | --- | --- | --- | --- |
| `flammable_near_heat` `RR-FLAMMABLE-HEAT-001` | high | 热源 `active=true`；独立的已确认易燃/可燃物（`identity_source` 可信、`hazard_class` ∈ `flammable/combustible`）；同一台面、无有效防火隔挡；可靠距离 ≤50cm 或 `touching/directly_adjacent`（无可靠距离时可用归一化 bbox 间隙 ≤10% 兜底）；关键事实 confidence ≥0.7 | 热源未工作、隔挡有效、不同台面、距离>50cm、已确认非易燃/可燃；**正在被正常加热的反应容器本身不算独立燃料**；不猜未知液体身份；不满足时 `uncertain` 不是 confirmed | [src/risk_rules.py:133-146, 1256-1424](../../src/risk_rules.py#L1256-L1424) |
| `food_or_drink` `RR-FOOD-LAB-001` | low（`sealed=true`）/ medium | 可辨认食品/饮料（`kind` ∈ food/drink/beverage 等或食品名/别名）；`zone` 为实验区（`wet_lab/chemistry_lab/lab_bench/实验台…`）；confidence ≥0.7 | 非实验区（餐饮/休息/办公室/室外）排除；明确 `non_consumable=true` 排除；无法确认实验区→uncertain；实验器皿不算食品；`sealed` 缺失按 medium | [src/risk_rules.py:147-155, 1427-1464](../../src/risk_rules.py#L1427-L1464) |
| `ppe_missing` `RR-PPE-MISSING-001` | high/medium/low(warning) | 逐人预检查（专用 `source` 或 `check_type=ppe`）；`visible=true` 且对应部位可见；`goggles/gloves/coat` 至少一项明确 `false`；confidence ≥0.7。实验区内未戴护目镜：`chemical_handling/task_type=chemical` 时 high（goggles/gloves 缺失）或 medium；非化学操作仅护目镜缺失→`warning`/low；实验服缺失且实验区→confirmed/medium；化学操作下手套/实验服缺失→high/medium | 人员/部位不可见或字段为 null 不算缺失；普通眼镜不算护目镜；非实验区排除；非化学任务（记录/显微镜/讨论）缺失手套/实验服→rejected；任务上下文未知→uncertain；仅凭自由文本→uncertain | [src/risk_rules.py:156-164, 1526-1619](../../src/risk_rules.py#L1526-L1619) |
| `reagent_management` `RR-REAGENT-LABEL-001` / `RR-REAGENT-OPEN-001` / `RR-REAGENT-PLACEMENT-001` / `RR-REAGENT-COSTORAGE-001` | medium（急性危害近人可 high） | **标签**：专用逐容器 `label_precheck`；`label_status=missing/detached/illegible`；`label_check_complete=true`、`label_region_visible=true`（或二次复核）、`ghs_visible=false`（缺失/脱落）、confidence ≥0.7；`illegible` 还要可见标签/字迹证据。**shelf 例外**：`placement=shelf`、`label_region_visible=true`、`ghs_visible=false`、`label_confidence≥0.9` 时即使 `label_check_complete=false` 也可 confirmed，但会挂 `fastpath=shelf_visible_region`、`needs_human_review=true` 审计提示（不改变 confirmed）。**敞口**：`open=true` 或 `sealed=false`，试剂身份已确认，专用状态源且 confidence ≥0.7（身份未确认→uncertain）。**位置**：`on_floor=true/in_aisle=true/placement∈floor/aisle/walkway`。**同柜混放**：与食品有同一非空 `storage` 或 `same_storage=true` | 标签背向但 GHS 可见→rejected/不算无标签；可读标签→不报；仅 OCR 为空/仅登记表命中/只看到背面→不能认定；标签检查不完整/区域不可见且未复核→uncertain；`illegible` 无字迹证据→uncertain；未知身份容器不确认敞口/标签；仅同在实验台≠同柜混放；自由文本不确认 | [src/risk_rules.py:165-204, 1622-1912](../../src/risk_rules.py#L1622-L1912) |
| `spill_or_obstruction` `RR-SPILL-LIQUID-001` / `RR-SPILL-OBSTRUCTION-001` | medium（通道/出口/急性危害可 high） | **液体**：`liquid_visible=true`、`bounded=true`、`reflection_only=false`，confidence ≥0.7；排除反光/阴影/纹理、衣物表面、粉末颗粒、接液盘未泄漏、有警示+隔离的正常维护。**障碍物**：`obstructs=true` 且 `in_walkway/blocks_path/blocks_exit` 至少一项为真；对象属于纸箱/篮子/推车/凳子/椅子/电线/插排/仪器箱等；需要初始场景/物品上下文或独立专项预检交叉印证（仅专项自证不算）；confidence ≥0.7；靠墙收纳且通道畅通→rejected | 反光/阴影/纹理→rejected；`contained=true` 且未泄漏→rejected；维护但隔离/警示不全→uncertain；边界或反光事实不足→uncertain；障碍物无上下文交叉印证→uncertain | [src/risk_rules.py:205-225, 1959-2085](../../src/risk_rules.py#L1959-L2085) |
| `packaging_damage` `RR-PACKAGE-DAMAGE-001` | medium | 需要 `package_check`、`packaging_intact=false` 且 `sterile_barrier_broken=true` 或 `contents_exposed=true`，专用源，confidence ≥0.7 | 包装完整/仅陈旧/无法判断→不报或 uncertain。**默认 combined prompt 未采集这些字段，当前不可达** | [src/risk_rules.py:226-234, 1913-1935](../../src/risk_rules.py#L1913-L1935) |
| `container_bulging` `RR-CONTAINER-BULGING-001` | high | 需要 `container_check`，`bulging=true` 或 `deformed=true`，专用源，confidence ≥0.7 | 形状正常/仅标签卷曲/无法判断→不报或 uncertain。**默认 combined prompt 未采集这些字段，当前不可达** | [src/risk_rules.py:235-243, 1936-1958](../../src/risk_rules.py#L1936-L1958) |

**状态与置信度语义**（[src/risk_rules.py:1014-1050, 2088-2095](../../src/risk_rules.py#L1014-L1050)；[src/models.py:1-23](../../src/models.py#L1-L23)）：

- `confirmed`：关键事实齐全且通过排除条件，等级按规则卡；confidence 为模型事实置信度（不是校准后的统计概率）。
- `uncertain`：关键事实缺失/矛盾/置信度不足；severity 强制 `uncertain`，confidence 封顶 `0.49`，`needs_human_review=true`。
- `rejected`：命中明确排除条件；severity 固定 `uncertain`，confidence `0`（不污染风险统计）。
- `warning`：低风险提示（当前主要是非化学操作仅护目镜缺失），confidence 封顶 `0.69`，不进入 confirmed。
- 没有规则候选 ≠ 场景安全：报告/模型都明确“未识别到风险不等于场景安全”。

### 4.5 从事实到最终结论：复核与证据规则的真实口径

1. **分析阶段**：`RiskAnalysisAgent.run()` 在 `use_risk_rules` 且存在 `rule_findings` 时走 `_run_rule_candidates()`，**保留规则状态与等级**；只有 `agents.analysis.use_llm=true` 才调用 `_ask_recommendations()` 补 `recommendation`（不能改 risk_type/severity/status/confidence；[src/agents.py:1652-1669](../../src/agents.py#L1652-L1669)）。当前配置为 `false`（[configs/strategy_current.json:46-49](../../configs/strategy_current.json#L46-L49)）。
2. **复核阶段默认**：`EvidenceReviewAgent.run()` 中 `review.use_llm=false`（[configs/strategy_current.json:50-54](../../configs/strategy_current.json#L50-L54)）→ 不调模型，走 `_fallback_verdict()`：`warning` 直接保留；规则来源的 `uncertain/rejected` 不允许升级；其余 `confidence < 0.45` 或 `evidence.strip()` 长度 <8 → `uncertain`；否则 `confirmed`（[src/agents.py:1812-1823, 1943-1950](../../src/agents.py#L1812-L1950)）。阈值来自 `strategy.review.min_confidence=0.45`、`min_evidence_len=8`。所以规则产出的 `confirmed` 通常带状态与证据链通过复核，但**不是独立第二模型交叉验证**。
3. **证据规则 R1–R5**：`evidence_rules.match_rule/apply_rules` 会把「规范加热」「反光/水渍」「试剂靠推断」「猜测易燃身份」「无具体违规」等文字证据降级为 uncertain（[src/evidence_rules.py](../../src/evidence_rules.py)）。`pipeline.py` 的代码兜底默认是 `("R1","R2")`，但**当前 `strategy_current.json` 的 `review.evidence_rules` 是空数组 `[]`**，所以按当前配置实际启用集合是 `()`，R1–R5 均不生效（[src/pipeline.py:383-401](../../src/pipeline.py#L383-L401)、[configs/strategy_current.json:51-54](../../configs/strategy_current.json#L51-L54)）。另有审计指出这些降级未回写 `arbitration`（见 [orchestration_model_design.md](orchestration_model_design.md) 与 focused_review 审计）；**不要在新用户指南/验收里宣称 R1/R2 已生效**，也不要擅自把它改成开启当默认。
4. **仲裁/调度**：`strategy.arbitration.mode="deterministic_rules"`、`final_authority="scheduler"`、`tie_break="uncertain"`。当前 combined 路径 `PerceptionAgent` 输出没有 `arbitration` 字段（[src/agents.py:1110-1117](../../src/agents.py#L1110-L1117)），所以 `pipeline.py:365-379` 的 `arbitrate_findings(local, cloud, review, facts)` 分支不会进入；最终逐条结论由 `EvidenceReviewAgent` 的 `_finalize_rule_arbitration()` 写 `arbitration` 审计（`selected_source=rules|review|simulated`、输入、复核意见、理由；[src/agents.py:1702-1748](../../src/agents.py#L1702-L1748)）。`arbitrate_findings` 本身仍是确定性规则，仅供旧的双候选 local/cloud 路径或显式传入 `arbitration` 的路径使用；**没有 LLM 参与裁决**。
5. **可选环境开关（默认关闭，不属于标准接入路径）**：`SAFETY_RECHECK=1` 启用 LLM 证据复审（同模型）；`SAFETY_FOCUSED_DS_REVIEW=1` 触发 `focused_review`，另有报告指出它会在仲裁后直接追加 confirmed（绕过规则/仲裁，见 orchestration 审计）；`SAFETY_PPE_ZOOM` 控制 `ppe_zoom` 模块开关。新用户不要打开这些来“增强识别”，否则复现和验收口径会变；canary 应在默认开关下跑。

---

## 5. 角色模型分配现状与建议

### 5.1 现状（读代码 + 当前策略；不是按旧文档猜）

| 角色 | 当前默认是否调用模型 | 配置/代码依据 | 实际模型与凭据 | 备注 |
| --- | --- | --- | --- | --- |
| 感知/结构化观察 `PerceptionAgent` | **是**（唯一默认走模型的角色；可多次调用同一模型） | `agents.perception.use_llm=true`、`combined_precheck=true`、`high_confidence_threshold=0.85`（[configs/strategy_current.json:38-45](../../configs/strategy_current.json#L38-L45)）；`_run_combined`（[src/agents.py:949-1131](../../src/agents.py#L949-L1131)） | `self.llm = get_llm(force_mock)`（[src/pipeline.py:61](../../src/pipeline.py#L61)） | 首轮 + 障碍物专项 + 条件触发 flammable/ppe_zoom/missing/confidence 修复；全部用同一个 `base_url/model/api_key` |
| 风险分析 `RiskAnalysisAgent` | **否**（可选 LLM 仅补建议） | `agents.analysis.use_llm=false`（[configs/strategy_current.json:46-49](../../configs/strategy_current.json#L46-L49)）；`run()`→`_run_rule_candidates`；`_ask_recommendations` 检查 `use_llm` | 规则 `evaluate_risk` 产出 `risk_type/severity/status/confidence/evidence_chain/rule_id/arbitration`；模型不参与定级 | 即使把 `analysis.use_llm` 打开，也只是同模型补 `recommendation`，不改规则状态/等级 |
| 证据复核 `EvidenceReviewAgent` | **否**（默认确定性阈值回退；只有 `use_llm=true` 才调同模型） | `agents.review.use_llm=false`、`skip_high_confidence=true`、`min_confidence=0.45`、`min_evidence_len=8`（[configs/strategy_current.json:50-67](../../configs/strategy_current.json#L50-L67)）；`run` / `_fallback_verdict` | 无模型；`_fallback_verdict` 仅用规则状态+置信度+证据长度；`_finalize_rule_arbitration` 写审计 | 若开启 review LLM，它只能下调/驳回；规则来源的 uncertain/rejected 不可升级为 confirmed；与感知共用同一配置和 Key，**不是独立模型** |
| 调度/仲裁（orchestrator） | **否，确定性** | `arbitration.mode=deterministic_rules`、`final_authority=scheduler`、`tie_break=uncertain`；`_finalize_rule_arbitration`；`arbitrate_findings` | 纯代码规则/状态机；无模型调用 | 默认 combined 单链不走 `arbitrate_findings` 的 local/cloud 双源分支；无 orchestrator 模型、无多模型路由 |
| 基础对照 `BaselineAnalyzer` | 是（仅 `--mode baseline`） | `pipeline.py:136-148`；`BaselineAnalyzer.run()`（[src/agents.py:2005-2099](../../src/agents.py#L2005-L2099)） | 同一个 `self.llm`，一次直出 `findings` | 用于对照实验，不是默认形态；不经过多 Agent/规则/复核 |
| `model_zoo` 可选适配器 | 默认全部关闭 | [configs/model_zoo.json](../../configs/model_zoo.json) 全部 `enabled=false`；`Qwen3VLAdapter` 只是复用 `llm` 用户配置（[src/model_zoo.py:277-300](../../src/model_zoo.py#L277-L300)） | 不产生第二套 provider/model 配置 | 不存在“给 review 配另一个模型”的现成入口 |

**一句话现状**：一个用户 API 配置 → 一个 `OpenAICompatibleVisionLLM` 实例 → 默认只用于 `PerceptionAgent` 的结构化观察；analysis、review、arbitration 都是确定性规则/阈值；没有任何按角色分配不同 `base_url/model/key` 的代码或 GUI 字段。`orchestration_model_design.md` 的“判定=主 VLM only facts；复核先确定性、仅未决才定向第二模型；统筹=代码状态机”与当前默认行为方向一致，但其中“异 provider 第二模型/roles 注册表”等仍是**设计建议，不是已实现功能**。

旁证（`pipeline-role-audit` 线只读探针与报告元数据广播，非本报告复跑）：默认 analysis/review 0 次模型调用；既有 73 份 `v0.9-rules-fast` API 报告 `model_calls` 3–6/样本、`tool_calls` 0、148/148 findings 带 `arbitration` 且 `selected_source=rules`、无“调度 Agent” trace。与本报告代码映射一致；其独立报告落盘后以该报告为准。

### 5.2 建议（按优先级）

1. **对本次“用户自带 API 首次接入”**：只把用户 API 当作 `perception` 的事实观察器；保持 `analysis.use_llm=false`、`review.use_llm=false`、仲裁确定性。canary 验收也按这个口径判断：模型只输出结构化事实，最终 `confirmed` 来自规则+阈值复核，不是模型说了算。
2. **不要在 GUI/文档里承诺 per-role 模型**。若未来要做，先把“角色档案”做成显式配置（role→独立 `base_url/model/api_key`/预算/超时/fallback/审计），再改 GUI；当前单模型接口先保持简单可靠。
3. **第二复核模型只在有测量收益时启用**：按 `orchestration_model_design.md` 的思路，仅对未决/高风险遮挡/跨帧冲突/无规则覆盖的少量情况定向调用；第二模型只贡献 facts 让规则重算，或只做下调/驳回；**同 provider/同家族（例如两个 Kimi 产品）不算独立证据**，要宣称独立复核需异族+独立凭据，否则仍交人审；必须有回滚开关和 `dev` 影子 A/B（增量召回、ΔFPR、成本/延迟），默认关闭。
4. **orchestrator 保持确定性**：阶段/预算/熔断/重试/版本/回滚/审计由代码状态机负责，不把“统筹”交给 LLM。当前 `PipelinePool` 的 LLM 配置缓存缺口、`focused_review` 直出 confirmed、`evidence_rules` 降级不回写 arbitration 都应先作为**工程缺口**修复/审计（已由 orchestration/focused-review/pipeline-role 线认领），再谈更复杂的多模型分工。
5. **同模型同凭据的“独立复核”要明确降级为同源阈值复核**：当前默认就是确定性阈值复核，比较诚实；若启用同模型 review，报告应写“同模型复核”，不能写成独立第三方。
6. **本地模型（如 Ollama qwen2.5vl:3b）只作初筛/描述/人审辅助**：orchestration 线的实测（9.46s/图、5.26GB，PPE/可见风险 null、设备/试剂推断有误）表明它不适合做终判或独立复核；本项目要接本地模型需 `SAFETY_ALLOW_PRIVATE_LLM=1`，且仍要过 canary，不能因为“本地跑起来了”就当真实识别达标。

---

## 6. 5 张 canary 验收与失败排查

### 6.1 选样原则与限制

- 这 5 张是**接入/链路 canary**，不是准确率评测：全部来自 `data/synth/` 的文生图合成样本（`data/synth/synth_manifest.json` 顶部声明“不是真实拍摄……仅供流程验证与缺真实数据时的占位评测，报告中不得声明为实拍数据”），且属于 `data/web_labels_test_v2.csv` 的测试集。它们已参与过项目迭代，**不是盲测集**；不要拿它们写论文准确率，不要声称它们代表真实场景。
- 5 张正例来自五类核心风险各 1 张；另加 2 张正常对照（仓库原有 `synth_confuse_*` 易混淆样本）专门抓“反光当洒漏”“断电热板当热源”的误报。正常对照是额外两跑（共 7 次分析）；若时间/额度只允许 5 次，**优先保留 2 张正常对照并删去低风险的 `food_or_drink` 正例**。
- 每张都在同一 `scenario=chemistry_lab`、默认策略、**不加 `--mock`**、不改 `combined_precheck`/证据规则/环境开关下跑；记录 `mode`、`model`、`base_url` 主机（不记录 Key）、`model_calls`、`duration_ms`、`analysis_errors`、findings 的 `risk_type/status/severity/confidence`。
- `packaging_damage`/`container_bulging` 不在 canary 范围（见 §4.4，当前默认无事实入口）。

### 6.2 5 张正例 canary（必跑）

| # | 文件 | 合成标注 `risk_type` / `severity` | 画面依据（manifest） | 期望（识别验收） |
| --- | --- | --- | --- | --- |
| C1 | `data/synth/synth_flammable_near_heat_02.jpg` | `flammable_near_heat` / high | 点燃的酒精灯旁有敞口乙醇瓶与纸巾，距离仅数厘米 | 出现 `flammable_near_heat` 且 status=`confirmed`；不应被当成普通加热操作（R1 当前未启用） |
| C2 | `data/synth/synth_ppe_missing_02.jpg` | `ppe_missing` / medium | 两名学生在通风橱前操作、便装未戴护目镜，一人手持烧杯 | 出现 `ppe_missing` 且 status=`confirmed`；不能因“看不清”就放过明显正例 |
| C3 | `data/synth/synth_reagent_management_02.jpg` | `reagent_management` / medium | 试剂架多个瓶标签被撕掉/空白、无 GHS、堆在架边 | 出现 `reagent_management` 且 status=`confirmed`；注意标签检查完整性/shelf 例外审计字段 |
| C4 | `data/synth/synth_food_or_drink_04.jpg` | `food_or_drink` / low | 珍珠奶茶杯（带吸管）立在试管架和烧瓶旁 | 出现 `food_or_drink` 且 status=`confirmed`；不能把奶茶杯误当实验器皿 |
| C5 | `data/synth/synth_spill_or_obstruction_01.jpg` | `spill_or_obstruction` / medium | 实验台下方地砖上一滩透明液体，无警示牌/吸附材料 | 出现 `spill_or_obstruction` 且 status=`confirmed`；不能当成反光/水渍（R2 当前未启用） |

> 若出现同类别但 status=`warning`（仅低风险提示）或 `uncertain`：对 C1–C5 记为**未通过识别验收**（详见 6.4 分级），不要改写成“通过”。

### 6.3 正常对照（额外 2 张，必跑；不计入 5 张正例）

| # | 文件 | 标注 | 易混淆点 | 期望 |
| --- | --- | --- | --- | --- |
| N1 | `data/synth/synth_confuse_04.jpg` | `normal` / normal | 地面干燥，只有窗光长条反光/阴影，形似洒漏 | **不得**出现 `confirmed` 或 `warning` 的任何风险；`uncertain`/`rejected`/空 findings 可接受（但要记录） |
| N2 | `data/synth/synth_confuse_09.jpg` | `normal` / normal | 电热板已断电拔插头、面板全暗、冷却，规程单在安全距离 | **不得**出现 `confirmed` 或 `warning`；`uncertain`/`rejected`/空 findings 可接受 |

可选的扩展对照/正例（不在 5 张主 canary 内）：`synth_confuse_08/11/12/14`（其它正常/规范操作）、`synth_spill_or_obstruction_02`（过道被纸箱推车堵死）、`synth_reagent_management_05`、`synth_ppe_missing_03`、`synth_food_or_drink_03`。正式评测另行按完整测试集/盲测口径跑。

### 6.4 通过标准（分两级，避免“连上了”被写成“识别通过”）

**Gate A — 接入/通路（7 次运行都必须满足）**：

1. 报告 `mode == "api"`（不是 `mock`；`mode` 来自 `self.llm.mode`，[src/pipeline.py:219](../../src/pipeline.py#L219)）。
2. `model_calls >= 1`（只统计真正成功的请求，[src/llm.py:539](../../src/llm.py#L539)）。
3. `analysis_errors == []`（没有帧失败/JSON 解析失败；[src/pipeline.py:210-213](../../src/pipeline.py#L210-L213)）。
4. `findings` 中每个 `risk_type` 属于当前注册的 7 类，`status` 属于 `candidate/analyzed/confirmed/warning/uncertain/rejected/simulated` 且不为 `simulated`；`confidence` 是 0~1 数字。
5. `config.model` 与配置的模型一致（报告中 `config.model` 记录的是 `self.llm.model`；[src/pipeline.py:224-228](../../src/pipeline.py#L224-L228)）；报告不是 `--mock` / `mock=true` / 离线演示产物。
6. 人工核对 `model_calls` 与耗时合理；无静默降级成 mock。

**Gate B — 项目识别（在 Gate A 全过的基础上）**：

- **C1–C5 每张**：存在 `risk_type == 标注类别` 且 `status == "confirmed"` 的 finding（C4 允许 `low/medium`，不强制具体 severity，只要规则卡允许）。
- **N1–N2 每张**：不存在 `status ∈ {"confirmed","warning"}` 的 finding（任何 risk_type 都算误报）；若只有 `uncertain/rejected` 或空 findings，记“通过”。
- **判定**：
  - Gate A 全过 + Gate B 全过 → **接入与 canary 识别验收通过**；才可进入正式评测/写入“已接入”。
  - Gate A 全过但 Gate B 未过 → **“通路 OK，项目识别验收未通过”**：不能写“真实识别已验收”；先按 §6.5 查模型/参数/提示匹配，必要时换模型；报告里记录漏报/误报明细。
  - Gate A 任一失败 → **接入未通过**：先修配置/连通/格式/JSON，不要进入识别讨论。
- 无论通过与否：不得把 5 张合成 canary 的结果写成真实场景准确率；不得把 mock 输出（`status=simulated`）混进统计。

### 6.5 可执行验收命令（PowerShell，仓库根目录）

```powershell
# 0) 确认是项目 .venv；先跑 status 看配置（不要打印 Key）
.venv\Scripts\python.exe src\main.py status

# 1) 单图探针：只发一次真实图片请求，隔离 Key/base_url/model/格式问题
.venv\Scripts\python.exe scripts\probe_llm.py data\synth\synth_ppe_missing_02.jpg

# 2) 7 次真实分析（5 张正例 + 2 张正常对照）；不要加 --mock
$out = "D:\XHHinfo\tmp\api_onboarding_canary"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$env:SAFETY_TOOL_LOG = Join-Path $out "tool_calls.jsonl"   # 避免污染仓库 reports/tool_calls.jsonl
$imgs = @(
  "data\synth\synth_flammable_near_heat_02.jpg",
  "data\synth\synth_ppe_missing_02.jpg",
  "data\synth\synth_reagent_management_02.jpg",
  "data\synth\synth_food_or_drink_04.jpg",
  "data\synth\synth_spill_or_obstruction_01.jpg",
  "data\synth\synth_confuse_04.jpg",
  "data\synth\synth_confuse_09.jpg"
)
foreach ($img in $imgs) {
  .venv\Scripts\python.exe src\main.py analyze --input $img --scenario chemistry_lab --out-dir $out
}

# 3) 查看报告文件名（每个 sample_id 一份 .json + .md；CLI 报告路径也在 stdout）
Get-ChildItem $out -Filter "*_report.json" | Select-Object Name,Length
```

- CLI 会为每个 `sample_id` 写 `<out>\<sample_id>_report.json` 与 `.md`（[src/pipeline.py:788-794](../../src/pipeline.py#L788-L794)）；`--out-dir` 不传时默认写项目 `reports/`（会污染工作区，建议传 `D:\XHHinfo\tmp\...`）。上面显式设 `SAFETY_TOOL_LOG`，否则默认写 `reports/tool_calls.jsonl`（[src/pipeline.py:76-81](../../src/pipeline.py#L76-L81)）。
- 也可以走 GUI 上传（每张单独一次分析）；但 Web 端报告落在 `reports/sessions/<timestamp>_<sample_id>/`，且注意 §1.2 的缓存，换配置后重启 `serve`。**不要**双击 `ui/index.html` 的离线演示，或勾选/传入任何 `mock` 参数。
- 逐份打开 JSON 检查 Gate A/B 字段：`mode`、`model_calls`、`analysis_errors`、`config.model`、`findings[].risk_type/status/severity/confidence/evidence`、`summary`、`traces`（哪一步失败/重试）。`analysis_errors` 非空时该份不能算成功，即使 `findings` 里碰巧有风险。

### 6.6 失败排查（按症状定位）

| 现象 | 最可能原因 | 怎么查/怎么修 |
| --- | --- | --- |
| `status` 显示 `mock`；GUI 顶部“模拟模式”；报告 `mode=mock`、findings `status=simulated` | 没有读到 Key（`.env` 位置/没重启/变量名为空）；`--mock` 或表单 `mock=true` 被误用；Key 来源被环境变量覆盖设定为空 | 检查项目根 `.env` 与 `SAFETY_LLM_API_KEY`；确保 `.env` 在仓库根而非 `src/`；重启终端/服务；`.env.example` 复制后没改名；清掉 shell 里旧的 `SAFETY_LLM_*`；确保分析时不带 `--mock`、表单不带 `mock=true`。**不要继续把 mock 结果当真实结果。** |
| 测试连接 401 / 分析 401 | Key 错、过期、复制了空格/引号；Kimi Code Key 填到 Moonshot 或反之；账号区域不对（国内/海外） | 重新从正确控制台复制；检查是否混用产品；清掉环境变量里的旧 Key；对 Kimi/Moonshot 用对应 base_url；`curl`/探针获取错误正文（不要贴 Key）。 |
| 403「当前网络环境不支持」/ 403 但不是 Key 错 | 校内网关/内网域名被系统代理转发到公网出口（`llm.py` 注释中的 `agi.tongji.edu.cn` 场景）；或服务商权限/订阅不足 | 关闭系统代理，或在 `.env` 设 `SAFETY_LLM_DIRECT_HOSTS=agi.tongji.edu.cn`（内网 host 自动使用不走代理的 opener，[src/llm.py:168-176](../../src/llm.py#L168-L176)）；确认服务商账号权限/订阅；Kimi Code 还需确认会员档位/额度。 |
| 测试连接 400，但 `probe_llm.py` 可能正常（尤其 Kimi Code） | 测试接口硬编码 `temperature=0`、`max_tokens=1`，而真实调用受 `SAFETY_LLM_TEMPERATURE`（Kimi Code=0.6）等控制 | 先看是不是 Kimi Code：在 `.env` 设 `SAFETY_LLM_TEMPERATURE=0.6`，用 `probe_llm.py` 验证真实调用；不要把测试连接失败直接当 Key 错；后续需改测试探针（见 §7）。 |
| 测试连接成功，`probe_llm.py` 失败 | 测试只测文本，不测图片/格式；模型不支持视觉、`image_format` 不匹配、输出非 JSON、超时等 | 用 `probe_llm.py` 的错误信息定位；依次试 `image_format` 的 `data_uri`/`base64`；确认模型 ID 是多模态模型（不是纯文本/编程模型）；看 400 正文。 |
| 400「图片格式不支持 / invalid image_url」等 | `data_uri` 与 `base64` 选错；该平台只接受公网 URL（本项目不支持 `url` 模式）；图片过大 | 切换 `SAFETY_LLM_IMAGE_FORMAT`（GUI 或 `.env`）后重启；若平台只接受 URL，当前版本不支持，需换平台或改客户端；压缩/换小图测试（代码不自动压缩图片）。 |
| 400 与 `response_format` 有关，或首轮后报“不可重试” | 模型不支持 `response_format: json_object`；代码只在首次 400 时去掉该字段重试一次；若 400 实际由 temperature/图片引起，降级也救不了 | 看 `analysis_errors` 的错误正文；先修 temperature/image_format；若确属 JSON mode 不支持，代码降级一次后应能过；仍不行需改客户端（本轮不改）。 |
| 400/参数错误（Kimi Code 等） | `temperature` 不是要求值；对 `k3.1-pro` 设了 `reasoning_effort=none`（仅思考）；`max_tokens` 太小 | Kimi Code `kimi-for-coding` 设 `SAFETY_LLM_TEMPERATURE=0.6`；`k3.1-pro` 不要关思考，改用 `kimi-for-coding` 或给足 `max_tokens`/超时；先查服务商文档与模型能力。 |
| `analysis_errors`：`无法从模型返回中解析 JSON` / 内容为空（`content=null`） | 输出被截断（`max_tokens` 不足，或思考模型把 token 用在 reasoning）；模型不守 JSON-only；返回非 JSON | 设 `SAFETY_LLM_MAX_TOKENS` 足够大（如 2048–4096，按模型）；必要时设 `SAFETY_LLM_REASONING_EFFORT`（非仅思考模型）；看错误串前 200 字；换更强/更守格式的视觉模型；这不是“场景安全”，该帧失败要计入失败。 |
| 429 / 限流 / 5xx / 请求超时 | 免费模型并发低、多张图/多次调用叠加；`SAFETY_LLM_TIMEOUT` 对慢模型太短（测试连接 15s 不等于分析 120s） | 代码已有退避重试 + Retry-After（最多约 9 次 429/5xx），仍失败就降低并发/分批、换时段；设 `SAFETY_LLM_TIMEOUT=180` 或更大；设 `SAFETY_LLM_RATE_LIMIT_RETRIES`；不要多人共用一个免费 Key；canary 仍失败就记录失败，不要改 `--mock` 绕过。 |
| 配置保存了，但分析仍用旧模型/旧 Key | Web 端 `PipelinePool` 缓存不含 LLM 配置；`.env` import 时才读取；环境变量优先 GUI | **重启 `serve`**；CLI 重开进程；检查 `.env` 及环境变量是否与 GUI 冲突；`GET /api/status` 只反映 Key 存在性，不能证明这次 pipeline 用的是谁。 |
| 本地模型 / `http://127.0.0.1:8888/v1` 保存时报“默认禁止 localhost/私网接口” | 服务端 URL 校验默认拦截私网/本地 | 启动 `serve` 前设 `SAFETY_ALLOW_PRIVATE_LLM=1`（仅确需本地模型时）；确认 Ollama/vLLM 提供的是 OpenAI Chat Completions 兼容 `/v1` 且多模态；本地小模型（如 3B）只适合初筛，canary 很可能不过，不要宣称已达标。 |
| 正例 canary 没报（或无 findings） | 可能是模型没识别到/没按 schema 给 fact；也可能已有 `analysis_errors`（看是否失败被当无风险）；或类别受限（R1/R2 未启用、规则排除条件命中）；正常场景本来也会空 | 先看 `analysis_errors`、`traces`、`config.risk_facts`（保留的结构化 facts）与 `rule_findings`；若 facts 缺失/错位，是模型/提示适配问题；若是规则排除，检查事实是否误填（如 `active=false`、`bounded=false`、`label_check_complete=false`）；不要直接改规则/标签去“让 canary 过”。 |
| 正常对照出现 confirmed 误报 | 模型把反光/断电板/无标签误报，或 facts 字段填错（如 reflection_only=false、active=true、label_check_complete=true） | 看 `findings[].evidence_chain` 和 `config.risk_facts` 定位是“模型事实错”还是“规则解释”；优先换模型/调提示词，不要用盲测集调参；记录为 Gate B 未过。 |
| 报告 `mode=api` 但 `findings` 全是 `simulated` 或报告标题是“模拟模式” | 报告 JSON 与 MD 混淆、或跑到了旧/mock 输出 | 以 JSON 的 `mode`、`findings[].status`、`analysis_errors` 与报告 ID/时间戳为准；重新用新 out-dir 跑；mock 报告永远不能作为真实结果。 |

**Mock 模式的准确认知**（[src/llm.py:289-443](../../src/llm.py#L289-L443)）：`MockLLM` 按**文件名关键词**（如 `ppe/no_goggle`、`reagent/bottle/label`、`flammable/heater`、`drink/cup/food`、`spill/obstacle`）返回固定演示结果；review 一律 `uncertain`，lab_inventory 为空，所有结果 `status=simulated`，报告头写“模拟模式（不可作为真实识别结论）”。它**没有读图理解**，在 `--mock`、缺 Key、或 `get_llm()` 构造失败时使用；不要拿文件名命中率或 mock 输出当模型能力/项目验收证据。GUI 离线双击 `ui/index.html` 展示的是内置示例，同样不是真实识别。

---

## 7. 文档与实现差异清单（建议后续修）

| # | 位置 | 现状 | 风险 | 建议 |
| --- | --- | --- | --- | --- |
| D1 | [.env.example:5,13,21](../../.env.example#L5) | 写“只填第 1 行即可”、“默认值即智谱”、列 `url` 格式 | 新用户按注释配会 401/404 或 400 | 改为“四个字段都要填”；删除 `url` 或明确不支持；默认值与 `llm.py` 对齐 |
| D2 | [README.md:144-146,239](../../README.md#L144-L146) 与 `docs/模型接入说明.md` | 单图 1~2 次调用、部分旧 provider 建议过期 | 预算/限流误判；旧平台可能不可用 | 以当前 combined 多轮调用与实测 `model_calls` 更新；标注“以控制台为准” |
| D3 | GUI “测试连接” | 只测文本（`Reply OK`，`max_tokens=1`，`temperature=0`），不测视觉/JSON/内容非空，不保存 | 假阳性/假阴性，误导新用户 | 至少改名为“测试文本连接”；加一个可选真实看图探针（或引导 `probe_llm.py`）；读取 `SAFETY_LLM_TEMPERATURE` 或按 provider 给参数；检查 content 非空；明确不保存 |
| D4 | UI 保存提示 vs [src/runtime.py](../../src/runtime.py) | 保存后提示“下次分析使用新配置”，但 Web 池缓存不含 LLM 配置，可能用到旧 pipeline | 换 Key/模型不生效，误以为 token 还在计费/旧模型仍被调用 | 保存后使 pool 失效/重启，或把 LLM 配置指纹纳入缓存键；提示用户重启；在报告里显式记录实际用的 model（已有 `config.model`）与配置来源 |
| D5 | `packaging_damage` / `container_bulging` | 注册表/策略/规则有，默认 combined prompt 无字段请求，测试集无正例 | 文档/UI/模型误以为支持 | 要么补 prompt/schema/验证测试，要么在支持矩阵中明确“已注册未启用/实验性” |
| D6 | `review.evidence_rules=[]` 与 pipeline 兜底 `("R1","R2")` | 当前实际关闭 R1/R2；旧注释/其他报告可能说开启；降级未回写 arbitration | 误以为有证据降级保护；审计链不完整 | 明确开关与配置默认；降级写回 arbitration；补契约测试（由 focused-review-audit / pipeline-role-audit 线跟进） |
| D7 | `SAFETY_FOCUSED_DS_REVIEW` 等环境开关 | 默认关闭，但开启后专项路径行为不同（focused_review 可追加 confirmed） | 新用户/验收口径漂移 | 默认保持关闭；专门报告与开关说明；接入指南只按默认开关验收 |
| D8 | `provider` 预设缺 Moonshot/Kimi | 用户以为选 `custom` 没影响，但实际需要自己填全 | 配错 base/model | 可加预设（需明确各自参数与可用模型），或至少在界面提示“预设只填地址/模型，协议不变” |
| D9 | `User-Agent: python-requests/2.34.2` | 假装成 python-requests 客户端 | 可能违反 Kimi Code 等第三方工具条款；不是真实调用方标识 | 改为本项目真实 User-Agent（如 `lab-safety-agent/<version>`），并在官方条款下确认接入场景；改前不要把 Kimi Code 当推荐路径 |
| D10 | 摄像头/私网 URL | 仅支持 public URL / private allowed via env | 本地模型或内网服务配置失败 | 在指南/README 明确 `SAFETY_ALLOW_PRIVATE_LLM=1`、`SAFETY_LLM_DIRECT_HOSTS` 与代理行为 |

---

## 8. 后续可接活清单（均未认领，独立成单；不碰 blind_v1、不改默认门控）

> 原则：先小步可验证，后改默认；每项都要有测试/证据留档；不要拿真实 Key 写进脚本或日志。以下为“可接活”，不代表已分配。

1. **P1 — 修复接入文档与代码不一致（D1/D2/D5/D8/D10）**
   - 交付：更新 `.env.example`、`README.md`、`docs/模型接入说明.md`、支持矩阵；明确四字段、两种 `image_format`、无 per-role、无 URL/Responses/Azure、packaging/container 未覆盖；不改业务逻辑。
   - 验收：文档里的每条命令能在 `.venv` 跑；与 `validate_llm_settings`/`validate_llm_base_url` 一致；不把旧 1~2 次调用/`url` 写法留在必读路径。
2. **P1 — 修复“保存后下次分析仍用旧 LLM 配置”（D4）**
   - 范围：`src/runtime.py` 缓存 key 加 LLM 配置指纹，或在 `POST /api/settings` 后使 pool 失效，或 UI 提示重启；补 `tests/test_server_api.py` / runtime 回归。
   - 验收：先跑旧模型，保存新 base/model/key 后下一次分析报告 `config.model` 切到新值；并发/不同 ablation 不串；策略切换仍生效。
3. **P1 — 让“连接测试”不再产生假阳性/假阴性（D3）**
   - 可选拆分：文本连通 vs 真实视觉探针；探针用同一 `_post` 逻辑（读 `SAFETY_LLM_TEMPERATURE`、图片/JSON 检查），或明确提示“只测文本”；不允许回显 Key；补单测（含 Kimi Code 式 400、choices 空 content 案例）。
   - 验收：测试通过时至少证明一次真实图片+可解析 JSON；文本模式命中 401/400/空内容有正确提示；测试不保存配置。
4. **P2 — 用真实用户自有 Key 做非智谱 E2E（Moonshot/Kimi Code 各一轮，单独授权，不写入仓库）**
   - 当前状态：Kimi Code 仅直连脚本验证；Moonshot 未验证；本轮未用真实 Key 跑 canary。需要用户同意/提供 Key，或由 lead 另行授权；跑完只留脱敏 manifest（model/host/mode/calls/status/errors），不留 Key/原始响应敏感信息。
   - 重点验证：`SAFETY_LLM_TEMPERATURE=0.6` 下 Kimi Code 走 `probe_llm.py`/canary；Moonshot 的视觉模型名与 `data_uri`；测试连接是否假阴性；`pipeline` 轮次耗时/费用。
5. **P2 — User-Agent 合规与 Kimi Code 支持边界（D9）**
   - 先确认 Kimi Code 官方条款是否允许本项目作为第三方工具接入；把 UA 改为真实身份；评估是否值得在 GUI 增加 Kimi Code/Moonshot 预设；在文档中给出“支持/实验/不支持”三档，避免把 Moonshot Key 和 Kimi Code Key 混用。
   - 交付：短评审 + 必要的 UA 小改（若获准）+ 单测/回归。不得在未验证前宣称 Kimi Code 可用。
6. **P2 — 固化 canary 脚本与证据模板（§6）**
   - 交付：`scripts/` 下一个 canary 运行/校验脚本（显式拒绝 `--mock`，校验 Gate A/B，输出脱敏 manifest；只写临时目录或 `reports/fusion/` 新证据目录）；配套 1 页 README。不要自动联网执行真 Key；默认 dry-run 或需显式参数。
   - 验收：对 mock 报告判 FAIL；对构造的 Gate A/B 样例判 PASS/FAIL；真实跑时动态读取报告，不硬编码 canary 结果。
7. **P2 — 角色模型注册表/Provider 独立性设计（与 `orchestration_model_design.md` 对齐）**
   - 仅设计/默认关闭：role→profile（perception/review/orchestrator 等），独立 base_url/key，预算/超时/fallback，审计字段；不改变默认；另加“同 provider/同族不算独立证据”校验。不要在没有测量前把 review LLM 设为默认。
   - 验收：默认策略行为不变；单测证明权限（review 只能下调/驳回）、预算/超时、fallback、rollback；与 orchestration/focused-review 审计结论一致。
8. **P2 — 第二复核模型定向触发的 dev 影子 A/B（与 orchestration 线协同）**
   - 仅在 dev/非盲测数据上影子评估：异族/provider 独立第二模型，只对未决/高风险遮挡/跨帧冲突/无规则覆盖触发；指标：增量召回、ΔFPR、`upgrade_blocked`、成本/延迟、审计覆盖率；默认 off；不碰 blind_v1/不重跑 blind_v1。
   - 需要先完成第 7 项和 focused_review/evidence_rules 审计修复，避免绕过仲裁。
9. **P3 — `packaging_damage`/`container_bulging` 的“已注册未启用”处理（D5）**
   - 两条路：A) 在 schema/prompt/补漏/专项里增加 `package_check`/`container_check` 事实采集，补规则测试与 canary；B) 明确标为实验性、默认不催报，不在支持矩阵里列出。无论哪条，先不要把它们计为“已支持 7 类”。
10. **P3 — GUI/环境配置可视化小改**
    - 显示生效 `base_url/model/image_format/key_source`；当存在 env Key 且表单输入了不同 Key 时给强提示；测试连接结果旁显示“仅文本/未验证视觉”；保存后提示“重启服务或等待池刷新”；移动端核对不溢出（可与 gui 线协同，避免重复）。
11. **P3 — 文档入口：把本指南链接到 README/模型接入说明**
    - 由 lead 决定是否把 §4 的项目简报抽成 `docs/` 的独立模板（如 `docs/模型接入简报.md`），避免新用户只看到旧 README/长 repo；保留本报告的实测数字和限制说明。

**依赖建议**：第 1/4 项可并行先做；第 2/3 项小改代码需单独测试；第 4 项依赖用户 Key/授权；第 7/8 项依赖 orchestration/focused-review 审计定论；任何项都**不要**在 `blind_v1` 上验证或调参。

---

## 9. 复核证据与限制

**本轮实际做的**：
- 只读审阅 `ui/index.html`（设置面板、预设、保存/测试/状态渲染）、`app/server.py`（settings/test/status、base_url 校验、pipeline 调用）、`src/llm.py`（配置、优先级、校验、请求、重试、图片格式、fallback）、`src/agents.py`（combined prompt、专项补漏、规则复核/仲裁）、`src/risk_rules.py`（规则卡与阈值）、`src/pipeline.py`（失败记账、证据规则开关、报告落盘）、`src/runtime.py`（PipelinePool 缓存键）、`configs/strategy_current.json`、`tests/test_gui.py` 等。
- 运行 `.venv\Scripts\python.exe -m pytest tests/test_gui.py tests/test_env_config.py tests/test_llm_retry.py -q`：**28 passed**（0.66s）；未运行真实网络、真实模型 API、blind_v1 或 canary。另有 `api-settings-smoke` 线独立做设置探针，见其报告（若已落盘）。
- 只读检查本机当前生效配置（未打印 Key 值）：`has_api_key=True`、智谱 base/model、`base64`、env 来源、`mode=api`。
- 外部文档（2026-12-18 抓取）：[Kimi Code 概览](https://www.kimi.com/code/docs/)、[Kimi API 常见问题](https://www.kimi.com/help/kimi-api/api-troubleshooting)、[Kimi 开放平台模型列表](https://platform.kimi.com/docs/models)、[Kimi 视觉模型指南](https://platform.kimi.com/docs/guide/use-kimi-vision-model)；Moonshot 视觉模型示例参考 Kimi 生态资料（`kimi-k2.5` 多模态模型卡/Provider 目录），**未用本项目验证**。

**本报告未证明/不能宣称的**：
- 未证明任何非智谱 provider 在本项目 GUI/流水线端到端可用；Kimi Code 的 105/105 是仓库直连仲裁脚本的历史证据，不是本 GUI 的验收结果。
- 未执行 5 张 canary，故不能报告 canary 通过/失败；§6 是验收方案与判定标准，不是实测结果。
- 未证明 `image_format=base64` 在智谱之外的平台可用；未证明任意“OpenAI 兼容”网关都接受图片字段/JSON mode；只列出代码支持范围与已验证事实。
- 未证明 `packaging_damage`/`container_bulging` 默认可用；未证明 R1/R2 当前生效；未证明 `focused_review`/`SAFETY_RECHECK` 等可选路径已验收。
- 旁证：`reports/fusion/orchestration_model_design.md`（三 Agent 分工/模型选择审计）、`reports/real_ehs_blind_v2_adjudication/kimi_third_pass_summary.md`（Kimi Code 直连看图 105/105）；这两份是其他线的产物，本报告仅引用其事实，未复跑其数据。
