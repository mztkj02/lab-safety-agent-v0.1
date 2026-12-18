# 模型设置接口 Key 守卫加固（settings-security-hardening）

- 分支：`1218noon`；任务开始时 HEAD `8aaca00`，落盘/验证时 HEAD 为 `50eb060`（期间他项提交，本任务未提交 git）。
- 本任务改动：只改 `app/server.py`、`tests/test_gui.py`，新增本报告。`git diff --numstat -- app/server.py tests/test_gui.py` = `62/11`、`330/0`（+392 / -11）。
- 未改 `src/llm.py`、`ui/index.html`、真实 `.env` / `configs/llm_config.json` / 真实 Key；未发真实模型/网络请求；未跑 `blind_v1`。
- 回归全部使用 `tmp_path` 临时项目根、`*.invalid` 假地址、假 Key，并把 `urllib.request.urlopen` 替换为进程内 fake；测试断言里不出现真实凭据。
- 目标：修复 `reports/fusion/api_settings_smoke.md` 的 **G1 / G2 / G3**，保护用户自定义 OpenAI 兼容 API 的 Key。

## 1. 根因与修复摘要

### G1：掩码 / 空 Key 更换 `base_url` 时旧 Key 被绑定或外发

原逻辑在两个端点都只判断“提交的原始 Key 字符串非空”，而 `"********"` 是 truthy；随后 `validate_llm_settings(data, current["api_key"])` 又把掩码映射回当前 Key。于是：

- `POST /api/settings`：`base_url` 换新 + `api_key="********"` → 200，旧保存 Key 被写入新端点配置；
- `POST /api/settings/test`：`base_url` 换新 + `api_key="********"` → 200，旧 Key 被作为 `Authorization: Bearer` 发到新 URL。

修复（`app/server.py:248-321`）：

1. 新增 `_placeholder_api_key()`：把 `""`、纯空白、`"********"`（含前后空白）统一视为“未重新输入 Key”，不再当作新凭据。
2. 新增 `_saved_llm_settings()`：只读 `configs/llm_config.json`、不叠加 env，用来确认旧 Key 及它保存时的 `base_url`；保存时占位 Key 只回退到这份 **config 旧 Key**，不再以 `current["api_key"]`（env 生效时是 env Key）作为 `existing_key`。
3. 两个端点都对占位 Key 加端点守卫：
   - 提交的 `base_url` 与当前生效 `base_url` 不同 → 400 `更换接口地址时必须重新输入 API Key`；保存不落盘、测试零 `urlopen` 调用。
   - 保存时若存在旧保存 Key，提交的 `base_url` 还必须与旧 Key 保存时的 `base_url` 一致，否则同样 400（避免 env 的 base_url 与旧 Key 的原 base 不同时，把旧 Key 落盘绑定到 env 指向的新端点）。
4. 显式提交非空且非掩码的新 Key 时，才允许更换 `base_url`：保存落盘新 Key 并替换旧 Key；连接测试只用该新 Key 请求提交的新地址，不落盘。
5. `base_url` 比较沿用 `rstrip("/")` 归一化，尾斜杠差异不视为更换端点。

### G2：连接测试同 `base_url` 留空 / 掩码的语义

`POST /api/settings/test` 的占位 Key 守卫与回退规则固定为：

| 提交的 `api_key` | 提交的 `base_url` 与当前生效 base 的关系 | 行为 |
|---|---|---|
| 非空、非 `"********"` 的显式新 Key | 任意合法 http(s) 地址 | 只使用提交的新 Key 请求提交的 base；不读取/不发送旧保存 Key 或 env Key；不落盘 |
| `""` / 纯空白 / `"********"` | 相同（忽略尾部 `/`） | 回退到 **当前生效 Key**：无 env 覆盖或 `override_env=true` 时是已保存 Key；env 生效时是 env Key，且只发往 env 当前生效的 base |
| 同上 | 不同 | 400；不调用 `urlopen`；保存配置不变。没有任何可用 Key 时保留原提示 `请先填写 API Key` |

额外的 env 边界：只有 `SAFETY_LLM_BASE_URL` 覆盖、没有 env Key 时，`load_llm_settings` 会把旧保存 Key 与 env 的 base 配成当前生效配置；占位 Key 的连接测试此时也拒绝把旧保存 Key 发到它并未保存过的 env base，必须显式重新输入 Key（`app/server.py:334-343`）。显式新 Key 仍可测试该 env 端点。

