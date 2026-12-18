# LabScope GUI 可用性验收（1218noon）

- 验收时间：2026-12-18 23:35–23:50（Asia/Shanghai）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`
- 起始 HEAD：`b3c9c2c`；测试期间仓库 HEAD 前进到 `466a2cf`（仅 storage adapter 提交）。`git diff b3c9c2c..466a2cf -- ui/index.html app/server.py src/llm.py tests/test_gui.py scripts/labscope_*.mjs scripts/gui_mobile_smoke.mjs` 为空，本报告所测 GUI/设置代码未变。
- 纪律：未改任何源码/测试/真实配置；未调用任何外部模型 API；未触碰 blind_v1。所有 API 探针均在临时项目根目录运行；连接测试只打本机回环 stub。未启动监听服务（按 lead 要求），因此**没有做“浏览器 → 真实 HTTP 后端”的端到端上传/保存**，只做了现有 CDP 脚本（`file://`）+ Flask 测试客户端/临时根探针，边界见文末。

## 0. 结论（先看）

1. **模型设置页有 1 个功能性 blocker（限定于“GUI 可配置模型”这项能力）**：当前检出目录带 `.env`，其中 `SAFETY_LLM_API_KEY` 非空且同时设置 `BASE_URL / MODEL / IMAGE_FORMAT`；`src/llm.py:220` 在 import 时加载 `.env`，`load_llm_settings`（`src/llm.py:78-82`）让环境变量覆盖全部四项。结果：在设置页填新的 OpenAI 兼容 `base_url / model / API key` 并点「保存设置」，接口返回 200、配置文件也写入了，但**下一次分析实际仍用 `.env` 里的智谱 GLM 配置**；界面同时提示「设置已保存。下次分析使用新配置」（`ui/index.html:1274`），属误导。探针实测生效值保存前后完全不变（`gui_usability_settings_probe.json` 的 `A_*`）。
2. **上传/拖放/错误提示/事件详情聚焦/390px**：在现有三个脚本 + 我补跑的 390px 探针覆盖范围内**未发现 blocker**，行为均 PASS；但现有行为冒烟是在页面里直接调 `setFile()` / 合成 `DragEvent` / stub 掉 `api`，不是真实网络上传，也不是原生文件选择器。真实 HTTP 上传与浏览器端保存/测试连接这次未由我端到端覆盖。
3. **模型设置页功能缺口（按任务要求必须点出）**：
   - **没有 Kimi Code preset**：预设下拉只有 `OpenAI`、`智谱 GLM`、`自定义 OpenAI 兼容接口` 三个（`ui/index.html:804-808`，`1873-1882`）。
   - **没有“按角色分别选模型”**：设置页和配置 schema 只有一套 `base_url / model / api_key / image_format`，所有角色共用；无法给感知、复核、仲裁等分别配模型/端点/Key。
   - **连接测试只测文本 chat，不测视觉/图片格式**：`/api/settings/test` 只发 `messages:[{role:user,content:"Reply OK"}]`, `max_tokens:1`，不发送图片、不验证 `data_uri/base64`；纯文本模型也能测通，真实图像分析时才失败。
4. **是否推荐现在交付**：**若本次验收包含“用户能在 GUI 里配置 OpenAI 兼容 base_url/model/API key（以及 Kimi Code / 角色分模型）”，不建议现在交付**——设置页在默认 `.env` 启动下保存无效，且缺两项被点名的能力。**若交付范围明确收窄为“模型仍由 `.env` 固定，GUI 只负责上传/看风险/事件复核”**，那么在被测路径上未发现 blocker，可作为已知限制交付（应把设置页改为只读或显式提示环境变量锁定，避免用户以为改成功了）。

## 1. 要求的实跑命令与结果

均无命令失败，无需贴错误堆栈。

