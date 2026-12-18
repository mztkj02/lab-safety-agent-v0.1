# 用户自定义 OpenAI 兼容 API 设置小冒烟（api-settings-smoke）

- 分支 / 基线：`1218noon`，commit `466a2cff177bee53aa04c28a49a9776fb050ccef`。
- 证据口径：本次探针在 **该 commit 的 `git archive` 只读快照**上运行（快照不含未跟踪的 `.env`）；测试在 lead 开始改码前运行，当时 `app/server.py`、`src/llm.py`、`ui/index.html`、两个测试文件的 blob hash 均与 `466a2cf` 一致。
- 写作期间 lead 的 `settings_override_fix` 已落盘为后续提交 **`8aaca00`（“Add explicit model settings override and Kimi Code preset”，父提交 `466a2cf`）**，涉及 `src/llm.py`、`app/server.py`、`ui/index.html`、两个测试文件等，新增 `override_env`、Kimi Code preset、生效提示等。**本次测试、探针与全部证据只针对 `466a2cf` 基线；`8aaca00` 的实现与行为未纳入本报告，也不预判它是否修复下列缺口，需按第 6 节第 1 项独立复测。**
- 未修改源码、未改真实配置、未打印或比对真实 Key、未发任何真实模型/网络请求（`urlopen` 全程被进程内 fake 替换；所有 URL 均为 `.invalid`）；未跑 `blind_v1`。新增文件只有本报告、`reports/fusion/api_settings_smoke_probe.py` 与 `api_settings_smoke_probe.json`。

## 0. 一句话结论

**干净环境下，自定义 base_url/model/api_key/image_format 的主链路在“保存 → 回显 → 服务端取用 → 组装请求”范围内可用，回显脱敏、空 Key / `********` 保留原 Key 均成立；连接测试用提交的新值覆盖已保存值且不泄露 Key。**

但实测发现 **4 个缺口**（后 3 个程度较轻或属语义待确认），另有 **2 条“真的可用”的生效边界（G5）**，且 **没有 Kimi Code preset**：

| # | 结论 | 证据 / 影响 |
|---|---|---|
| G1 | **接口层 Key 守卫可被 `"********"` 绕过** | 更换 base_url 时把 `api_key` 填成 `"********"`：保存返回 200，旧保存 Key 被原样绑定到新 base_url；`/api/settings/test` 更会把旧 Key 作为 `Authorization: Bearer` 发到新 base_url。正常 GUI 手动点击发的是 `""`，被正确 400 拒绝，不触发此路径。 |
| G2 | 连接测试并非“严格只用提交值” | 有保存配置且 base_url 未变时，提交空 Key 或 `"********"` 会回退到已保存 Key 并实际发出请求（200）。与 GUI 占位“留空保留 Key”一致，但与“只使用提交的设置”字面不符；需明确语义。 |
| G3 | 环境变量覆盖时的保存副作用（次要） | `SAFETY_LLM_API_KEY` 存在时：保存时提交空 Key 会**清空 config 文件里原有 Key**（实际生效仍是 env Key）；提交 `"********"` 会把 **env Key 写进本地 config 文件**。回显始终脱敏；这是代码路径副作用，正常 GUI 发 `""` 只会触发前者。 |
| G4 | **基线无 Kimi Code preset** | `466a2cf`：UI `setProvider` 仅 `openai` / `zhipu` / `custom`，预设表仅 `openai` / `zhipu`；`provider` 只是标签，不参与请求路由。只能走“自定义 OpenAI 兼容接口”填 base_url/model/key/image_format。且既有 `KIMI_CODE_ROUTING.md` 记录 Kimi Code 直连要求 `temperature=0.6`，而连接测试硬编码 `temperature=0`、`max_tokens=1`，`SAFETY_LLM_TEMPERATURE=0.6` 也改不了测试请求——**Kimi Code 经由基线 GUI/custom 路径并未验证可用，按现有证据很可能连接测试直接 400**。lead 后续提交 `8aaca00` 标题称已新增 Kimi Code preset，本报告未验证。 |
| G5 | 生效边界（交叉印证，非本探针新发现） | ①“测试连接”只发文本 `Reply OK`、不发送图片、只看有无 `choices`，**通过 ≠ 视觉可用**，且可能假阳/假阴；②长驻 `serve` 的 `PipelinePool` 缓存键不含 LLM 配置、默认 idle TTL 300s（`src/runtime.py:147`、`:84`；`src/pipeline.py:61`），此前分析过则保存新设置后可能仍复用旧 pipeline，**换 provider/Key/模型后应重启 serve**。本探针的 runtime 证据用的是新建客户端，不覆盖缓存复用；详见 `reports/fusion/user_api_onboarding.md` §1.1–1.2、§3。 |

