# QA：Anthropic 协议支持 + 模型接入文档（r873）

- 时间：2026-12-21 17:2x（Asia/Shanghai）
- 范围：`src/llm.py`、`app/server.py`、`ui/index.html`、`README.md`、`reports/fusion/SOFTWARE_README_r855.md`；
  新增 `tests/test_anthropic_support_r873.py`、`docs/MODEL_ACCESS_r873.md`。不 commit。
- 并发确认：开工前 `src/llm.py`(12-19)、`app/server.py`(13:34)、`ui/index.html`(13:40) mtime 均早于开工，
  team_chat 已发 [接活] 声明写范围；**收尾后不再改 server/ui**（交由后续 UX 任务）。

## 改了什么

1. **`src/llm.py`：新增 Anthropic Messages 协议（第二种协议）**
   - 纯函数：`is_anthropic_endpoint()`（provider / base_url 判定）、`anthropic_messages_url()`
     （`base` → `/v1/messages`，已带 `/v1` 补 `/messages`，幂等）、`anthropic_headers()`
     （`x-api-key` + `anthropic-version: 2023-06-01` + `content-type`）、`build_anthropic_payload()`
     （system 提为顶层、content 统一 block 数组、max_tokens 必填、temperature 夹 0~1）、
     `anthropic_response_text()`（解析 `content:[{type:text}]`）。
   - `AnthropicVisionLLM`：`analyze_images` 发 `image` base64 块（BMP/TIFF 经 Pillow 转 JPEG）、
     `complete_json` 把 system 放顶层；429/529 退避重试、401/403 立即失败、400 不重试、404 提示期望端点。
   - 路由：`build_vision_llm()` 按生效配置选协议；`get_llm()` 走它；`OpenAICompatibleVisionLLM.__new__`
     在显式给 anthropic provider/base_url 时透明切到 Anthropic 客户端（model_zoo 等旧调用点无需改签名），
     非 Anthropic 端点**保持原 OpenAI 路径不变**。
   - `SAFETY_LLM_PROVIDER` 环境变量/.env 支持（自建 Anthropic 兼容代理只能这样指明协议）；
     `public_llm_settings`/`describe_backend` 增加 `protocol` 字段；`RETRYABLE_STATUS` 加 529。
2. **`app/server.py`**：`/api/settings/test` 按协议分支（OpenAI → `/chat/completions` + Bearer；
   Anthropic → `/v1/messages` + `x-api-key`，校验返回 `content` 文本块），成功响应带 `protocol`；
   `_vision_model_overview` 暴露 `protocol`。既有 OpenAI 断言与 Key 守卫逻辑未动。
3. **`ui/index.html`**：服务商预设新增 `Anthropic Claude（Anthropic 兼容）`（默认
   `https://api.anthropic.com/v1` + `claude-sonnet-4-5`），同步 `pickProviderPreset` / 切换预设表 /
   `AI_PRESETS` 预填；图片格式下拉标注「Anthropic 固定 base64，此项忽略」。
4. **文档**：新增 `docs/MODEL_ACCESS_r873.md`（三种接法 A/B/C、Anthropic 协议细节、各平台 base_url 表、
   `.env` 变量表、Key 与隐私边界「不随包提供 Key/只存本机/不回显/不进日志报告/只发你填的 base_url」、
   VLM 横评数字、常见问题含 0–1000 坐标约定）；`README.md` 与 `SOFTWARE_README_r855.md` §2.1/§2.3/§4/§10
   指向新文档，并修掉过时句（`check_env.py` 不读 `.env` → 已能读且与 `status` 同优先级）。

## 测试

```
pytest -q tests/test_anthropic_support_r873.py
→ 21 passed（1.68s）

pytest -q tests/test_llm_retry.py tests/test_llm_error_decode.py tests/test_gui.py \
  tests/test_gui_a11y.py tests/test_gui_ai_transparency_r810.py tests/test_gui_controls_r855.py \
  tests/test_gui_model_accuracy_r816.py tests/test_gui_refresh_r838.py tests/test_server_api.py \
  tests/test_gateway_wiring_r825.py tests/test_model_zoo.py tests/test_focused_review.py \
  tests/test_runtime.py tests/test_env_config.py tests/test_prelabel_guard.py
→ 245 passed, 2 skipped（48.46s；2 skipped 为 Windows 无 symlink 权限，既有）
```

新增测试覆盖：协议判定/端点规范化/请求体（system 顶层、max_tokens、角色校验、temperature 夹取）、
image block（media_type + base64 字节一致、BMP→JPEG）、响应解析（text 块拼接、空内容报错）、
错误处理（401 立即失败、429/529 重试、400 不重试、404 端点提示、仅成功计数）、
接线（透明切换、`build_vision_llm` 路由、`SAFETY_LLM_PROVIDER` + `protocol` 字段）、
GUI「测试连接」Anthropic 走 `/v1/messages` 且不回显 Key、OpenAI 路径仍走 `/chat/completions`。

## 边界（如实）

- **没有真实 Anthropic Key，未做真实联网调用**；协议正确性由 mock 请求/响应单测保证，未验证真实账户额度/模型可用性。
- `focused_review.py`、`src/model_zoo.py` 等既有调用点未改文件，靠 `__new__` 透明切换覆盖（有单测）；
  `experience_eval.py` 等显式传 commandcode 端点的一次性脚本不受影响。
- `ui/index.html` 只加预设与文案，未做真实浏览器走查（UX 大改即将接手该文件，不与其冲突）。