| # | 命令（项目 venv / bundled node） | 结果 | 关键输出 |
| --- | --- | --- | --- |
| 1 | `.venv\Scripts\python.exe -m pytest tests/test_gui.py -q` | **exit 0** | `14 passed in 0.30s` |
| 2 | `bundled-node.exe scripts/labscope_behavior_smoke.mjs` | **exit 0** | 全部通过；`viewport={iw:390, sw:390}`、`validAccepted=true`、`invalidKeepsPrior=true`、`invalidVisible=true`、`activePanelFocusable=true`、`dropExactlyOnce=true`、`previewDropCalls=["preview-drop.png"]`、`fileBarDropCalls=["preview-drop.png","filebar-drop.png"]`、`detailFocused=true`、`afterOpen.selected="evt-smoke"`、`openerFocusRestored=true`、`shelfAuditShown=true`、`normalFindingHasNoShelfAudit=true` |
| 3 | `bundled-node.exe scripts/labscope_video_smoke.mjs` | **exit 0** | `passed=true`；`directSetFile/videoDrop/reset/pngAfterReset` 四项全 `passed=true`；拖放 `defaultPrevented=true`、调用 1 次；重置后 `dropzone tabIndex=0`、`dropzoneFocused=true`、`fileBarHidden=true`；再选 PNG 预览为 `<img>`；全程 `calls.length=3` |
| 4（加跑） | `bundled-node.exe scripts/gui_mobile_smoke.mjs` | **exit 0** | `{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":["DIV.:359>253","SPAN.visually-hidden:70>1"]}` |

细节与产物：

- 测试/脚本输出日志：`reports/fusion/gui_usability_pytest.log`、`gui_usability_behavior_stdout.log`、`gui_usability_video_stdout.log`、`gui_usability_mobile_stdout.log`。
- 跑脚本会刷新既有产物 `reports/fusion/labscope_behavior_smoke.json`、`reports/fusion/labscope_video_smoke.json`、`reports/fusion/labscope_video_smoke.md`（脚本自带写入）。
- **测试证据质量瑕疵（非产品 bug）**：`labscope_video_smoke.mjs:40` 把 `branch:'1218noon'`、`head:'e423f21…'` 写死；实际 HEAD 是 `b3c9c2c`（现 `466a2cf`）。其输出 `crossConfirmation.status='pending'` 也是脚本常量（`:98`）。该脚本的“双方确认”表只是模板，不能当作独立复核证据。`tests/test_gui.py` 大部分是 HTML 字符串匹配，不执行 JS；三项冒烟的浏览器证据强于 pytest，但仍未覆盖真实后端/真实 HTTP。

## 2. 真实上传/拖放/错误提示/事件详情聚焦/手机 390px

### 2.1 已实测通过的点（现有 CDP 脚本）