探针共 23 条不变量全部通过；另有 4 组“预期缺口/边界”观察记录，不伪装成通过项。原始结果见 `api_settings_smoke_probe.json`。

## 1. 回归测试结果

在 `466a2cf` 工作树（当时源码 hash 未变）用项目 `.venv` 执行，`-p no:cacheprovider`：

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_gui.py -q -p no:cacheprovider` | **14 passed** in 0.39s |
| 同上 `-k "settings or connection_test or environment_precedes"` | **6 passed, 8 deselected** in 0.37s |
| `python -m pytest tests/test_server_api.py -q -p no:cacheprovider` | **28 passed, 2 skipped** in 5.17s（加 `-rs` 复跑：28 passed, 2 skipped in 4.76s） |

- `tests/test_gui.py` 的 6 条 settings 相关用例：`test_gui_has_settings_controls_and_mobile_layout`、`test_settings_roundtrip_masks_key`、`test_settings_reject_invalid_configuration`、`test_environment_precedes_saved_settings`、`test_connection_test_uses_supplied_settings_without_leaking_key`、`test_connection_test_without_key_has_clear_error`（`tests/test_gui.py:36,91,113,121,135,164`）。
- `tests/test_server_api.py` 共 14 个测试函数（参数化后 30 项），**没有任何 settings / 连接测试 / Key 脱敏用例**（按 `setting|base_url|api_key|image_format|connection|provider|mask` 搜索无命中）；其 28 passed / 2 skipped 只能说明该文件其他接口无回归。
- 2 个 skipped 均为 Windows 无创建符号链接权限（`[WinError 1314]`），对应 `tests/test_server_api.py:246` 的 `test_report_frame_rejects_file_symlink_outside`，与 settings 无关。
- 既有 settings 测试的覆盖缺口：未测“`********` + 更换 base_url”；未测异常文本包含 Key 时是否脱敏；未测 `OpenAICompatibleVisionLLM` 真正消费保存配置；未测 env 覆盖下的空 Key / 掩码保存副作用；未测 Kimi。

## 2. 探针设置与安全边界

- 脚本：`reports/fusion/api_settings_smoke_probe.py`（SHA-256 `c4b1ccac1e87bde0db5375c0a39fe43e7d3effe52913835ddebe592873154369`）；输出：`reports/fusion/api_settings_smoke_probe.json`（SHA-256 `82f570aad235915504f949d4de52eaaa21267fc3728b76215ae13d44f5c361e0`）。
- 每个 Flask app 使用系统临时目录下的全新 project root；只从快照复制非敏感 `configs/strategy_current.json`；每个场景结束后清理。未打开或写入真实 `configs/llm_config.json` / `.env`。
- 假 Key 共 4 个（输出中以 A/B/C/ENV 标签表示，报告与 JSON 中均不出现原值）；输出写盘前会再扫描一次，若含任何假 Key 原值则拒绝写盘/打印。
- `urllib.request.urlopen` 被 fake 替代：记录 `url`、timeout、Authorization 是否匹配 A/B/C/ENV（**不记录原值**）、请求体 model/max_tokens/temperature/response_format/图片格式；不建立任何 socket。
- `llm` 模块 import 时通常会加载仓库 `.env`；基线快照本身不含 `.env`，且脚本在 import 后清除进程中所有 `SAFETY_LLM_*` / `SAFETY_ALLOW_PRIVATE_LLM` 并以假值做 env 场景，从不打印环境变量值。
- 运行环境：`D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe`；Flask 3.1.3 / pytest 9.2.0。

## 3. 通过项证据（23/23 不变量）

### 3.1 干净环境：默认值 → 保存自定义配置 → 读取 → 运行客户端消费

| 步骤 | 输入 / 动作 | 实测结果 |
|---|---|---|
| 初始 GET | 无 env、无保存文件 | 200；`provider=openai, base_url=https://api.openai.com/v1, model=gpt-4o-mini, image_format=data_uri, has_api_key=false, api_key="", key_source=config` |
| POST 保存 | `provider=custom, base_url=https://api.custom.invalid/v1, model=custom-vlm-1, api_key=<A>, image_format=base64` | 200；响应 `settings.api_key="********"`、`has_api_key=true`、`key_source=config`、其余字段为提交值；响应全文不含 A（`leaks A/B/C/ENV=false`） |
| 落盘 | 读临时根 `configs/llm_config.json` | `provider=custom, base_url=https://api.custom.invalid/v1, model=custom-vlm-1, image_format=base64`，**Key 原值=A**（非字面 `********`，本地明文保存供服务端使用） |
| 服务端取用 | `load_llm_settings(tmp_root)`、`public_llm_settings()`、`describe_backend(tmp_root)` | 取到 Key=A；公开视图 `api_key="********"`、`has_api_key=true`；backend `{mode:"api", has_api_key:true, base_url:..., model:"custom-vlm-1", image_format:"base64"}`，**无 api_key 字段** |
| 再次 GET | `/api/settings` | 200；Key 仍为 `********`，无明文；model/format 为提交值 |
| 状态接口 | `/api/status` | 200；响应全文不含 A/B/C/ENV；backend 同上，无 Key |
| 空 Key 保存（同 base_url） | 提交 `model=custom-vlm-2, image_format=data_uri, api_key=""` | 200；文件/加载视图 Key 仍=A；model 与 image_format 已更新为提交值；响应无明文 |
| 掩码 Key 保存（同 base_url） | 提交 `model=custom-vlm-3, image_format=base64, api_key="********"` | 200；文件/加载视图 Key 仍=A，**没有把 `********` 当 Key 保存**；model/format 已更新 |
| 换 base_url + 空 Key | 提交 `base_url=https://api.other.invalid/v1, model=other-model, api_key=""` | 400 `更换接口地址时必须重新输入 API Key`；无明文；保存文件前后完全一致（base/model/format/Key=A 不变） |
| 换 base_url + 新 Key | 提交 `base_url=https://api.third.invalid/v1, model=third-model, api_key=<B>, image_format=data_uri` | 200；保存文件 base=third、model=third-model、Key=B（A 被替换）；响应/加载视图 Key=`********`，无 A/B 明文 |
| 运行客户端消费 | 仅在内存中把 `llm.LLM_CONFIG_PATH` 指向临时根后运行 `OpenAICompatibleVisionLLM()` + `analyze_images(..., task="perception")`（fake 返回 JSON；随后恢复路径） | 客户端读到 `base_url=https://runtime.example.invalid/v1, model=runtime-vlm-1, image_format=base64, api_key=A`；请求发往 `https://runtime.example.invalid/v1/chat/completions`，Authorization 为 `Bearer <A>`；body `model=runtime-vlm-1`、`response_format={"type":"json_object"}`、`temperature=0`；图片为**裸 base64**（`data:` 前缀=false，且等于临时 PNG 字节的 base64），证明保存的 `image_format` 真正生效；fake 返回解析为 `{"scene_description":"ok","findings":[]}`。完全不触网。 |

