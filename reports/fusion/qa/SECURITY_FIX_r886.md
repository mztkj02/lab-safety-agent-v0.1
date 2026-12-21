# 安全修复 · SECURITY_FIX_r886（AUDIT_SECURITY_r883 §2.1 新 P1-3）

- 修复人：`security-fix-r886`（子 agent；**未 commit**）
- 输入：`reports/fusion/qa/AUDIT_SECURITY_r883.md` §2.1「stream_ingest_r876.py 凭据打码覆盖不全」
- 时间：2026-12-21 18:00–18:16 +08:00
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 改动文件（仅这些）：
  - `src/stream_ingest_r876.py`
  - `tests/test_stream_ingest_r876.py`
  - `scripts/stream_probe_r876.py`
  - 本报告
- **未改** `app/server.py`、`ui/index.html`；未 commit。
- 同类并发：`auditfix-r889` 同时在 `src/stream_ingest_r876.py` 修 `AUDIT_CODE_r883` 的 P2-9（`_with_deadline` 超时取消/释放 capture），并在同一测试文件追加 4 项测试；其改动保留并通过（见 §5）。本报告只声明本任务（打码）的改动。

## 0. 结论

**AUDIT_SECURITY_r883 §2.1 的 3 个缺口全部修复，并补上了审计旁注点名的 `open_error` 直出路径。** 打码现在是统一入口：`redact_url()` 对畸形 URL 做 best-effort 兜底，`_sanitize_error()` 清洗任意错误/notes/CLI 文本；`mask_url` / `_mask_text` 保留为兼容别名。`tests/test_stream_ingest_r876.py`：**46 → 73 passed**（本任务新增 17 个测试函数 / 23 个测试项；`auditfix-r889` 新增 4 项；0 failed / 0 skipped）。

## 1. 逐条修复对照（AUDIT_SECURITY_r883 §2.1）

| 审计项 | 根因（修前） | 修复（当前工作树） | 回归测试 |
|---|---|---|---|
| **(a) 畸形 URL 的 `ValueError` 原样回显明文密码** | `mask_url()` 在 `urlsplit().netloc` 为空时 `return raw`；`describe_stream()` 把 `mask_url(raw)` 拼进 `ValueError`，`rtsp:admin:TopSecretX@cam:554/live` 原样进消息/CLI/日志 | `redact_url()` 不再因「没有 netloc」直接返回原文：能 `urlsplit` 的正常 URL 精确打码；畸形串（`rtsp:user:pass@host`、`rtsp:/user:pass@host`、`user:pass@host`、非法 IPv6/端口、未编码 `/` 的密码）走 `_redact_fragments()` + `_SCHEME_USERINFO_RE` 兜底。`describe_stream()` 外层统一 `_sanitize_error(str(exc))` 并以 `from None` 抛出（`__cause__ is None`，traceback 不带底层明文）；`_safe_port` 同样 `from None` | `test_redact_url_masks_malformed_urls`（7 参数）、`test_describe_stream_malformed_urls_raise_redacted_value_error`、`test_malformed_url_errors_redacted_in_grab_and_pull`、`test_cli_describe_malformed_and_token_urls_are_redacted`、`test_cli_bad_url_paths_and_build_host_are_redacted` |
| **(b) `to_dict()["path"]` 泄露 `?token=`** | `describe_stream()` 把 `path + "?query"` 存进 `StreamSource.path`，`to_dict()` 直接返回 `self.path`；`describe --json` / 文本模式打印 `info["path"]` | `StreamSource.to_dict()["path"]` 改为 `redact_url(self.path)`：`/Streaming/Channels/101?token=QuerySecret77&channel=1` → `...?token=***&channel=1`；普通路径（`/cam/realmonitor?channel=1&subtype=0`、`/stream1`）不变。`url`/`repr`/`str` 也走 `redact_url` | `test_describe_to_dict_path_and_url_mask_query_token`、`test_redact_url_masks_query_secrets_in_url_and_relative_path`、`test_cli_describe_malformed_and_token_urls_are_redacted` |
| **(c) `probe()` 的 notes 经 ffprobe 404 stderr 泄露 query token** | `_ffprobe_media()` 只做旧的 `_mask_text()`（只认 `scheme://user:pass@`，不认 `?token=`）；`probe()` 把 `fallback["error"]` 拼进 `notes`；CLI 文本/`--json` 原样输出 | `_ffprobe_media()` 的 `stderr` 先过 `_sanitize_error()` 再 `_short()` 入 `error`；`probe()` 所有返回路径经 `finish()` 统一再打码 `error` 与 `notes`；`_ffprobe_media` 的 `OSError` 文本也清洗。真实 404 实测：`notes` 中只剩 `.../live?token=*** Server returned 404 Not Found` | `test_probe_ffprobe_404_notes_are_redacted`（真跑 ffprobe）、`test_probe_notes_sanitize_injected_ffprobe_error`、`test_cli_probe_text_and_json_redact_error_and_notes` |
| **旁注：`open_error` 直出 `result["error"]`**（审计 L121） | `probe()` 的 `for key in (... "error")` 直接从 `payload` 赋值；`_open_capture` 的 cv2 异常/错误文本未打码，若分类为空就原样返回 | `_open_capture` 入 `errors` 前即 `_sanitize_error`；`read_one` 返回前清洗 `open_error`；`probe()` 赋值 `error` 时清洗；`finish()` 最终兜底；`StreamIngestError.__init__` 对所有接入层异常再做统一打码 | `test_probe_sanitizes_cv2_open_error_with_secret`、`test_probe_sanitizes_exception_from_cv2_layer`、`test_grab_frames_error_masks_open_error_secrets`、`test_pull_once_error_masks_password_and_token` |
| **统一入口（lead 要求 4）** | 没有统一的任意文本清洗入口；query 秘密只在 `mask_url` 的正常路径处理 | 新增 `redact_url(s)`（导出在 `__all__`）与 `_sanitize_error(text)`；`mask_url` / `_mask_text` 保留为等价兼容别名；`_mask_query_string()` 处理 query/fragment 敏感键（pass/pwd/passwd/password/secret/token/key/auth，含 `api_key`/`access_token`/`x-api-key`） | `test_redact_url_masks_query_secrets_in_url_and_relative_path`、`test_sanitize_error_redacts_embedded_urls_and_key_value_secrets` |
| **CLI `--json` 与文本同** | CLI 只靠上游；异常消息、notes、`url` 各自打印，出口不统一 | `scripts/stream_probe_r876.py` 新增 `_redact_output()` 递归清洗；`_fail()` 对 `[错误]` 先 `_sanitize_error`；`_print_json()` 打印前再清洗；`describe` 的 `to_dict()`、`probe` 结果、`pull` 结果、`grab` 的 payload 在文本/JSON 分支之前统一清洗；`build`/`grab` 的 URL 改用 `redact_url()` | `test_cli_describe_malformed_and_token_urls_are_redacted`、`test_cli_bad_url_paths_and_build_host_are_redacted`、`test_cli_probe_text_and_json_redact_error_and_notes`、`test_cli_grab_and_pull_error_output_redacted`、`test_cli_grab_output_masks_url_query_token` |