- **有效文件选择**：`setFile` 接受 PNG，预览、文件名、`state.file` 就绪（`validAccepted=true`）。
- **非法类型拒收 + 保留现场**：先选 `lab-photo.png` 再选 `bad.heic`，`state.file` 仍是前者、`state.report` 保留，结果页 Banner 出现「文件类型不支持」（`invalidVisible=true`）。这是 `4f4534f` 的预期行为，在 390px 下可见。
- **拖放只触发一次**：在 `#preview` 内子元素与 `#fileBar` 上各投一次 `DragEvent('drop')`，`setFile` 分别只被调用 1 次，总计 2 次，最终文件为 `filebar-drop.png`（`dropExactlyOnce=true`）。stage 是唯一 drop handler，dropzone 保持挂载，预览/文件条不会阻断拖放。
- **视频链路**：直接 `setFile(mp4)` → `<video>` 预览；合成视频 drop → 1 次、`defaultPrevented=true`；`resetFileSelection()` 清空 file/preview/input/fileBar，焦点回 dropzone；再选 PNG 正常。通过。
- **错误提示可直达结果页**：`showResultError` 会 `selectTab(tab-result)` + 滚动到结果，错误写 `role="alert"` 的 `#resultBanner`；`api()` 对连接失败与 413 有中文文案；`runAnalysis` 在离线/有效/无文件/无效观测时间/无效传感器 JSON 前都有分支。源码核对 + 既有冒烟环境通过；真实 fetch 失败/413 本次未在 live 环境重放。
- **事件详情聚焦/归还**：`openEvent()` 先 `closeEventDetail(false)`，再在详情渲染后 `eventDetail.focus({preventScroll:true})` + `scrollIntoView`；关闭时优先把焦点还给仍在 DOM 的 opener，否则按 `data-event-open` 重新找到同一按钮。冒烟：`detailFocused=true`，`afterOpen={activeId:'eventDetail', selected:'evt-smoke', display:'block'}`，`openerFocusRestored=true`。**注意**：冒烟里 `api` 被替换为只返回 `{event}`，`afterOpen.summary` 停在「正在读取事件库…」，所以只证明焦点/开关/状态，不证明真实事件列表→详情→提交复核渲染。代码上 `/api/events` 返回 `{events,count,queue_count}`、详情返回 `{event}`，与前端读取一致；`loadEvents` 刷新时保留已打开详情并提示「当前事件已不在当前筛选结果中，仍为你保留详情」（`ui/index.html:1444-1448`）。
- **390px 手机**：`gui_mobile_smoke` + 我的 `gui_usability_mobile_probe.mjs` 逐一切换 9 个页签：每个页签 `documentElement.scrollWidth=scrollWidth(body)=390`、`over=[]`，无页面级横向溢出。`inner` 里两处：`SPAN.visually-hidden:70>1` 是读屏隐藏文本，正常；`DIV.:359>253` 是 `.page-head` 内的标题/副标题容器，来自 `@media (max-width:760px)` 的 `#pageSub{margin-right:-106px}`（`ui/index.html:343`），只是文字溢出自身盒模型，页面无横向滚动；390px 截图里配置页「配置视觉模型接口，查看当前运行环境。」在返回按钮下方，无重叠。判定：非阻塞小瑕疵。
- **390px 设置页控件**（离线 `file://` 下按钮禁用，但布局可量）：7 个控件全部可见，宽 330px（left 30 / right 360），未溢出；`API Key` 是 `type=password`、`autocomplete=new-password`；预设下拉选项实测为 `openai / zhipu / custom`。截图：`reports/fusion/gui_usability_result_390.png`、`gui_usability_settings_390.png`。

### 2.2 这次没覆盖到的

- 没有运行中的 LabScope 服务（`127.0.0.1:8000` 无监听、无相关 python 进程），按指示未启动；现有 CDP 脚本均加载 `file://`，`fetch('/api/status')` 失败 → `state.live=false`（离线演示模式），`保存设置/测试连接` 按钮 `disabled=true`。
- 因此以下未由我端到端实测：浏览器 `input[type=file]` 原生选择 → `multipart POST /api/analyze` → 渲染真实报告；真实 HTTP 413；浏览器内设置保存/测试连接/事件复核提交。API 级我实测的是设置/连接测试（下一节）；上传/复核 API 可由其他 teammate 的 `tests/test_server_api.py` 证据补位。

## 3. 模型设置页审查（重点）

### 3.1 页面实际有什么

- 控件（`ui/index.html:800-826`）：`服务商预设`（OpenAI / 智谱 GLM / 自定义 OpenAI 兼容）、`接口地址（base_url）`、`模型名称`、`API Key`（password，留空保留）、`图片传参格式`（`data_uri`/`base64`）、`保存设置`、`测试连接`、`运行环境` 三行只读信息（模式/接口地址/模型）。
- 预设只填表（`ui/index.html:1873-1882`）：`openai → https://api.openai.com/v1 + gpt-4o-mini + data_uri`；`zhipu → https://open.bigmodel.cn/api/paas/v4 + glm-4v-flash + base64`；选 `custom` 不清空现有值，由用户自己覆写。
- 保存：`POST /api/settings` → `validate_llm_settings` + `validate_llm_base_url` → 写 `configs/llm_config.json`（`app/server.py:256-281`，`src/llm.py:43-64`）。`.env` 以外的配置只存在项目本机 `configs/llm_config.json`（gitignore）。
- 读取：`GET /api/settings` 返回 `public_llm_settings`：`api_key: "********"` 或 `""`、`has_api_key`、`key_source`（env/config）；前端回填 base_url/model/image_format，Key 输入框永远清空、只改 placeholder（`ui/index.html:1243-1251`）。
- 测试连接：`POST /api/settings/test`，不落盘；用表单当前值 + 已存 Key（留空时）发 `POST {base_url}/chat/completions`，超时 15s（`app/server.py:283-319`）。
- 运行环境面板：`/api/status` → `describe_backend` 只看 `has_key` 决定 `mode=api|mock`（`src/llm.py:619-629`）；**Key 非空即显示「模型 API」**，不对可达性/模型可用性负责。