这保留了原 GUI 语义：`renderSettings` 清空 Key 输入框，占位提示“已配置 Key（留空保留）”，`readSettings` 提交 `api_key: ""`；同 base 保存/测试仍走“留空保留”，但掩码/空 Key 不再是绕过端点变更守卫的凭证。UI 未改动。

### G3：env 存在时保存的副作用

原逻辑在保存时：

- env Key 存在且提交空 Key → `settings["api_key"] = ""`，清掉 config 里原有旧 Key；
- env Key 存在且提交 `"********"` → 校验层把 env Key 回填进 `settings`，写入 config 明文。

修复后的保存规则（仅调整 `app/server.py` 保存逻辑，兼容 `override_env`）：

1. 占位 Key（空/空白/`"********"`）只保留 config 里同 base 的旧 Key，**不会**以 env Key 作为回退值。env Key 存在且 `override_env=false` 时：
   - config 有旧 Key：保存空 Key 或 `"********"` 都保留旧 Key，不清空、不写 env Key；响应仍按实际生效 env 配置脱敏（`key_source=env`）。
   - config 没有旧 Key（如只有 env 配置）：保存占位 Key 得到 config `api_key=""`，绝不把 env Key 写入 config。
2. `override_env=true` 且 env Key 存在时，继续要求重新输入 API Key；该规则从原来的“仅空串”扩展为“空串 + `"********"`”都 400，避免把 env Key 复制进 config。原 `test_override_env_requires_new_key_when_env_key_exists` 与 `test_settings_save_override_env_takes_effect_and_masks_key` 继续通过。
3. 显式提交新 Key 照常写入 config；是否覆盖 env 仍完全由 `override_env` 决定，未改变 `load_llm_settings` / `public_llm_settings` 的环境变量优先级。

## 2. 新增回归（`tests/test_gui.py:244-565`）

原有 17 条 `test_gui.py` 用例（含 override_env 的 3 条）全部保留并通过；新增 14 个测试函数（参数化后 20 条）：

| 覆盖 | 测试函数（`tests/test_gui.py` 行号） | 断言要点 |
|---|---|---|
| G1 保存：换 base + 空/空白/掩码 → 400 | `test_settings_save_rejects_placeholder_key_when_base_url_changes`（268，参数化 4 例） | 保存文件逐字节不变、响应不含旧 Key、加载仍为旧 base + 旧 Key |
| G1 保存：无旧配置时换 base + 掩码 → 400 | `test_settings_save_mask_on_changed_base_without_saved_key_is_rejected`（284） | 不创建 `llm_config.json` |
| G1 保存：新 Key 换 base 成功并替换旧 Key | `test_settings_save_new_key_allows_base_url_change_and_replaces_saved_key`（294） | 落盘新 base/model/format/Key；响应不含新旧 Key |
| G2/G1 保存：同 base（尾斜杠）掩码保留旧 Key | `test_settings_save_mask_same_base_trailing_slash_keeps_saved_key`（315） | 旧 Key 保留、model 更新、响应脱敏 |
| G3 env Key 存在：空/掩码保存保留 config 旧 Key | `test_settings_save_preserves_config_key_when_env_key_exists`（329） | 落盘 Key 始终为旧保存 Key；不含 env Key；响应 `key_source=env`；实际生效仍为 env Key |
| G3 无旧 Key：掩码/空保存不把 env Key 写入 config | `test_settings_save_without_saved_key_never_persists_env_key`（352） | 落盘 `api_key=""`；config/响应均无 env Key |
| G1/G3 env base 与旧 Key 原 base 不同：占位保存不得重绑 | `test_settings_save_under_different_env_base_never_rebinds_saved_key`（375） | 对 env base / 旧保存 base 的空或掩码保存均 400、配置不变 |
| G3 override_env：占位保存 400 且不复制 env Key | `test_override_env_save_with_placeholder_never_persists_env_key`（394） | 空与掩码均 400、配置逐字节不变、无 env Key |
| G1 连接测试：换 base + 空/空白/掩码 → 400 | `test_connection_test_rejects_placeholder_key_when_base_url_changes`（414，参数化 4 例） | `calls == []`、配置不变、无旧 Key 泄露 |
| G1 连接测试：无 Key 时掩码换 base → 400 | `test_connection_test_mask_without_saved_key_is_rejected_without_call`（429） | `请先填写 API Key`、零调用 |
| G1 连接测试：新 Key 只发新 base、不落盘 | `test_connection_test_new_key_sends_only_new_key_to_changed_base`（440） | URL/Authorization/model 正确；配置不变；响应无新旧 Key |
| G2 连接测试：同 base 空/掩码沿用已保存 Key | `test_connection_test_same_base_blank_or_mask_reuses_saved_key`（461） | 空与掩码请求发往旧 base、Bearer 为旧 Key、model 取提交值；同 base 显式新 Key 只用新 Key；配置不变 |
| G1 env 生效：占位测试只用 env Key 测 env base | `test_connection_test_uses_effective_key_only_at_effective_base`（492） | env base + 占位 → Bearer env Key；旧保存 base/新 base + 占位 → 400、零额外调用 |
| G1 env base 单独覆盖：不把旧保存 Key 发到 env base | `test_connection_test_does_not_send_saved_key_to_env_base_without_env_key`（524） | env base/旧 base + 占位 → 400、零调用；显式新 Key 才可测试 env base |