对应基线代码：`src/llm.py:43-64`（校验/空 Key 与 `********` 回退）、`:67-83`（env 优先加载）、`:86-96`（公开视图掩码）、`:446-484`（客户端读取保存配置）、`:487-511`（`_post` 读取 `SAFETY_LLM_TEMPERATURE` 等 env 并组装 payload）、`:593-605`（`base64` vs `data_uri`）；`app/server.py:256-281`（保存与原子写）、`:283-319`（连接测试）。

### 3.2 连接测试：提交新值时只使用提交的 base/model/key，且不泄露、不落盘

预置保存配置：`base_url=https://saved.example.invalid/v1, model=saved-model, api_key=A, image_format=base64`。

| 场景 | 提交 | 实测 |
|---|---|---|
| 提交全新 base/model/key | `base_url=https://submitted.example.invalid/v1, model=submitted-model, api_key=B` | 200 `连接成功：submitted-model`；恰好 1 次调用；`req.full_url=https://submitted.example.invalid/v1/chat/completions`、POST、timeout=15；`Authorization`=B（匹配提交、不匹配已保存 A）；body `model=submitted-model, max_tokens=1, temperature=0, messages=[{"role":"user","content":"Reply OK"}]`（不发送 response_format）；响应不含 A/B/C/ENV；保存文件与加载视图仍为 saved 配置（连接测试不持久化） |
| 同 base_url、空 Key（有保存 Key） | `base_url=https://saved.example.invalid/v1, model=saved-model, api_key=""` | **200 `连接成功：saved-model`**；发往 saved base，`Authorization`=已保存 A，body model=saved-model；无明文 → 记录为 **G2** |
| 同 base_url、`********`、改 model | `base_url=https://saved.example.invalid/v1, model=saved-model-2, api_key="********"` | **200 `连接成功：saved-model-2`**；发往 saved base，`Authorization`=已保存 A，body model=saved-model-2（提交的 model 生效，Key 回退）；无明文 → **G2** |
| 空 Key 且无保存 Key / 无 env（新 temp 根） | `base_url=https://fresh.example.invalid/v1, model=fresh-model, api_key=""` | 400 `连接失败：请先填写 API Key`；0 次 urlopen 调用 |
| 网络异常文本包含提交 Key | `api_key=B`，fake 抛 `OSError("simulated reset while using <B>")` | 400，`error="连接失败：simulated reset while using ********"`；响应不含 A/B；`********` 替换生效 |
| HTTP 401 错误体包含提交 Key | `api_key=B`，fake 抛 `HTTPError(401, body={"error":"invalid key <B>"})` | 400，`error="连接失败（HTTP 401），请检查地址、模型和 Key"`；错误体不回显，响应不含 A/B |
| 环境变量 `SAFETY_LLM_TEMPERATURE=0.6` 时测试连接 | 提交全新 base/model/key=B | 200；捕获的测试请求 `temperature` 仍为 **0**（`app/server.py:297-302` 硬编码；env 只影响 `_post`，不影响 `/api/settings/test`） |