### 3.2 探针 A：当前仓库默认启动条件（`.env` 已加载）——blocker 证据

仓库 `.env` 存在且 `SAFETY_LLM_API_KEY` 非空（只检查了布尔/键名，未打印值），并设置：

- `SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4`
- `SAFETY_LLM_MODEL=glm-4v-flash`
- `SAFETY_LLM_IMAGE_FORMAT=base64`

`src/llm.py:220` 在 import 时执行 `load_env_file()`，所以 `start_gui.bat → src/main.py serve → app/server.py → llm` 的真实启动会把这些灌进 `os.environ`。`load_llm_settings`（`src/llm.py:67-83`）对 `base_url/model/image_format/api_key` 四项都用环境变量覆盖已保存配置。

在临时项目根、保持上述 env 的条件下调用 `create_app(tmp).test_client()`（完整 service 逻辑，未起网络服务、未发出任何模型请求）：

| 步骤 | 实测结果 |
| --- | --- |
| `GET /api/settings`（初始） | `base_url=...bigmodel...`、`model=glm-4v-flash`、`image_format=base64`、`has_api_key=true`、`key_source=env`、`api_key=********` |
| `POST /api/settings` 提交 `custom` + `https://api.moonshot.cn/v1` + `kimi-latest` + 新 `api_key` + `data_uri` | HTTP **200**；响应 settings 仍是 `base_url=...bigmodel...`、`model=glm-4v-flash`、`image_format=base64`、`key_source=env`、`api_key=********`；响应不含新 Key 也不含环境 Key |
| 临时根 `configs/llm_config.json` | 确实写入了 `moonshot / kimi-latest / data_uri`，`api_key` 非空（字段名/布尔检查） |
| `load_llm_settings(tmp)` 保存后 | **仍是 `bigmodel / glm-4v-flash / base64`，`key_source=env`**；`base_url`、`model` 相对保存前均未变化 |
| 界面侧表现 | `saveSettings` 先 `renderSettings(data.settings)`（输入框会弹回环境变量值），随后无条件写「设置已保存。下次分析使用新配置；若 Key 来自环境变量，环境变量仍优先。」（`ui/index.html:1273-1276`）——只提醒了 Key，但 base_url/model/image_format 同样不会生效 |
| 换 base_url 且 Key 留空点测试连接 | 400「更换接口地址时必须重新输入 API Key」（在联网前被挡）——即使界面显示「已配置 Key」，改端点时仍不能沿用环境 Key，必须重填 |

**影响**：用户按页面指引填 Kimi/OpenAI 兼容端点、模型和 Key，看到绿灯「设置已保存」却发现运行环境/模型还是 GLM，下一次分析也仍走旧配置。这是“模型设置页真能填 OpenAI 兼容 base_url/model/API key”这条验收目标的实际 blocker。  
**触发条件**：仅当 `.env` 中这些变量存在。干净环境（探针 B）下保存有效；仓库当前 `.env` 已存在并会进入正常启动路径，因此默认检出即触发。

