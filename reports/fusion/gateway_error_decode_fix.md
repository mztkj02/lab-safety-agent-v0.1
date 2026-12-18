# HTTP 网关错误体解码修复（round658）

- 日期：2026-12-19；基线 `1218noon @ 9633329`
- 改动：`src/llm.py` 新增 `_decode_error_body(raw, limit=500)`，仅替换 HTTPError 处理中的 `err.read().decode("utf-8", "ignore")[:500]`（1 行调用点）+ `tests/test_llm_error_decode.py`（5 tests）

## 问题

`prompt_ab_pilot` 的 B1b 诊断臂（max_tokens=4096）触发智谱网关 HTTP 400 code 1210：`max_tokens 取值范围[1,1024]`。网关返回的中文错误体是 GBK，而 `llm.py` 固定按 UTF-8 `ignore` 解码，错误详情变成乱码，影响排障且可能误判原因。

## 修复

`_decode_error_body` 按顺序尝试：
1. 有 UTF-16 BOM → `utf-16`，否则先 `utf-8-sig`（严格）；
2. 失败 → `gb18030`（GBK/GB2312 超集）；
3. 再失败 → 兜底候选/UTF-8 ignore（不抛异常）；
4. 始终截断到 `limit`（默认 500 字符）。

不改变成功响应的 JSON 解码；不改变鉴权/400/401/403/429 重试语义。

## 测试

- `pytest tests/test_llm_error_decode.py -q`：**5 passed**（UTF-8、GBK 中文、GB18030、UTF-16 BOM、坏字节不抛且截断）
- 全量回归以运行结果为准（见 POST_RELEASE 更新）。

## 边界与下一步

- 这是**错误可观测性修复**，不改变模型调用/准确率；不重跑盲测。
- B1c 压缩版是否能 4/4 在 1024 completion 内解析，另见 `prompt_ab_compact_pilot` 任务结果。
- 后续可接活：把 `http_log.json` 的 `response_format_downgrades` 重复计数（同 dict 重复入列）一起修正；给 `llm.py` 错误消息单测模拟真实 HTTPError；网关错误体含 request_id 时只记录脱敏字段。