结论：提交**非空新 Key** 时，base/model/key 都按提交值使用，保存的 A 未被带出、也未写回；异常脱敏通过。空/掩码 Key 且同 base_url 的回退行为见 G2；换 base_url 时空 Key 在连接测试中正确 400 且不调用（对照：`error="连接失败：更换接口地址时必须重新输入 API Key"`，0 次调用）。

### 3.3 探针不变量清单

JSON `invariants` 共 23 条，`all_invariants_passed=true`、`failed_invariants=[]`。覆盖：干净环境默认值、保存自定义配置、保存响应脱敏、落盘字段与 Key、加载/公开视图、describe_backend 模式与无 Key、再次 GET 无 Key、`/api/status` 无 Key、空 Key 保留、`********` 保留且不存字面 mask、空 Key 换 base 被拒且不改文件、新 Key 换 base 成功替换、连接测试使用提交值、连接测试不落盘/不泄露、无 Key 明确 400 且零调用、OSError 文本脱敏、HTTPError 不回显、连接测试忽略 temperature env、运行客户端消费保存配置、以及 2 条对照/夹具检查。

## 4. 缺口与边界（实测）

### G1（主要缺口）`"********"` 绕过“更换接口地址必须重输 Key”守卫

复现（独立 temp 根，先保存 A 于 `https://api.custom.invalid/v1`，model `custom-vlm-1`）：

1. `POST /api/settings`：`base_url=https://api.moved.invalid/v1, model=moved-model, api_key="********", image_format=data_uri`。
   - 实测 **200**；响应 settings：`base_url=...moved..., model=moved-model, has_api_key=true, api_key="********"`，无明文。
   - 落盘文件：`base_url=https://api.moved.invalid/v1, model=moved-model`，**`api_key` 仍为旧 Key A**（不是字面 mask）；`load_llm_settings` 也返回新 base + 旧 Key A。
   - 对照：同请求把 `api_key` 换成 `""` → 400 `更换接口地址时必须重新输入 API Key`，保存文件不动（通过）。
2. 接上一步，`POST /api/settings/test`：`base_url=https://api.conn-new.invalid/v1, model=conn-new-model, api_key="********"`。
   - 实测 **200 `连接成功：conn-new-model`**；捕获请求 URL=`https://api.conn-new.invalid/v1/chat/completions`，`Authorization: Bearer <旧保存 Key A>`（`auth_matches_saved_key=true`、`auth_matches_submitted_key=false`），body model=`conn-new-model`；响应无明文。
   - 对照：同 base_url、`api_key=""` → 400 `连接失败：更换接口地址时必须重新输入 API Key`，**0 次调用**。

**原因**：两个端点的守卫都是 `if base_url 已变 and not str(data.get("api_key") or "").strip()`（`app/server.py:265-269`、`:294-296`）；随后 `validate_llm_settings(data, current["api_key"])` 把 `"********"` 映射为 `existing_key`（`src/llm.py:58-63`）。`"********"` 作为原始字符串是真值，所以守卫不触发，而校验层又把旧 Key 回填，导致旧 Key 被重绑到新 base_url、并被连接测试带到新端点。

**影响 / 风险**：回显层面始终脱敏，但这是“旧 Key 被发往新 base_url / 持久化到新配置”的信任边界问题；若用户或脚本把 GET 返回的 settings 对象改个 base_url 再回传（`api_key` 仍是 `********`），即可在未重新输入 Key 的情况下测试/迁移到任意 http(s) 端点。**正常 GUI 手动流程**：`renderSettings` 会清空 Key 输入框（`ui/index.html:1247`），`readSettings` 提交的是输入框实际值；留空保存 → 发 `""`，被守卫正确拒绝；所以普通用户点击路径不触发此绕过。接口层调用、脚本、或直接回传掩码对象会触发。

**建议修复方向（未实施）**：在 `base_url` 变化判断前先把提交 Key 归一化——把空串、纯空白、`"********"` 都视为“未重新输入”；仅当提交的是非 mask、非空的新 Key 才允许 base_url 变化、迁移或测试。两个端点（保存、连接测试）共用同一判定，并补回归：`base+changed` × `api_key∈{"", "********"}` → 400、保存文件不变、无 urlopen 调用；带真实新 Key → 200。