**修复建议（任选，未改代码）**：
- 保存前检测 env 已锁定的字段：只读展示并明确「由 .env 管理，GUI 修改不生效」，禁用保存/测试，给出修改 `.env` 的指引；或
- 明确 GUI 优先：保存时持久化到 `llm_config.json` 并在后续加载中优先（Key 保留环境优先则可只锁定 Key，但 base_url/model/image_format 应让 GUI 覆盖），同时修正文案；或
- 发布包不携带 `.env`，并让启动流程不自动加载它；但这会牺牲仓库现有的开箱即用 GLM 配置。
- 无论哪种，点「测试连接」/「保存设置」后应展示“实际生效的 base_url/model/key 来源”，而不是只显示表单回填。

### 3.3 探针 B：清空 `SAFETY_LLM_*` 后——GUI 配置链路本身可用

同一临时根、删除四项环境变量后：

- 初始 `GET /api/settings`：`base_url=https://api.openai.com/v1`、`model=gpt-4o-mini`、`image_format=data_uri`、`has_api_key=false`、`key_source=config`。
- `POST /api/settings` 提交 `https://api.moonshot.cn/v1 / kimi-latest / 新Key / data_uri` → **200**；响应里 `api_key="********"`、`has_api_key=true`、`key_source=config`、`base_url/model` 为新值；响应与 GET 均不含明文 Key。
- 随后只改 `model=kimi-k2`、Key 留空 → **200**，`has_api_key=true`，配置文件里的 Key 仍等于原测试 Key（保留成功）。
- 同 base_url 下只改 model 有效；**更换 base_url 且 Key 留空 → 400「更换接口地址时必须重新输入 API Key」，且旧 Key 未被清掉**（安全设计，合理但需告知用户）。
- 非法输入均 400 且有中文原因：`file:///etc/passwd`、`http://127.0.0.1:9/v1`（提示设 `SAFETY_ALLOW_PRIVATE_LLM=1`）、空 model、`image_format=url`、JSON 数组体。
- 结论：**脱敏、保留 Key、校验都是通过的**；问题只在 env 优先级与文案/可编辑性的冲突。

### 3.4 连接测试：真实 HTTP 路径（仅本机回环 stub）

在探针 B 的基础设 `SAFETY_ALLOW_PRIVATE_LLM=1`，起一个仅监听 `127.0.0.1` 临时端口的 stub（不访问外网），以 `base_url=http://127.0.0.1:<port>/v1` 调用 `POST /api/settings/test`：

- 正确 Key：**200**，返回 `连接成功：probe-vision`；stub 实际收到 `POST /v1/chat/completions`，`Authorization: Bearer <输入的 Key>` 正确；响应不含 Key。
- 错误 Key：stub 返回 401 → **400**，`连接失败（HTTP 401），请检查地址、模型和 Key`；响应不含任何 Key。
- 清空环境后不填 Key → 400（表单校验）；全新无 Key 的临时根 → 400。
- 说明：默认 `validate_llm_base_url` 禁止 localhost/私网/`.local`，上面只是用 env 允许后的同机回环测试真实 urllib 路径；**没有向任何真实模型服务发请求**。

**连接测试的局限（功能缺口）**：
1. 只发纯文本 `"Reply OK"`、`max_tokens:1`，不发送图片；不验证该模型是否支持视觉、是否接受当前 `image_format`（`data_uri` 带前缀 vs `base64` 裸数据）。所以“连接测试通过”≠“LabScope 图像分析可用”；纯文本模型或拒绝 `max_tokens=1` 的模型会误报通过/失败。
2. 只测 `/chat/completions`，不列模型、不测延迟；所有 HTTP 错误都压成同一提示（401/403/404/429/5xx 不分），用户难以判断是 Key 错、地址错还是模型名错。
3. 测试用的是**未保存的表单值**，成功后不落盘；用户容易以为已保存，还需再点「保存设置」。成功提示 `连接成功：<model>` 也不说明“未保存”。

### 3.5 Key 脱敏与存放

