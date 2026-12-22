# R6 独立复审 · B（stream_ingest / model_benchmark）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `4f1e39b`
- 复审对象：R5 修复 `058ddbc..HEAD`（修复提交 `4040f45`）
- 范围（只读）：`src/stream_ingest_r876.py`（`_looks_like_malformed_userinfo` / `_sanitize_error`）、
  `src/model_benchmark_r878.py`（`tokens.tokens_measured`）、
  `scripts/model_benchmark_r878.py`（CLI pilot 预估读 `tokens_measured`）
- 先读：`reports/fusion/qa/reaudit5/R5_CLOSURE_r896.md`
- 本轮未改 `src/app/ui/tests`，只新增本报告；探针均走 stdin 或 `%TEMP%`。
- 旧行为对照：把 `git show 058ddbc:src/stream_ingest_r876.py` 写到 `%TEMP%` 后独立 import，
  与 HEAD 的 `_sanitize_error` 同输入逐条比较。

## 结论

**新增 2 条（P0 0 / P1 0 / P2 1 / P3 1）**。

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R6-B-01** | **P2** | 修复不闭合 / 安全（打码失效） | `src/stream_ingest_r876.py:326-336`（`_looks_like_malformed_userinfo` query/fragment 规则）、`:357-364`（`_sanitize_error`） | R5-B-01 的判定只看 `@` 前有没有 `=`/`&`：密码是「数字端口 + `?`/`#` + 含 `=` 或 `&` 的后半段」时（如 `admin:1234?2024=abc@host`）仍判定为合法 URL，`_sanitize_error` 原样返回明文密码 |
| **R6-B-02** | **P3** | 回归 / 合法 URL 误伤 | `src/stream_ingest_r876.py:326-336`（path/query/fragment 的 `@` 规则） | R5 对「path/query/fragment 里有 `@`」一律走 scheme 兜底；带显式端口（或 IPv6 字面量）的合法 URL 如 `https://example.com:8080/@alice` 会被 `_SCHEME_USERINFO_RE` 把端口冒号当 userinfo，改成 `https://example.com:***@alice`（058ddbc 原样返回） |

---

## R6-B-01 · P2 · 修复不闭合 / 安全 — query/fragment 含 `=`/`&` 时，R5-B-01 的同类密码仍明文

**归属**：`4040f45`（R5-B-01 的修复）。R5-B-01 已把 `rtsp://admin:1234/secret@host/live`、
`rtsp://admin:1234?secret@host/live`、`rtsp://admin:1234#secret@host/live` 三个原复现闭合，
但新增的判定条件 `_looks_like_malformed_userinfo()` 对 query/fragment 只看第一个 `@` 之前的文本里
有没有 `=` 或 `&`，有就当作「合法 query 参数」直接返回 False，于是漏掉了一整类同样形态的凭据。

**位置**：`src/stream_ingest_r876.py:326-336`（query/fragment 的 `pre` 判定）、`:357-364`
（`_sanitize_error` 里 `if _parts is not None and "@" not in netloc and _looks_like_malformed_userinfo(_parts)`）。

**触发条件**：RTSP 密码以数字开头，含未编码的 `?` 或 `#`，且 `?`/`#` 之后、`@` 之前还含 `=` 或 `&`。
例：密码 `1234?2024=abc`，URL 为
`rtsp://admin:1234?2024=abc@192.168.1.10:554/live`。
此时 `urlsplit` 解析成功（`netloc=admin:1234`，端口 1234 合法，`netloc` 无 `@`，`query=2024=abc@192.168.1.10:554/live`），
`_looks_like_malformed_userinfo` 取 `@` 前文本 `2024=abc`，因含 `=` 返回 False；
`redact_url` 看不到 userinfo，`_USERINFO_RE` 的 secret 不允许 `?`，`_SECRET_ASSIGN_RE` 的 name 是 `2024`
（不是敏感键名），最终整条原样返回。

**复现（HEAD 实测）**