### G2 连接测试的“回退到已保存 Key”语义

有保存配置且 **base_url 未变** 时，`/api/settings/test` 对 `api_key=""` 或 `"********"` 都使用已保存 Key，且返回 200 并发出请求（见 3.2 表）。代码 `app/server.py:290` 以 `current["api_key"]` 作为 `existing_key` 调 `validate_llm_settings`，仅 `base_url` 变化时才要求重输（`:294-296`）。

判断：这与保存语义、GUI 占位“留空则保留已保存的 Key”（`ui/index.html:812`）一致，属于合理 UX；但与任务措辞“connection test **只使用提交的设置**”字面不符——提交 `api_key=""` 时并非无 Key，而是用了保存的 A。若产品要求“测试绝不能读取已保存凭据”，需要改接口语义（`/api/settings/test` 强制显式提交 Key）；若保留当前 UX，应在 UI/README 明示“同地址留空会使用已保存 Key 测试”，并加测试锁定。未修改。

### G3（次要）env 覆盖下的保存副作用

用假 env 值复现：`SAFETY_LLM_API_KEY=ENV`、`SAFETY_LLM_BASE_URL=https://env-base.example.invalid/v1`、`SAFETY_LLM_MODEL=env-model`、`SAFETY_LLM_IMAGE_FORMAT=data_uri`（独立 temp 根）：

| 动作 | 实测 |
|---|---|
| GET `/api/settings` | `base_url=env-base, model=env-model, image_format=data_uri, has_api_key=true, api_key="********", key_source=env`（env 覆盖；无明文） |
| 保存显式新 Key A + `model=saved-model-x, image_format=base64`（base=env-base） | 200；响应仍显示 env 生效值（`model=env-model, image_format=data_uri, key_source=env, api_key="********"`），保存文件写入了 `model=saved-model-x, image_format=base64, api_key=A`；`load_llm_settings` 实际返回 env Key ENV、env model/base/format（env 优先）。无明文。 |
| env 存在时保存 `api_key=""`（同 base） | 200；响应仍 `has_api_key=true, key_source=env, api_key="********"`；**保存文件中的 `api_key` 变为空**（原 A 被清），model 更新为 `saved-model-y`；实际仍使用 env Key ENV。即 env 在场时一次留空保存会抹掉本地保存的 Key；之后若移除 env，将回退到无 Key。 |
| env 存在时保存 `api_key="********"`（同 base） | 200；响应脱敏；**保存文件 `api_key` 变为 ENV（env Key 被写入本地 config 明文）**。`load_llm_settings` 实际返回 ENV。 |

对应代码 `app/server.py:268-269`（env Key 存在且提交原始 Key 为空时 `settings["api_key"]=""`）与 `src/llm.py:67-83`（env 优先）。影响有限：只在 env 已配置 Key 时出现，回显仍不泄露；但对 API 调用者（尤其发送 mask 的回传）可能造成“清掉用户保存的 Key”或“把 env Key 复制到磁盘 config”。源码注释称 env 优先，清除分支可能是故意避免存重复 Key；建议至少在文档/测试中明确，并考虑空 Key 保存不清本地 Key、mask 不与 env 混用。未修改。

**只读旁证**：既有 `reports/fusion/gui_usability_settings_probe.json`（由 `gui_usability_probe.py` 生成，非本次探针输出）也显示真实启动 env 下 `key_source=env`、页面保存的 base/model 不改变实际生效值；本报告不把它计入通过数。

### G4 Kimi Code preset 与“是否只是自定义 base_url/api_key 可接入”

**基线 `466a2cf` 结论：没有 Kimi Code（也没有 Moonshot）preset。Kimi 在 LabScope 基线代码里只具备“自定义 OpenAI 兼容接口”的配置入口，不是一等预设；按当前基线，Kimi Code 直连并未验证可用，且连接测试存在明确的参数不兼容点。**（写作期间发现 lead 已提交 `8aaca00`，提交标题称新增 Kimi Code preset 与显式 `override_env`；本报告未检查其实现、也未验证新 preset 的 base_url/模型/温度/测试 payload 是否正确；需按第 6 节第 1 项复测。）

静态证据（基线 `466a2cf`）：