测试辅助：`_write_llm_config` 只写临时根配置；`_record_connections` 记录 URL、超时、Authorization 与请求体，均不触网、不打印/落盘真实 Key。

## 3. 验证结果

工作目录 `D:\XHHinfo\projects\lab-safety-agent-v0.1`，项目 `.venv`：

| 命令 | 结果 |
|---|---|
| `python -m pytest tests/test_gui.py -q -p no:cacheprovider` | **37 passed in 1.14s**（原 17 + 新增 20） |
| `python -m pytest -q -p no:cacheprovider` | **1033 passed, 2 skipped, 2 xfailed, 3 warnings in 19.80s** |
| `git diff --check -- app/server.py tests/test_gui.py` | 通过（无 whitespace 错误） |

- 全量 2 个 skipped 与既有基线一致（Windows 符号链接权限），不是本任务引入；2 个 xfailed 为仓库既有。
- 3 条 warning 来自 `src/calibration.py` 的 `numpy.trapz` DeprecationWarning，与本任务无关。
- 全量测试在最终落盘版本上运行（含最后一条 env base 守卫及对应回归）。
- 未提交 git；未修改真实配置/真实 Key；未调用真实模型 API；未跑 `blind_v1`。

## 4. 边界与未做

- 未重新运行/改写 `reports/fusion/api_settings_smoke_probe.py` 及其基线 JSON（该探针断言的是 `466a2cf` 基线行为，直接跑会按旧预期在 G1/G3 上失败）；本报告用新的隔离回归覆盖相同缺口。
- 未改 `src/llm.py` 的 env 优先/`override_env` 加载语义，未改 `ui/index.html`，未验证真实浏览器点击（保留原 GUI 留空提交路径由既有静态测试 + API 回归保证）。
- 显式提交新 Key 时，用户本就可以把新 Key 发往其填写的端点；这是该设置接口的正常功能，不是本次要阻止的“旧 Key 被掩码/空 Key 带到新端点”。
- 真实网络/TLS/供应商兼容、`PipelinePool` 缓存旧 LLM 配置、本地 config 明文 Key 的静态保护不在本任务范围。保留原有报告 `api_settings_smoke.md` §4/§6 的相应建议。

## 5. 可接活清单（本任务已完成）

**已完成**：`task-19` —— G1/G2/G3 代码修复、20 条新增回归、`tests/test_gui.py` 全量 37 passed、全量 pytest 1033 passed、报告落盘。

后续若需要，可另开任务：

1. 更新 `api_settings_smoke_probe.py` 预期并重跑独立冒烟（验证 G1/G3 修复后的完整链路，仍无需真实 Key）。
2. `PipelinePool` 模型配置指纹/失效提示（换 Key/模型后重启 serve）。
3. 连接测试真实视觉 payload/参数兼容（文本 `Reply OK` 不等于视觉可用；Kimi Code 温度等）。
4. 本地 config 明文密钥静态保护（加密/系统凭据/ACL 验证，产品决策）。