## 2. 关键实现点（当前行号）

`src/stream_ingest_r876.py`

- `:191-196` `StreamIngestError.__init__`：任何接入层异常消息先过 `_sanitize_error`（兜底）。
- `:213-225` `_mask_query_string()`：按 `&` 拆 query/fragment，敏感键值换 `***`。
- `:228-241` `_redact_fragments()`：不依赖 `urlsplit` 的兜底；先 `user:pass@`（含 `rtsp:user:pass@`、`rtsp:/user:pass@`、`user:pass@host`，以及 scheme:// 下密码含未编码 `/` 的退路），再 `?token=`/`&pass=`/`api_key=`/独立 `token=` 等键值；避免嵌套量词回溯（见 §3）。
- `:244-298` `redact_url()`：统一打码。正常 URL 走 `urlsplit` 精确处理（userinfo 只留用户名，密码 `***`；query/fragment 敏感值 `***`）；`urlsplit` 失败、无 netloc、非法端口时走文本兜底；空串→空串，非字符串→`***`。
- `:300-302` `mask_url()`：兼容别名，等价于 `redact_url()`。
- `:305-319` `_sanitize_error()`：先对文本里的 `scheme://...` 片段调 `redact_url()`，再 `_redact_fragments(scheme_userinfo=True)` 兜底；`None`/空串→`""`。
- `:321-323` `_mask_text()`：兼容别名，等价于 `_sanitize_error()`。
- `:376-391` `StreamSource.to_dict()`：`"path": redact_url(self.path)`。
- `:414-432` `describe_stream()` 外层包装：`except ValueError` → `raise ValueError(_sanitize_error(str(exc))) from None`。
- `:434-...` `_describe_stream()`：畸形 URL 自带打码；`urlsplit` / `hostname` 的 `ValueError` 也拼打码 URL 并 `from None`；非 `://` 分支的 `Path(...).is_file()` 对 NUL 等异常字符做了保护。
- `:841` `_open_capture()` 的 cv2 异常入 `errors` 前打码。
- `:878-880` `_ffprobe_media()`：`OSError` 文本打码；`stderr = _sanitize_error(completed.stderr or "")` 后再 `_short()`。
- `:1024-1029` `probe()` 的 `finish()`：所有返回路径统一清洗 `error` 与 `notes`，并补 `elapsed_ms`；`read_one` 返回前清洗 `open_error`。
- `grab_frames()` / `pull_once()`：异常/结果 error 走 `_sanitize_error`；`source.masked_url` 已是打码 URL；`StreamNotReachableError` 消息经 `StreamIngestError.__init__` 再兜底。