- `ui/index.html:804-808`：`<select id="setProvider">` 选项只有 `openai`、`zhipu`、`custom`；`custom` 的说明是“自定义 OpenAI 兼容接口”。
- `ui/index.html:1874-1877`：预设表只有 `openai: ['https://api.openai.com/v1','gpt-4o-mini','data_uri']` 与 `zhipu: ['https://open.bigmodel.cn/api/paas/v4','glm-4v-flash','base64']`；选 `custom` 不会自动填任何地址/模型/Key。
- 探针扫描：`app/server.py`、`src/llm.py`、`ui/index.html`、`configs/llm_config.example.json`、`.env.example`、`tests/test_gui.py`、`tests/test_server_api.py` 中 `kimi|moonshot`（忽略大小写）命中数 **均为 0**。
- `provider` 字段在 `src/llm.py` 中只出现在默认值、校验、保存/公开回显（`src/llm.py:35-40,43-64,86-96`）；`OpenAICompatibleVisionLLM.__init__` / `_post` 只按 `base_url`、`model`、`api_key`、`image_format` 组装请求（`:449-464`、`:487-530`）。探针静态检查 `provider_name_used_in_llm_request_path=false`。所以填 `provider="kimi"` 或 `"custom"` 只是标签，不会切换协议/鉴权/域名，也不会自动适配 Kimi。
- `scripts/kimi_*.py`（6 个：`kimi_blind_v2_adjudicate.py`、`kimi_focused_prompt_probe.py`、`kimi_k31_hard25_probe.py`、`kimi_no_input_probe.py`、`kimi_prescreen_safety.py`、`audit_kimi_suggestion_duplicates.py`）是绕过 GUI/`llm.py` 设置、直接读取 `KIMI_CODE_API_KEY` 并 POST `https://api.kimi.com/coding/v1/chat/completions` 的专用脚本，**不是本应用的自定义 API 设置能力，也不能当作“Kimi preset 可用”的证据**。
- README 仅在一处性能脚注提到 Kimi-K3.1-Pro（`README.md:83`）；接入说明 `README.md:223-239` 讲任意 OpenAI 兼容视觉接口；`.env.example` 无 Kimi 项。

**“自定义可接入”到哪一步：**

- 配置层：`provider=custom` 时用户可填任何 `http(s)` base_url、任意 ≤200 字符 model、任意 ≤4096 字符 API Key、`image_format∈{data_uri,base64}`；后端不设供应商白名单，也不因 provider 是 custom 拒绝保存或测试。这条路径在 3.1/3.2 已用 fake 端点验证到请求组装层。
- 但“自定义可配置”不等于“任意 Kimi 端点开箱即用”。既有 `reports/fusion/KIMI_CODE_ROUTING.md:3-6` 记录：直连 `https://api.kimi.com/coding/v1/chat/completions` 的 `kimi-for-coding`（以及 `k3.1-pro` 等模型）要求 **`temperature` 必须 0.6，否则 HTTP 400**；该报告还列出可用模型 `kimi-for-coding`、`kimi-for-coding-highspeed`、`k3`、`k3-256k`、`k3.1-pro`、`k3.1-pro-highspeed`。
- 基线的 `POST /api/settings/test` 固定发送 `temperature: 0`、`max_tokens: 1`（`app/server.py:297-302`），不发送 `reasoning_effort`，也不受 `SAFETY_LLM_TEMPERATURE` 影响（探针在 env=0.6 时捕获仍为 0）。若按上述 routing 记录，GUI“测试连接”对 Kimi Code 很可能直接 400（且错误只显示通用的 HTTP 400 提示）。
- 实际分析用的 `_post` 默认 `temperature=0`，可由环境变量 `SAFETY_LLM_TEMPERATURE` 覆盖（`src/llm.py:491-495`）；`max_tokens` 仅当 `SAFETY_LLM_MAX_TOKENS>0` 才发送，`reasoning_effort` 仅当 `SAFETY_LLM_REASONING_EFFORT` 非空才发送（`:497-511`）；还发送 `response_format={"type":"json_object"}`（400 时会降级重试一次）。这些也不是 GUI 设置项。故就算用户用自定义入口填了 Kimi Code 的 base/model/key，测试连接仍可能失败，实际分析需要额外 env + 未知的端点参数兼容；**本次未发真实 Kimi 请求，不能宣称可用**。
- Moonshot 开放平台（如 `https://api.moonshot.cn/v1` / `kimi-latest`）在代码中同样没有 preset；它只出现在既有 `gui_usability_probe.py` 的示例字符串里。其域名、模型 id、视觉支持、JSON/温度兼容性均未在本任务验证。

**给后续的建议**：若要支持 Kimi，应新增正式 preset（或在既有 `settings_override_fix` 的 Kimi Code preset 中）明确 base_url、推荐视觉模型 id、温度/`reasoning_effort`/`max_tokens` 默认与连接测试 payload，并避免把 Coding 端点当成普通 OpenAI 端点；同时用用户授权的真实 Key 做最小连接验证。不要仅凭“自定义可填 base_url”宣称 Kimi Code 已可接入。

### G5（生效边界，交叉印证）连接测试只看文本；长驻服务的 Pipeline 缓存可能延迟生效