```python
import sys; sys.path.insert(0, "src")
import stream_ingest_r876 as si

for s in (
    "rtsp://admin:1234?2024=abc@192.168.1.10:554/live",   # 密码 1234?2024=abc
    "rtsp://admin:1234#x=1@192.168.1.10:554/live",        # 密码 1234#x=1
    "rtsp://admin:1234?foo&bar@192.168.1.10:554/live",    # 密码 1234?foo&bar
):
    print(si._sanitize_error(s))

raise si.StreamIngestError("open rtsp://admin:1234?2024=abc@192.168.1.10:554/live failed")
```

实测输出：

```
rtsp://admin:1234?2024=abc@192.168.1.10:554/live
rtsp://admin:1234#x=1@192.168.1.10:554/live
rtsp://admin:1234?foo&bar@192.168.1.10:554/live
StreamIngestError: open rtsp://admin:1234?2024=abc@192.168.1.10:554/live failed
```

`058ddbc` 旧代码同样明文（这三条不是 R5 新引入的回归，而是 R5-B-01 修复未闭合的同类新触发）；
R5 修好的原三条（`/secret@`、`?secret@`、`#secret@`）在 HEAD 仍为 `rtsp://admin:***@host/live`。

**影响**：`_sanitize_error` 是错误信息 / ffprobe stderr / CLI 文本与 JSON / API `error` 的统一出口
（`StreamIngestError.__init__` 就在 `:203` 调用），密码明文进入日志和接口返回，与 R5-B-01 同级。
含 `=` 或 `&` 的强密码（如 `1234?2024=abc`）并不罕见，且只在「密码段以纯数字开头」时命中
（否则 `parts.port` 抛 `ValueError` 会走兜底打码）。

**建议**：不要把「`@` 前出现 `=` 或 `&`」当成合法 query 的充分条件。可对 query/fragment 中每个 `@`
分别检查其前面的片段是否呈 `user:secret@` 形态（至少要求同一 query 项内有 `:`，而不是只看有没有 `=`/`&`），
或对整个 token 再跑一次只匹配「非 authority 区域」的兜底并保留 R4-LF-04 的合法 URL 用例。
补回归测试：上述三条 + 原 R5-B-01 三条 + `https://example.com:8080/a?next=me@x.com`。

---

## R6-B-02 · P3 · 回归 — 带端口合法 URL 的 path/query/fragment 里有 `@` 被误当 userinfo

**归属**：`4040f45`（R5-B-01 修复新增的 `_looks_like_malformed_userinfo` path/query/fragment 规则）。
`058ddbc` 对下面这些 URL 的 `_sanitize_error` 输出是原样；HEAD 变成了打码并破坏 host。

**位置**：`src/stream_ingest_r876.py:326-336`（`if "@" in path: return True`；query/fragment 的
`pre` 无 `=`/`&` 也返回 True）、`:357-364`（触发 `_redact_fragments(token, scheme_userinfo=True)`）。

**触发条件**：合法 URL 显式带端口（或 IPv6 字面量），path/query/fragment 里有 `@`（`@` 只是普通路径/查询字符）。
`_looks_like_malformed_userinfo` 返回 True 后走 `_SCHEME_USERINFO_RE`；该正则的 `user` 组
`[^\s/@]+?` 不能跨 `/`，但 `secret` 组 `[^\s]+?` 可以，于是把 authority 里的 `host:port` 冒号
当作 userinfo 分隔符，一直吃到 path/query 里的 `@`。

**复现（HEAD 实测，与 058ddbc 对照）**

```python
import sys; sys.path.insert(0, "src")
import stream_ingest_r876 as si

for s in (
    "https://example.com:8080/@alice",
    "https://example.com:8080/users/@alice",
    "https://example.com:8080/?user@example.com",
    "https://example.com:8080/#foo@bar",
    "https://[::1]:8080/@alice",
):
    print(si._sanitize_error(s))
```

实测输出（括号内为 `058ddbc` 旧值，全部原样）：