`scripts/stream_probe_r876.py`

- `:49-53` `_print_json()` 输出前 `_redact_output()`。
- `:54-63` `_redact_output()` 递归清洗字符串/字典/列表。
- `:75-78` `_fail()` → `si._sanitize_error(str(message))`。
- `:96-...` `describe` 的 `info` 用 `_redact_output(source.to_dict())`；`probe`/`pull` 结果、`grab` payload 在文本与 JSON 分支前统一清洗；`build`/`grab` 用 `si.redact_url`。

## 3. 开发中发现并规避的一个实现坑

初版 `_USERINFO_RE` 为了让「中文用户名」也能兜底，用了 `(?:ASCII 允许集 | [^\W\d_])+` 两个有重叠的分支；在长的 Windows 临时帧路径上触发灾难性回溯，`test_cli_grab_output_masks_url_query_token` 曾从 ~0.01s 变成 **~40s**。已改为两个**互不相交**的字符集分支（`[A-Za-z0-9._~%+\-]` vs 非 ASCII 字母 `[^\W\d_\x00-\x7f]`），并在 `_redact_fragments` / `_sanitize_error` 加快速跳过（无 `@`+`:` 不做 userinfo 正则；无 `=` 或没有敏感关键字不做键值正则；无 `://` 不做 URL 正则）。修复后同一测试恢复正常，全套 73 项 17.83s。

另一个小修正：`_USERINFO_RE` 的 user 部分若允许全角冒号等 CJK 标点，会在「无法识别的流地址：rtsp:...」这类中文报错里把前文吞进 userinfo（虽不漏密码但消息变难读）；改为字母/ASCII 允许集后报错保持可读，同时仍打码畸形 URL（见测试输出）。

## 4. 动态复现（只用假值 `TopSecretX` / `QuerySecret77`，未用真实凭据）

修复前（与审计一致）：

```text
describe_stream("rtsp:admin:TopSecretX@cam:554/live")
  -> ValueError: 无法识别的流地址：rtsp:admin:TopSecretX@cam:554/live（缺少 ...）
to_dict()["path"] -> /Streaming/Channels/101?token=QuerySecret77&channel=1
probe(404 local).notes[-1] -> .../live?token=QuerySecret77: Server returned 404 Not Found
```

修复后（同一组假值）：

```text
describe_stream("rtsp:admin:TopSecretX@cam:554/live")
  -> ValueError: 无法识别的流地址：rtsp:admin:***@cam:554/live（缺少 rtsp:// 或 http(s):// 协议头）
     __cause__ is None, __suppress_context__ is True
describe_stream("rtsp://admin:TopSecret9@10.0.0.5:554/Streaming/Channels/101?token=QuerySecret77&channel=1")
  url  -> rtsp://admin:***@10.0.0.5:554/Streaming/Channels/101?token=***&channel=1
  path -> /Streaming/Channels/101?token=***&channel=1
probe(local 404).notes[-1] -> ffprobe 也失败：http://127.0.0.1:<port>/live?token=*** Server returned 404 Not Found
  json.dumps(result) 中 "QuerySecret77" == False；error == "地址不存在（404）..."
```

真实 CLI 子进程（`.venv\Scripts\python.exe scripts\stream_probe_r876.py`，`PYTHONIOENCODING=utf-8`）实测：

| 命令 | exit | 输出是否含 `TopSecretX` / `QuerySecret77` | 关键输出 |
|---|---|---|---|
| `describe "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77"` | 2 | 否 | `[错误] 无法识别的流地址：rtsp:admin:***@cam:554/live?token=***（缺少 ...）` |
| 同上 `--json` | 2 | 否 | 同上（参数错误走 `[错误]`） |
| `probe` 同上畸形 URL | 2 | 否 | 同上 |
| `probe "rtsp://admin:TopSecretX@127.0.0.1:18554/live?token=QuerySecret77" --timeout 1 --json` | 3 | 否 | `url: rtsp://admin:***@127.0.0.1:18554/live?token=***`，`error: 连接超时...` |
| `pull` 同上畸形 URL | 2 | 否 | `[错误] ...rtsp:admin:***@cam:554/live?token=***...` |