这两点**不是本探针新发现**，但与“设置是否真的可用”直接相关，且与并行任务 `api-onboarding` 的独立结论一致（`reports/fusion/user_api_onboarding.md` 已落盘；本报告只做交叉引用，不把它们计入本次 23 条不变量）：

1. **连接测试只验文本，不等于视觉可用**：`/api/settings/test` 固定发送 `messages=[{"role":"user","content":"Reply OK"}], max_tokens=1, temperature=0`，不发送图片，不检查 `image_format`，只判断 `result.get("choices")` 非空（`app/server.py:297-311`）。因此模型不支持看图、`base64` 用法被拒、思考模型把 1 token 全用于 reasoning 导致正文为空时，仍可能显示“连接成功”（假阳）；Kimi Code 因 `temperature` 需 0.6 或思考模型限制则可能 400（假阴）。本探针只捕获并确认了上述文本请求 payload（3.2 表），未对真实模型做视觉 canary。
2. **保存后长驻 `serve` 可能仍用旧配置**：`PipelinePool.analyze` 缓存键为 `(root, strategy_path, strategy_digest, frozen pipeline_kwargs)`，不含 LLM 配置（`src/runtime.py:121-147`）；`idle_ttl` 默认 300s（`:80-90`），`app/server.py:142-148` 创建池时未覆盖它；Pipeline 在构造时 `self.llm = get_llm(...)`（`src/pipeline.py:61`）。如果之前已用旧配置分析过，保存新 provider/Key/model 后“下一次分析”可能复用持有旧 LLM 的 pipeline；CLI 新进程或重启 `serve` 才会新建。本探针的 3.1 runtime 证据在内存中指向临时配置后**新建** `OpenAICompatibleVisionLLM()`，只证明“新实例读保存配置”，**不证明**长驻服务已有缓存时立即生效。换配置后最稳妥是重启 `serve`；`settings_override_fix` 若未涵盖缓存失效，应作为后续项验证。

## 5. 未验证 / 不在范围

- 没有调用真实模型/真实网络端点；tls、DNS、代理、网关鉴权、返回结构、图片是否被远端接受、真实视觉能力与延迟均未验证。“可用”仅指本地配置保存、读取、请求构造/图片格式、脱敏与错误处理链路。
- 没有跑完整 `/api/analyze` 流水线；运行客户端证据只到 `OpenAICompatibleVisionLLM.analyze_images → _post`（fake 响应）。
- 未验证连接测试对真实视觉端点的真/假阳性、假阴性；未验证长驻 `serve` 在已有缓存 pipeline 时的配置切换（见 G5；仅交叉引用 `user_api_onboarding.md`）。
- 没有做真实浏览器点击级 GUI 回归；UI 部分为静态代码/既有测试与 Flask API 观察（另见团队并行任务 `gui-screenshot-cdp`）。正常 GUI 是否触发 G1 的结论基于 `renderSettings`/`readSettings` 代码路径推断（清空输入 → 提交 `""`）。
- 未主动读取、打印或比对真实 Key / `.env` 内容，未验证真实 `configs/llm_config.json` 当前值；最终基线快照不含 `.env`。开发工作树运行时 `import llm` 会按设计执行 `load_env_file()` 把 `.env` 装入进程环境，脚本随后清除这些变量且从不记录/打印其值。落盘 Key 为本地明文（服务端需要）；`chmod(0o600)` 在 Windows 上的实际 ACL 效果未测；“不入库”仅由 `.gitignore:24` 对 `configs/llm_config.json` 的忽略记录佐证（`.env` 在 `.gitignore:17`）。
- 旁支静态观察（未做专项探针）：`.env.example` 把 `url` 列为 `SAFETY_LLM_IMAGE_FORMAT` 的一种说明选项，但 `validate_llm_settings` 只允许 `data_uri`/`base64`（`src/llm.py:54-55`），UI 也只给两项；基线 GUI 保存 `image_format=url` 会 400（既有 `gui_usability_probe.py` 已观察到 `bad_image_format url -> 400`）。是否更新文档属另一项。

## 6. 可接活清单

**本任务已完成**：`tests/test_gui.py`、`tests/test_server_api.py` 回归计数；隔离探针（23/23 不变量 + 4 组边界/缺口观察）；Kimi preset 静态核查；本报告与探针产物。未改源码/真实配置，未真实 API，未跑 `blind_v1`。

**已由 lead 完成初步落盘（不重复认领，但需独立复测）**：`settings_override_fix` 已提交为 `8aaca00`（`override_env` 开关、Kimi Code preset、实际生效提示、回归；涉及 `src/llm.py`、`app/server.py`、`ui/index.html`、`tests/test_gui.py`、`tests/test_server_api.py`；可能另有 `reports/fusion/settings_override_fix.md`）。本报告的 G1–G4 可直接作为其验收用例/风险清单；`8aaca00` 是否真正覆盖 G1 守卫绕过、G2 回退语义、G3 env 写盘副作用、G4 Kimi 参数兼容，以及新 preset 的实际行为，均不在本报告范围内，见下方第 1 项。