- **脱敏通过**：`GET /api/settings`、保存响应、测试成功/失败响应、保存后的再次读取均未出现明文 Key；错误信息若含 Key 会替换为 `********`（`app/server.py:314-318`）；前端 Key 输入框永远是空值，DOM 不写入真实 Key。源码仅存于服务端 `configs/llm_config.json`。
- **存放局限**：Key 以明文写本地 JSON（`app/server.py:272-277`，尽力 `chmod 0600`，Windows 上基本无效）；没有 OS 凭据管理器/加密。UI 写「API Key 仅保存在本机」属实，但不是密钥库；对本地教学原型可接受，若交付给多用户机器应列风险。
- **保留逻辑通过**：空 Key / `"********"` 均表示保留原 Key；清空 Key 的 UI 入口不存在（只能替换或手改文件）。若用户想切回模拟模式，页面没有“清除 Key”。

### 3.6 缺口清单（与任务点名项对照）

| 需求 | 现状 | 判定 |
| --- | --- | --- |
| 填 OpenAI 兼容 `base_url` / `model` / `API key` | 控件齐全；干净环境可保存；**默认 `.env` 启动下保存不生效且提示已保存** | 功能在，但默认路径 **blocker** |
| 服务商预设 | OpenAI、智谱 GLM、自定义；**无 Kimi Code / Moonshot / Kimi preset**；无 Anthropic 协议或 coding-plan 端点预设 | **缺**（任务点名项） |
| 连接测试 | 可用；只测文本 chat；不测视觉/图片格式；错误诊断粗；测试不保存 | 部分满足，有误判风险 |
| Key 脱敏 | GET/保存/测试/错误均脱敏，表单空值，密码框 | 通过；明文落盘是风险 |
| 角色分别选模型 | 页面上只有一套 `base_url/model/key/image_format`；`/api/settings` 无角色字段；无法为感知/复核/仲裁/统筹角色分别选模型或端点 | **缺**（任务点名项）；需要配置 schema + UI + 调用链改造 |
| 清除/停用 Key、切回 mock | 无清除按钮；保存空 Key 只保留 | 缺（低） |
| 状态真实可信 | `mode=api` 只由 `has_api_key` 决定；未验证可达/可视觉，保存错误地址也显示「真实模型 API」 | 中低 |
| 文案准确 | 「设置已保存。下次分析使用新配置」与 env 覆盖事实冲突 | **中/阻塞于设置页验收** |

## 4. 问题分级与是否 blocker

| # | 级别 | 问题 | 证据 | 是否 blocker |
| --- | --- | --- | --- | --- |
| 1 | **高（设置页 blocker）** | `.env` 覆盖全部四项 + UI 仍可编辑并提示保存生效 → GUI 保存无效/误导 | 探针 A；`src/llm.py:220,78-82`；`ui/index.html:1274`；当前 `.env` | **是**（针对模型设置页验收；不影响固定 `.env` 场景下上传/复核） |
| 2 | 中（缺功能） | 无 Kimi Code preset；无按角色分模型 | 下拉仅 3 项；设置 schema 单套 | 若属交付验收项 → **是（功能缺失）**；否则记为后续 |
| 3 | 中 | 连接测试不测视觉/图片格式、不保存、错误诊断粗 | `app/server.py:297-319`；回环 stub 实测 | 否（但会让用户误以为配置可用） |
| 4 | 中低 | `mode=api` 仅由 Key 存在决定，未验证可达性 | `src/llm.py:619-629`；保存无效断言 | 否 |
| 5 | 低 | Key 明文落盘（Windows chmod 基本无效）、无清除 Key 入口 | `app/server.py:272-277`；页面只有保存/测试 | 否（本地原型可接受） |
| 6 | 低 | 390px 下 `.page-head` 文本容器 scrollWidth>clientWidth（负 margin），无页面溢出、截图无重叠 | `ui/index.html:343`；mobile probe/截图 | 否 |
| 7 | 低（测试证据） | `labscope_video_smoke.mjs` 写死旧 HEAD `e423f21` 与 `crossConfirmation=pending`；冒烟 stub `api`/`setFile`，tests 多为字符串匹配 | 脚本输出；源码 | 否（但不应把模板当独立复核） |

## 5. 交付建议