`to_dict()["username"]` 仍返回账号名（审计认为账号名不是密码；本次未改，避免影响既有接口）。`build_url()` 仍按设计返回可连接的明文 URL（未改，文档已说明不要写日志）；`build` CLI 仍只回显打码 URL / `--out-url` 写文件。

## 5. 测试结果与新增用例

运行环境：`.venv\Scripts\python.exe`（Python 3.12.14，pytest 9.2.0），`PYTHONIOENCODING=utf-8`。

```text
> .\.venv\Scripts\python.exe -m pytest tests\test_stream_ingest_r876.py -q
........................................................................ [ 98%]
.                                                                        [100%]
73 passed in 17.83s
```

- 基线（修前）：`46 passed in 10.24s`。
- 本任务新增 **17 个测试函数 / 23 个测试项**（含 7 参数化畸形 URL 用例）。
- 同文件并发追加的 `auditfix-r889`（P2-9 超时取消）**4 项**也在本次 73 中通过：`test_with_deadline_sets_cancel_and_calls_on_timeout`、`test_probe_timeout_releases_capture_and_unblocks_read`、`test_probe_timeout_during_open_releases_late_capture`、`test_grab_frames_timeout_during_open_releases_late_capture`。
- 真 ffprobe 404 用例：本机 `C:\Users\25486\.dsh\bin\ffprobe.EXE` 可用，未 skip；实测 notes 已打码。
- 新增打码测试一览：
  - `:316` `test_redact_url_masks_malformed_urls`（7 参数：`rtsp:admin:TopSecretX@cam:554/live`、`rtsp:/...`、`admin:...`、非法 IPv6、非法端口、密码含 `/`、畸形 URL + query token）
  - `:325` `test_redact_url_masks_query_secrets_in_url_and_relative_path`
  - `:342` `test_sanitize_error_redacts_embedded_urls_and_key_value_secrets`
  - `:359` `test_describe_stream_malformed_urls_raise_redacted_value_error`
  - `:381` `test_describe_to_dict_path_and_url_mask_query_token`
  - `:402` `test_malformed_url_errors_redacted_in_grab_and_pull`
  - `:587` `test_probe_sanitizes_cv2_open_error_with_secret`
  - `:604` `test_probe_sanitizes_exception_from_cv2_layer`
  - `:617` `test_probe_notes_sanitize_injected_ffprobe_error`
  - `:635` `test_probe_ffprobe_404_notes_are_redacted`（真实本地 404 HTTP + 真 ffprobe）
  - `:653` `test_grab_frames_error_masks_open_error_secrets`
  - `:665` `test_pull_once_error_masks_password_and_token`
  - `:792` `test_cli_describe_malformed_and_token_urls_are_redacted`
  - `:817` `test_cli_bad_url_paths_and_build_host_are_redacted`
  - `:833` `test_cli_probe_text_and_json_redact_error_and_notes`
  - `:855` `test_cli_grab_and_pull_error_output_redacted`
  - `:870` `test_cli_grab_output_masks_url_query_token`
- 快照（SHA256 前 16 位；写报告时）：`src/stream_ingest_r876.py` `A29F8C988CF9F024`；`tests/test_stream_ingest_r876.py` `003C5ECF9975CB68`；`scripts/stream_probe_r876.py` `CE49F855E64E9AD3`。

## 6. 覆盖限制 / 未做

- 未改 `app/server.py`、`ui/index.html`、`src/llm.py`；本模块当前本来就是 CLI/库入口（未接 server），未新增接线。
- 这次没有重新跑其他测试文件（只按 lead 要求复跑本文件）；`auditfix-r889` 报告称其组合套件 271 passed，其中包含本文件的 73 项。
- 打码边界：有效 URL 的 percent-encoding 密码由 `urlsplit` 正确处理；`build_url()` 也会编码凭据。对于**在自由文本中**、密码含未编码的引号 `'/"`、`#` 或空格的极端畸形串，文本正则不保证完全还原；这类串本身不是合法 URL。正常 `user:pass@`、审计列出的 `?token=`/`&pass=`/`api_key=`、以及上述畸形类型都有回归覆盖。
- 未对真实摄像头/真实凭据做任何测试；所有动态复现均为本机回环 + 假值。