**可接活（未认领）**：

1. **`8aaca00` 的独立复测（不碰真实 Key，可立即做）**：对 `8aaca00`（或更新提交）的 `git archive` 快照重跑并扩展 `api_settings_smoke_probe.py`：验证 `override_env=false` 时 env 仍优先、勾选后页面配置生效；验证 G1 两种 mask 组合（保存/连接测试）已 400 且零调用；验证 G3 空/掩码保存不清本地 Key/不把 env Key 写入 config；验证新 Kimi Code preset 的 base_url/模型/温度/测试 payload 与 UI 选项。需要按新语义更新探针预期（当前探针断言的是 `466a2cf` 基线行为，直接对修复后代码跑可能报不变量失败；基线 JSON 已存档，重跑前先备份）。
2. **真实 Key 的最小端到端冒烟（需用户提供授权 Key、允许真实外部调用）**：用一个 OpenAI 兼容视觉端点及 Kimi Code / Moonshot（如获授权）各做一次 `/api/settings/test` + 单张图 `analyze_images`，验证真实 HTTP、温度/`reasoning_effort`、JSON 解析、失败脱敏；严禁打印/落报告真实 Key；本任务未做、也不能替用户决定。可同时验证“Kimi Code 温度 0.6 是否真为硬要求、custom 路径是否可用”。
3. **Kimi preset 产品化设计（中等）**：若要正式支持 Kimi，明确是 Moonshot 开放平台还是 Kimi Code Coding 端点（两者模型 id/鉴权/参数不同）、默认视觉模型、GUI 温度/`reasoning_effort`/`max_tokens` 控件、连接测试专用 payload 与 400 提示；依赖 1/2 的结论。
4. **密钥静态保护加固（如需）**：本地 config 明文 Key 的加密/Windows 凭据管理器/ACL 验证；若产品要求“落盘不可读”。当前基线只做到响应脱敏 + gitignore；属产品决策，非本冒烟。
5. **文档对齐（小）**：`README` / `.env.example` 关于 `SAFETY_LLM_IMAGE_FORMAT=url` 的说明与代码允许值（仅 `data_uri`/`base64`）不一致；以及把 Kimi 仅能经 custom 配置、非验证可用写进接入说明。
6. **`PipelinePool` 配置缓存失效 + 连接测试真假阳/假阴 UX（与 `api-onboarding` §8 重合，认领前先在聊天室对齐）**：①把 LLM 配置摘要纳入 pipeline 缓存键，或在保存设置/连接测试通过后淘汰相关池项，避免“保存了但下次分析仍用旧 Key/模型”（需改 `src/runtime.py`/`app/server.py`/`src/pipeline.py` 并补池测试）；②把连接测试改为带真实图片/校验正文并按供应商参数（如 Kimi Code 温度）发送，或明确在 UI 标注“仅测试文本连通，不代表视觉可用”。本报告 G5 仅记录证据，未实现。

## 7. 复现

基线快照复现（不触碰当前工作树/真实配置；需 repo `.venv` 可导入 Flask/pytest）：

```powershell
$repo = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$tmp  = Join-Path $env:TEMP 'labscope-api-settings-baseline-466a2cf'
$zip  = Join-Path $env:TEMP 'labscope-api-settings-baseline.zip'
git -C $repo archive --format=zip --output=$zip 466a2cf -- app src ui configs rules knowledge vision plugins scripts tests .env.example
Expand-Archive -Path $zip -DestinationPath $tmp -Force
New-Item -ItemType Directory -Path (Join-Path $tmp 'reports\fusion') -Force | Out-Null
Copy-Item (Join-Path $repo 'reports\fusion\api_settings_smoke_probe.py') (Join-Path $tmp 'reports\fusion\')
& (Join-Path $repo '.venv\Scripts\python.exe') (Join-Path $tmp 'reports\fusion\api_settings_smoke_probe.py')
```

在修复后的工作树上复跑时，直接 `& $repo\.venv\Scripts\python.exe $repo\reports\fusion\api_settings_smoke_probe.py` 即可（会写回同名 JSON；先备份基线 JSON，且需按新语义调整预期）。

产物：

- `reports/fusion/api_settings_smoke_probe.py` — 临时探针（无网络、无真实配置写；可重复运行）
- `reports/fusion/api_settings_smoke_probe.json` — 本次基线原始输出（含全部不变量与观察）
- `reports/fusion/api_settings_smoke.md` — 本报告