- **不建议按“模型设置页已可配置”交付**。最小可交付修法：让 GUI 设置的 `base_url/model/image_format/key` 真正成为下一次分析生效配置，或明确把 env 锁定的字段设为只读并删掉「下次分析使用新配置」文案；同时补上“连接成功≠视觉可用”的说明。若 Kimi Code preset 和角色分模型列为本轮验收项，则这两项也必须在交付前补，或由 lead 明确勾掉范围。
- 上传/拖放/错误提示/事件聚焦/390px 在本次 CDP 证据范围内无 blocker；可作为“固定环境模型”的演示交付。真实 live 服务的浏览器端到端上传/复核/设置交互，建议用另外两路（`gui-screenshot-cdp` / `api-settings-smoke`）或一次临时启动的 live 冒烟补齐后，再给最终交付结论。

## 6. 可接活清单 / 交接

**我已完成（可直接接走）**

- 实跑 `tests/test_gui.py`（14 passed）、`scripts/labscope_behavior_smoke.mjs`（PASS）、`scripts/labscope_video_smoke.mjs`（PASS）、`scripts/gui_mobile_smoke.mjs`（390 无页面溢出）。
- 模型设置链路实测（临时根 + 回环 stub）：发现并复现 **`.env` 覆盖导致 GUI 保存无效** blocker；验证干净环境下保存/脱敏/保留 Key/负例、连接测试真实 urllib 路径、Key 不泄漏。
- 390px 九页签检查、设置页控件几何、两张 390px 截图；识别 `DIV 359>253` 来源为 `#pageSub` 负 margin，非阻塞。
- 本报告与探针产物。

**产物**

- `reports/fusion/gui_usability_review.md`（本文件）
- `reports/fusion/gui_usability_settings_probe.json`、`gui_usability_probe.py`（A/B/C 三组；密钥仅假值，未输出真实 Key）
- `reports/fusion/gui_usability_mobile_probe.json`、`gui_usability_mobile_probe.mjs`、`gui_usability_mobile_shot.mjs`
- `reports/fusion/gui_usability_settings_390.png`、`gui_usability_result_390.png`
- 日志：`gui_usability_pytest.log`、`gui_usability_behavior_stdout.log`、`gui_usability_video_stdout.log`、`gui_usability_mobile_stdout.log`
- 被脚本按设计刷新的既有产物：`labscope_behavior_smoke.json`、`labscope_video_smoke.json`、`labscope_video_smoke.md`

**留给 lead / 其他路接**（我未做，避免与你新派的 `gui-screenshot-cdp`、`api-settings-smoke` 重复）

1. live 服务下的浏览器 E2E：真实文件选择/拖放 → `/api/analyze`（mock 模式即可，勿走真实模型 Key）→ 报告/事件入库 → 事件复核提交；以及浏览器里保存/测试设置的实际表现。
2. 若要把本报告 blocker 变修复项：需另开代码任务（本次按“不改源码”只给修复建议）：env 锁定字段只读化或 GUI 优先策略 + 文案修正；Kimi Code preset；per-role 模型配置 schema/UI/调用链；视觉感知连接测试。
3. 测试证据卫生：修 `labscope_video_smoke.mjs` 写死 HEAD/`crossConfirmation` 模板，或至少在报告中不再引用旧 HEAD 作为当前证据。

## 7. 复现命令

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests/test_gui.py -q
$node='C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
& $node scripts/labscope_behavior_smoke.mjs
& $node scripts/labscope_video_smoke.mjs
& $node scripts/gui_mobile_smoke.mjs
.\.venv\Scripts\python.exe reports\fusion\gui_usability_probe.py   # 仅临时根 + 127.0.0.1 stub，无外部请求
& $node reports\fusion\gui_usability_mobile_probe.mjs
& $node reports\fusion\gui_usability_mobile_shot.mjs
```

探针输出中的中文在 PowerShell 控制台可能因编码显示为乱码，`gui_usability_settings_probe.json` 文件本身为 UTF-8 正常文本。