```
https://example.com:***@alice          # old: https://example.com:8080/@alice
https://example.com:***@alice          # old: https://example.com:8080/users/@alice
https://example.com:***@example.com    # old: https://example.com:8080/?user@example.com
https://example.com:***@bar            # old: https://example.com:8080/#foo@bar
https://[:***@alice                    # old: https://[::1]:8080/@alice
```

对照 R4-LF-04 的原合法 URL 用例 `https://example.com:8080/a?next=me@x.com` 在 HEAD 仍原样
（query 的 `@` 前有 `=`，未触发），所以这次是 R5 新规则带来的**新误伤面**：只要合法 URL 的
path 里有 `@`（如 `/@alice`、`/users/@alice`）且带端口就会中招。

**影响**：仅 `_sanitize_error` 处理的错误/日志/ffprobe stderr/CLI 文本；不会泄露凭据，但会把
host、端口、路径整体改写成一个看似带密码的 URL（`https://example.com:***@alice`），
日志不可检索、用户可能复制到错误地址。级别 P3（与 R4-LF-04 同类：诊断信息误伤）。

**建议**：path/query/fragment 的 `@` 不能单独作为「畸形 userinfo」的判据；至少要求 `@` 前在同一
path 段/query 项内出现凭据分隔冒号并呈 `user:secret@` 形态，或在 `_SCHEME_USERINFO_RE` 的
`secret` 组中禁止跨 `/`、`?`、`#`（否则合法端口会被当分隔符）。补上述 5 条合法 URL 的回归测试
（并保留原 R5-B-01 的 `rtsp://admin:1234/secret@host/live` 等三条必须打码）。

---

## 已复核、未发现新增缺陷的部分

- **R5-B-01 原三条已闭合**：HEAD 下 `rtsp://admin:1234/secret@host/live`、
  `rtsp://admin:1234?secret@host/live`、`rtsp://admin:1234#secret@host/live` 均输出
  `rtsp://admin:***@host/live`；R4-LF-04 原合法 URL `https://example.com:8080/a?next=me@x.com` 仍原样。
- **R5-B-02 CLI 修复生效**：用 fake LLM（每张 5000 in / 2000 out、latency 0.01s、5 张，
  model `my-brand-new-vlm` 不在价目表）走 `scripts/model_benchmark_r878.py` 的 `main`，
  `--pilot --yes --price-in 0.2 --price-out 0.8 --max-cost-usd 0.01`、stdin 给 `n`：
  pilot 后确认门打印 `≈25,000（5000 / 张）`、`$0.0126 – $0.0134（约 $0.013）`，并因超过
  `--max-cost-usd 0.01` 拦截（rc=0，停在 pilot）。修复前是 1000/张、$0.003–$0.005。
- **`tokens.tokens_measured` 序列化/断言**：新增键只在 `estimate_cost` 的 `tokens` 字典
  （`:577-587`）中；仓库内没有对 `tokens` 做键集合/整字典等值断言的测试或 schema 校验。
  消费方只读固定键（`scripts/model_benchmark_r878.py:56-57,173-177`、
  `app/server.py:6763-6766`、`ui/index.html:5815-5818`），JSON `json.dumps` 可正常序列化。
  `tokens_measured` 由 `bool(tokens_measured)` 写入，CLI 用 `bool(tk.get(...)) or basis` 兼容旧
  pre_est（无该字段但 basis 含「按实测 token」）；默认 `tokens_measured=False` 不改变旧计划价。
- **相关 pytest**：`.venv\Scripts\python.exe -m pytest -q tests/test_stream_ingest_r876.py
  tests/test_model_benchmark_r878.py tests/test_p2_bench_audit_bench_r896.py
  tests/test_r2_eval_p2_fixes.py tests/test_r3_fusion_p2_fixes.py` → **135 passed in 16.06s**。
- 备注：R5 修复提交 `4040f45` 的 `git show --stat` 未新增测试文件；本轮 R6-B-01/02 均无现成测试覆盖，
  建议修复时一并补上（非独立缺陷，不计条数）。
- 按要求未重报 R5 已记录未修的 P3：R5-B-03、R5-B-04。
